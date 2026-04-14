/*
 * vkbd.c - Virtual Keyboard Driver (Linux Input Subsystem edition)
 *
 * This kernel module exposes /dev/vkbd as a character device that accepts
 * a stream of packed struct vkbd_event records from user-space. Each event
 * is translated into a real Linux input event via input_report_key() +
 * input_sync(), so the keystroke is delivered to the evdev layer exactly
 * as if it came from a physical keyboard.
 *
 * Pipeline:
 *   user-space writer  ->  /dev/vkbd  ->  vkbd_write()
 *                                             |
 *                                             v
 *                                      input_report_key()
 *                                      input_sync()
 *                                             |
 *                                             v
 *                                   /dev/input/eventN (evdev)
 *                                             |
 *                                             v
 *                                    X11 / Wayland / console
 *
 * The driver also keeps a small ring of recent events so user-space can
 * read() them back for diagnostics, but the authoritative delivery path
 * is now the kernel input subsystem — no uinput involvement required.
 */

#include <linux/module.h>
#include <linux/kernel.h>
#include <linux/fs.h>
#include <linux/cdev.h>
#include <linux/device.h>
#include <linux/uaccess.h>
#include <linux/mutex.h>
#include <linux/input.h>
#include <linux/kfifo.h>
#include <linux/slab.h>

#include "vkbd.h"

#define CLASS_NAME       "vkbd_class"
#define TRACE_FIFO_SIZE  256  /* number of recent events kept for read() */

MODULE_LICENSE("GPL");
MODULE_AUTHOR("KeyboardKernal Project");
MODULE_DESCRIPTION("Virtual Keyboard via Linux Input Subsystem");
MODULE_VERSION("2.0");

/* --- Character device state ---------------------------------------------- */
static dev_t              dev_num;
static struct cdev        vkbd_cdev;
static struct class      *vkbd_class;
static struct device     *vkbd_device;

/* --- Input subsystem device ---------------------------------------------- */
static struct input_dev  *vkbd_input_dev;

/* --- Trace ring of recent events (for read-back diagnostics) ------------- */
static DECLARE_KFIFO(vkbd_trace, struct vkbd_event, TRACE_FIFO_SIZE);
static DEFINE_MUTEX(vkbd_lock);

/* --------------------------------------------------------------------------
 * File operations
 * -------------------------------------------------------------------------- */

static int vkbd_open(struct inode *inode, struct file *filp)
{
    pr_info("[vkbd] /dev/vkbd opened (pid=%d)\n", current->pid);
    return 0;
}

static int vkbd_release(struct inode *inode, struct file *filp)
{
    pr_info("[vkbd] /dev/vkbd closed (pid=%d)\n", current->pid);
    return 0;
}

/*
 * vkbd_read - Drain recently-seen events for diagnostics.
 *
 * Returns packed struct vkbd_event records, up to `count / VKBD_EVENT_SIZE`
 * of them. Returns 0 (EOF) when the trace ring is empty.
 */
static ssize_t vkbd_read(struct file *filp, char __user *user_buf,
                         size_t count, loff_t *offset)
{
    struct vkbd_event ev;
    size_t records_wanted;
    size_t emitted = 0;

    if (count < VKBD_EVENT_SIZE)
        return -EINVAL;

    records_wanted = count / VKBD_EVENT_SIZE;

    if (mutex_lock_interruptible(&vkbd_lock))
        return -ERESTARTSYS;

    while (emitted < records_wanted && kfifo_get(&vkbd_trace, &ev)) {
        if (copy_to_user(user_buf + emitted * VKBD_EVENT_SIZE,
                         &ev, VKBD_EVENT_SIZE)) {
            mutex_unlock(&vkbd_lock);
            pr_err("[vkbd] copy_to_user failed\n");
            return -EFAULT;
        }
        emitted++;
    }

    mutex_unlock(&vkbd_lock);

    if (emitted)
        pr_debug("[vkbd] read: drained %zu event(s)\n", emitted);

    return emitted * VKBD_EVENT_SIZE;
}

/*
 * vkbd_write - Receive a stream of packed vkbd_event records and inject
 * each one into the Linux input subsystem.
 *
 * Partial records at the tail of `user_buf` are rejected with -EINVAL —
 * callers must write whole events. This keeps the protocol unambiguous.
 */
static ssize_t vkbd_write(struct file *filp, const char __user *user_buf,
                          size_t count, loff_t *offset)
{
    struct vkbd_event ev;
    size_t records, i;

    if (count == 0)
        return 0;

    if (count % VKBD_EVENT_SIZE != 0) {
        pr_warn("[vkbd] write: count=%zu is not a multiple of %zu\n",
                count, VKBD_EVENT_SIZE);
        return -EINVAL;
    }

    records = count / VKBD_EVENT_SIZE;

    for (i = 0; i < records; i++) {
        if (copy_from_user(&ev, user_buf + i * VKBD_EVENT_SIZE,
                           VKBD_EVENT_SIZE)) {
            pr_err("[vkbd] copy_from_user failed at record %zu\n", i);
            return -EFAULT;
        }

        if (ev.keycode == 0 || ev.keycode >= KEY_MAX) {
            pr_warn("[vkbd] rejecting out-of-range keycode %u\n",
                    ev.keycode);
            return -EINVAL;
        }
        if (ev.value > VKBD_VALUE_AUTOREPEAT) {
            pr_warn("[vkbd] rejecting invalid value %u (keycode=%u)\n",
                    ev.value, ev.keycode);
            return -EINVAL;
        }

        /* Deliver the event to the kernel input subsystem. */
        input_report_key(vkbd_input_dev, ev.keycode, ev.value);
        input_sync(vkbd_input_dev);

        pr_debug("[vkbd] injected keycode=%u value=%u\n",
                 ev.keycode, ev.value);

        /* Best-effort trace for diagnostic read-back; drop oldest on full. */
        mutex_lock(&vkbd_lock);
        if (kfifo_is_full(&vkbd_trace)) {
            struct vkbd_event drop;
            kfifo_get(&vkbd_trace, &drop);
        }
        kfifo_put(&vkbd_trace, ev);
        mutex_unlock(&vkbd_lock);
    }

    return records * VKBD_EVENT_SIZE;
}

static const struct file_operations vkbd_fops = {
    .owner   = THIS_MODULE,
    .open    = vkbd_open,
    .read    = vkbd_read,
    .write   = vkbd_write,
    .release = vkbd_release,
};

/* --------------------------------------------------------------------------
 * Input device setup
 * -------------------------------------------------------------------------- */

static int vkbd_input_register(void)
{
    int i, ret;

    vkbd_input_dev = input_allocate_device();
    if (!vkbd_input_dev) {
        pr_err("[vkbd] input_allocate_device failed\n");
        return -ENOMEM;
    }

    vkbd_input_dev->name       = VKBD_INPUT_NAME;
    vkbd_input_dev->phys       = "vkbd/input0";
    vkbd_input_dev->id.bustype = BUS_VIRTUAL;
    vkbd_input_dev->id.vendor  = 0x0001;
    vkbd_input_dev->id.product = 0x0001;
    vkbd_input_dev->id.version = 0x0002;

    /* Advertise EV_KEY and EV_REP so autorepeat works. */
    __set_bit(EV_KEY, vkbd_input_dev->evbit);
    __set_bit(EV_REP, vkbd_input_dev->evbit);

    /* Declare every standard keyboard keycode as supported. */
    for (i = 1; i < KEY_MAX; i++)
        __set_bit(i, vkbd_input_dev->keybit);

    ret = input_register_device(vkbd_input_dev);
    if (ret) {
        pr_err("[vkbd] input_register_device failed: %d\n", ret);
        input_free_device(vkbd_input_dev);
        vkbd_input_dev = NULL;
        return ret;
    }

    pr_info("[vkbd] registered input device \"%s\"\n", VKBD_INPUT_NAME);
    return 0;
}

static void vkbd_input_unregister(void)
{
    if (vkbd_input_dev) {
        input_unregister_device(vkbd_input_dev);
        vkbd_input_dev = NULL;
        pr_info("[vkbd] input device unregistered\n");
    }
}

/* --------------------------------------------------------------------------
 * Module lifecycle
 * -------------------------------------------------------------------------- */

static int __init vkbd_init(void)
{
    int ret;

    pr_info("[vkbd] loading virtual keyboard subsystem driver\n");

    INIT_KFIFO(vkbd_trace);

    ret = alloc_chrdev_region(&dev_num, 0, 1, VKBD_DEVICE_NAME);
    if (ret < 0) {
        pr_err("[vkbd] alloc_chrdev_region failed: %d\n", ret);
        return ret;
    }
    pr_info("[vkbd] major=%d minor=%d\n", MAJOR(dev_num), MINOR(dev_num));

    cdev_init(&vkbd_cdev, &vkbd_fops);
    vkbd_cdev.owner = THIS_MODULE;

    ret = cdev_add(&vkbd_cdev, dev_num, 1);
    if (ret < 0) {
        pr_err("[vkbd] cdev_add failed: %d\n", ret);
        goto err_chrdev;
    }

    vkbd_class = class_create(CLASS_NAME);
    if (IS_ERR(vkbd_class)) {
        ret = PTR_ERR(vkbd_class);
        pr_err("[vkbd] class_create failed: %d\n", ret);
        goto err_cdev;
    }

    vkbd_device = device_create(vkbd_class, NULL, dev_num, NULL,
                                VKBD_DEVICE_NAME);
    if (IS_ERR(vkbd_device)) {
        ret = PTR_ERR(vkbd_device);
        pr_err("[vkbd] device_create failed: %d\n", ret);
        goto err_class;
    }
    pr_info("[vkbd] /dev/%s created\n", VKBD_DEVICE_NAME);

    ret = vkbd_input_register();
    if (ret)
        goto err_device;

    pr_info("[vkbd] driver loaded successfully\n");
    return 0;

err_device:
    device_destroy(vkbd_class, dev_num);
err_class:
    class_destroy(vkbd_class);
err_cdev:
    cdev_del(&vkbd_cdev);
err_chrdev:
    unregister_chrdev_region(dev_num, 1);
    return ret;
}

static void __exit vkbd_exit(void)
{
    vkbd_input_unregister();
    device_destroy(vkbd_class, dev_num);
    class_destroy(vkbd_class);
    cdev_del(&vkbd_cdev);
    unregister_chrdev_region(dev_num, 1);
    pr_info("[vkbd] driver unloaded\n");
}

module_init(vkbd_init);
module_exit(vkbd_exit);
