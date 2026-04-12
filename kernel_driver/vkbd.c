/*
 * vkbd.c - Virtual Keyboard Character Device Driver
 *
 * This kernel module implements a character device that receives
 * keystroke data from a user-space virtual keyboard application,
 * stores it in a kernel buffer, and allows reading it back.
 *
 * Based on Linux character device driver model:
 *   Application -> Device File (/dev/vkbd) -> Driver -> Kernel Buffer
 */

#include <linux/module.h>
#include <linux/kernel.h>
#include <linux/fs.h>
#include <linux/cdev.h>
#include <linux/device.h>
#include <linux/uaccess.h>
#include <linux/mutex.h>

#define DEVICE_NAME "vkbd"
#define CLASS_NAME  "vkbd_class"
#define BUFFER_SIZE 1024

MODULE_LICENSE("GPL");
MODULE_AUTHOR("KeyboardKernal Project");
MODULE_DESCRIPTION("Virtual Keyboard Character Device Driver");
MODULE_VERSION("1.0");

/* Device data */
static dev_t dev_num;              /* Major and minor number */
static struct cdev vkbd_cdev;      /* Character device structure */
static struct class *vkbd_class;   /* Device class */
static struct device *vkbd_device; /* Device */

/* Buffer for storing keystrokes */
static char kernel_buffer[BUFFER_SIZE];
static int buffer_len = 0;

/* Mutex for buffer access */
static DEFINE_MUTEX(vkbd_mutex);

/* Track if device is open */
static int device_open_count = 0;

/*
 * vkbd_open - Called when user-space opens /dev/vkbd
 */
static int vkbd_open(struct inode *inode, struct file *filp)
{
    mutex_lock(&vkbd_mutex);
    if (device_open_count > 0) {
        mutex_unlock(&vkbd_mutex);
        printk(KERN_WARNING "[vkbd] Device already open, rejecting\n");
        return -EBUSY;
    }
    device_open_count++;
    mutex_unlock(&vkbd_mutex);

    printk(KERN_INFO "[vkbd] Device opened\n");
    return 0;
}

/*
 * vkbd_release - Called when user-space closes /dev/vkbd
 */
static int vkbd_release(struct inode *inode, struct file *filp)
{
    mutex_lock(&vkbd_mutex);
    device_open_count--;
    mutex_unlock(&vkbd_mutex);

    printk(KERN_INFO "[vkbd] Device closed\n");
    return 0;
}

/*
 * vkbd_read - Read stored keystrokes from kernel buffer to user-space
 *
 * Uses copy_to_user() for safe kernel-to-user data transfer.
 * After reading, the buffer is cleared.
 */
static ssize_t vkbd_read(struct file *filp, char __user *user_buf,
                          size_t count, loff_t *offset)
{
    int bytes_to_read;
    int ret;

    mutex_lock(&vkbd_mutex);

    if (buffer_len == 0) {
        mutex_unlock(&vkbd_mutex);
        printk(KERN_INFO "[vkbd] Buffer empty, nothing to read\n");
        return 0;
    }

    /* Read at most what's available */
    bytes_to_read = (count < buffer_len) ? count : buffer_len;

    /* Safe copy from kernel space to user space */
    ret = copy_to_user(user_buf, kernel_buffer, bytes_to_read);
    if (ret != 0) {
        mutex_unlock(&vkbd_mutex);
        printk(KERN_ERR "[vkbd] Failed to copy %d bytes to user\n", ret);
        return -EFAULT;
    }

    printk(KERN_INFO "[vkbd] Sent %d bytes to user\n", bytes_to_read);

    /* Clear buffer after read */
    buffer_len = 0;
    memset(kernel_buffer, 0, BUFFER_SIZE);

    mutex_unlock(&vkbd_mutex);
    return bytes_to_read;
}

/*
 * vkbd_write - Receive keystrokes from user-space into kernel buffer
 *
 * Uses copy_from_user() for safe user-to-kernel data transfer.
 * Appends data to the buffer up to BUFFER_SIZE.
 */
static ssize_t vkbd_write(struct file *filp, const char __user *user_buf,
                           size_t count, loff_t *offset)
{
    int space_available;
    int bytes_to_write;
    int ret;

    mutex_lock(&vkbd_mutex);

    space_available = BUFFER_SIZE - buffer_len;
    if (space_available == 0) {
        mutex_unlock(&vkbd_mutex);
        printk(KERN_WARNING "[vkbd] Buffer full, cannot write\n");
        return -ENOSPC;
    }

    bytes_to_write = (count < space_available) ? count : space_available;

    /* Safe copy from user space to kernel space */
    ret = copy_from_user(kernel_buffer + buffer_len, user_buf, bytes_to_write);
    if (ret != 0) {
        mutex_unlock(&vkbd_mutex);
        printk(KERN_ERR "[vkbd] Failed to copy %d bytes from user\n", ret);
        return -EFAULT;
    }

    buffer_len += bytes_to_write;

    /* Log received data (truncate display if too long) */
    if (bytes_to_write < 64) {
        printk(KERN_INFO "[vkbd] Received %d bytes from user: %.*s\n",
               bytes_to_write, bytes_to_write, kernel_buffer + buffer_len - bytes_to_write);
    } else {
        printk(KERN_INFO "[vkbd] Received %d bytes from user\n", bytes_to_write);
    }

    mutex_unlock(&vkbd_mutex);
    return bytes_to_write;
}

/*
 * file_operations structure - connects VFS to our driver functions
 * As described in knowledge.txt: this is how the character driver
 * establishes its connection with the kernel.
 */
static struct file_operations vkbd_fops = {
    .owner   = THIS_MODULE,
    .open    = vkbd_open,
    .read    = vkbd_read,
    .write   = vkbd_write,
    .release = vkbd_release,
};

/*
 * vkbd_init - Module initialization (called on insmod)
 *
 * Registration follows the 2-step process from knowledge.txt:
 * Step 1: Allocate device number, init cdev with file_operations
 * Step 2: Add cdev to kernel (cdev_add), create device class and node
 */
static int __init vkbd_init(void)
{
    int ret;

    printk(KERN_INFO "[vkbd] Initializing virtual keyboard driver\n");

    /* Step 1: Allocate major/minor number dynamically */
    ret = alloc_chrdev_region(&dev_num, 0, 1, DEVICE_NAME);
    if (ret < 0) {
        printk(KERN_ERR "[vkbd] Failed to allocate device number\n");
        return ret;
    }
    printk(KERN_INFO "[vkbd] Registered with major number %d\n", MAJOR(dev_num));

    /* Step 1b: Initialize cdev with our file_operations */
    cdev_init(&vkbd_cdev, &vkbd_fops);
    vkbd_cdev.owner = THIS_MODULE;

    /* Step 2: Add cdev to the kernel */
    ret = cdev_add(&vkbd_cdev, dev_num, 1);
    if (ret < 0) {
        printk(KERN_ERR "[vkbd] Failed to add cdev\n");
        unregister_chrdev_region(dev_num, 1);
        return ret;
    }

    /* Create device class (for auto /dev node creation) */
    vkbd_class = class_create(CLASS_NAME);
    if (IS_ERR(vkbd_class)) {
        printk(KERN_ERR "[vkbd] Failed to create device class\n");
        cdev_del(&vkbd_cdev);
        unregister_chrdev_region(dev_num, 1);
        return PTR_ERR(vkbd_class);
    }
    printk(KERN_INFO "[vkbd] Device class created\n");

    /* Create device node at /dev/vkbd */
    vkbd_device = device_create(vkbd_class, NULL, dev_num, NULL, DEVICE_NAME);
    if (IS_ERR(vkbd_device)) {
        printk(KERN_ERR "[vkbd] Failed to create device node\n");
        class_destroy(vkbd_class);
        cdev_del(&vkbd_cdev);
        unregister_chrdev_region(dev_num, 1);
        return PTR_ERR(vkbd_device);
    }
    printk(KERN_INFO "[vkbd] Device node created at /dev/%s\n", DEVICE_NAME);

    /* Initialize buffer */
    memset(kernel_buffer, 0, BUFFER_SIZE);
    buffer_len = 0;

    printk(KERN_INFO "[vkbd] Driver loaded successfully\n");
    return 0;
}

/*
 * vkbd_exit - Module cleanup (called on rmmod)
 *
 * Reverse order of initialization: destroy device, class, cdev, region
 */
static void __exit vkbd_exit(void)
{
    device_destroy(vkbd_class, dev_num);
    printk(KERN_INFO "[vkbd] Device node destroyed\n");

    class_destroy(vkbd_class);
    cdev_del(&vkbd_cdev);
    unregister_chrdev_region(dev_num, 1);

    printk(KERN_INFO "[vkbd] Driver unloaded successfully\n");
}

module_init(vkbd_init);
module_exit(vkbd_exit);
