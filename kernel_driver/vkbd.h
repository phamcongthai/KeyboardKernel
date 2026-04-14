/*
 * vkbd.h - Shared definitions for the Virtual Keyboard driver
 *
 * This header is included by BOTH kernel-space (vkbd.c) and user-space
 * (vkbd_app.c / virtual_keyboard.py) so they agree on the binary wire
 * protocol used on /dev/vkbd.
 *
 * Events are written to /dev/vkbd as a stream of packed struct vkbd_event
 * records. Each record describes a single key transition (press, release,
 * or autorepeat). Keycodes follow <linux/input-event-codes.h>.
 */

#ifndef VKBD_H
#define VKBD_H

#ifdef __KERNEL__
#include <linux/types.h>
#else
#include <stdint.h>
#endif

#define VKBD_DEVICE_NAME   "vkbd"
#define VKBD_INPUT_NAME    "Virtual Keyboard Subsystem"

/* Event values (match Linux input subsystem conventions) */
#define VKBD_VALUE_RELEASE   0
#define VKBD_VALUE_PRESS     1
#define VKBD_VALUE_AUTOREPEAT 2

/*
 * struct vkbd_event - Wire-protocol record for /dev/vkbd
 *
 * @keycode: Linux key code from <linux/input-event-codes.h> (KEY_A, KEY_LEFTSHIFT, ...)
 * @value  : VKBD_VALUE_PRESS, VKBD_VALUE_RELEASE, or VKBD_VALUE_AUTOREPEAT
 *
 * Packed to guarantee wire-size of exactly 3 bytes on every ABI.
 */
struct vkbd_event {
#ifdef __KERNEL__
    __u16 keycode;
    __u8  value;
#else
    uint16_t keycode;
    uint8_t  value;
#endif
} __attribute__((packed));

#define VKBD_EVENT_SIZE (sizeof(struct vkbd_event))

#endif /* VKBD_H */
