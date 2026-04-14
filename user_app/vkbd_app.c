/*
 * vkbd_app.c - User-space CLI for the Virtual Keyboard (binary event edition)
 *
 * Emits a stream of `struct vkbd_event` records to /dev/vkbd. The kernel
 * module translates each record into a real Linux input event, so keystrokes
 * land in whatever application currently holds focus — no uinput required.
 *
 * Usage:
 *   ./vkbd_app type "Hello"        Type a literal string
 *   ./vkbd_app key  <keycode>      Press+release a single keycode (e.g. 28 = KEY_ENTER)
 *   ./vkbd_app raw  <kc> <val>     Emit one raw event (val: 0=rel 1=press 2=repeat)
 *   ./vkbd_app read                Drain diagnostic trace from the driver
 *
 * Keycodes come from <linux/input-event-codes.h>.
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <fcntl.h>
#include <unistd.h>
#include <errno.h>
#include <ctype.h>
#include <stdint.h>
#include <linux/input-event-codes.h>

#include "../kernel_driver/vkbd.h"

#define DEVICE_PATH "/dev/vkbd"
#define READ_BATCH  64  /* events per read() for the trace dump */

/* --------------------------------------------------------------------------
 * ASCII -> (keycode, needs_shift)
 * Mirrors the Python mapping so both tools agree on the wire protocol.
 * -------------------------------------------------------------------------- */
struct char_map {
    char     c;
    uint16_t keycode;
    uint8_t  shift;
};

static const struct char_map CHAR_TABLE[] = {
    /* lowercase letters */
    {'a', KEY_A, 0}, {'b', KEY_B, 0}, {'c', KEY_C, 0}, {'d', KEY_D, 0},
    {'e', KEY_E, 0}, {'f', KEY_F, 0}, {'g', KEY_G, 0}, {'h', KEY_H, 0},
    {'i', KEY_I, 0}, {'j', KEY_J, 0}, {'k', KEY_K, 0}, {'l', KEY_L, 0},
    {'m', KEY_M, 0}, {'n', KEY_N, 0}, {'o', KEY_O, 0}, {'p', KEY_P, 0},
    {'q', KEY_Q, 0}, {'r', KEY_R, 0}, {'s', KEY_S, 0}, {'t', KEY_T, 0},
    {'u', KEY_U, 0}, {'v', KEY_V, 0}, {'w', KEY_W, 0}, {'x', KEY_X, 0},
    {'y', KEY_Y, 0}, {'z', KEY_Z, 0},
    /* uppercase letters (shifted) */
    {'A', KEY_A, 1}, {'B', KEY_B, 1}, {'C', KEY_C, 1}, {'D', KEY_D, 1},
    {'E', KEY_E, 1}, {'F', KEY_F, 1}, {'G', KEY_G, 1}, {'H', KEY_H, 1},
    {'I', KEY_I, 1}, {'J', KEY_J, 1}, {'K', KEY_K, 1}, {'L', KEY_L, 1},
    {'M', KEY_M, 1}, {'N', KEY_N, 1}, {'O', KEY_O, 1}, {'P', KEY_P, 1},
    {'Q', KEY_Q, 1}, {'R', KEY_R, 1}, {'S', KEY_S, 1}, {'T', KEY_T, 1},
    {'U', KEY_U, 1}, {'V', KEY_V, 1}, {'W', KEY_W, 1}, {'X', KEY_X, 1},
    {'Y', KEY_Y, 1}, {'Z', KEY_Z, 1},
    /* digits */
    {'1', KEY_1, 0}, {'2', KEY_2, 0}, {'3', KEY_3, 0}, {'4', KEY_4, 0},
    {'5', KEY_5, 0}, {'6', KEY_6, 0}, {'7', KEY_7, 0}, {'8', KEY_8, 0},
    {'9', KEY_9, 0}, {'0', KEY_0, 0},
    /* shifted symbols on the digit row */
    {'!', KEY_1, 1}, {'@', KEY_2, 1}, {'#', KEY_3, 1}, {'$', KEY_4, 1},
    {'%', KEY_5, 1}, {'^', KEY_6, 1}, {'&', KEY_7, 1}, {'*', KEY_8, 1},
    {'(', KEY_9, 1}, {')', KEY_0, 1},
    /* punctuation (unshifted) */
    {'`',  KEY_GRAVE,      0}, {'-',  KEY_MINUS,      0},
    {'=',  KEY_EQUAL,      0}, {'[',  KEY_LEFTBRACE,  0},
    {']',  KEY_RIGHTBRACE, 0}, {'\\', KEY_BACKSLASH,  0},
    {';',  KEY_SEMICOLON,  0}, {'\'', KEY_APOSTROPHE, 0},
    {',',  KEY_COMMA,      0}, {'.',  KEY_DOT,        0},
    {'/',  KEY_SLASH,      0},
    /* punctuation (shifted) */
    {'~',  KEY_GRAVE,      1}, {'_',  KEY_MINUS,      1},
    {'+',  KEY_EQUAL,      1}, {'{',  KEY_LEFTBRACE,  1},
    {'}',  KEY_RIGHTBRACE, 1}, {'|',  KEY_BACKSLASH,  1},
    {':',  KEY_SEMICOLON,  1}, {'"',  KEY_APOSTROPHE, 1},
    {'<',  KEY_COMMA,      1}, {'>',  KEY_DOT,        1},
    {'?',  KEY_SLASH,      1},
    /* whitespace */
    {' ',  KEY_SPACE, 0}, {'\t', KEY_TAB,   0}, {'\n', KEY_ENTER, 0},
};

static const size_t CHAR_TABLE_LEN = sizeof(CHAR_TABLE) / sizeof(CHAR_TABLE[0]);

static int lookup_char(char c, uint16_t *keycode, uint8_t *shift)
{
    size_t i;
    for (i = 0; i < CHAR_TABLE_LEN; i++) {
        if (CHAR_TABLE[i].c == c) {
            *keycode = CHAR_TABLE[i].keycode;
            *shift   = CHAR_TABLE[i].shift;
            return 0;
        }
    }
    return -1;
}

/* --------------------------------------------------------------------------
 * Event emission helpers
 * -------------------------------------------------------------------------- */

static int write_events(int fd, const struct vkbd_event *events, size_t count)
{
    ssize_t n = write(fd, events, count * VKBD_EVENT_SIZE);
    if (n < 0) {
        perror("[vkbd_app] write");
        return -1;
    }
    if ((size_t)n != count * VKBD_EVENT_SIZE) {
        fprintf(stderr, "[vkbd_app] short write: %zd/%zu bytes\n",
                n, count * VKBD_EVENT_SIZE);
        return -1;
    }
    return 0;
}

static int send_tap(int fd, uint16_t keycode, int needs_shift)
{
    struct vkbd_event ev[4];
    size_t n = 0;

    if (needs_shift) {
        ev[n].keycode = KEY_LEFTSHIFT;
        ev[n].value   = VKBD_VALUE_PRESS;
        n++;
    }
    ev[n].keycode = keycode; ev[n].value = VKBD_VALUE_PRESS;   n++;
    ev[n].keycode = keycode; ev[n].value = VKBD_VALUE_RELEASE; n++;
    if (needs_shift) {
        ev[n].keycode = KEY_LEFTSHIFT;
        ev[n].value   = VKBD_VALUE_RELEASE;
        n++;
    }
    return write_events(fd, ev, n);
}

/* --------------------------------------------------------------------------
 * Sub-commands
 * -------------------------------------------------------------------------- */

static int cmd_type(const char *text)
{
    int fd = open(DEVICE_PATH, O_WRONLY);
    if (fd < 0) { perror("[vkbd_app] open " DEVICE_PATH); return -1; }

    size_t sent = 0;
    size_t skipped = 0;
    for (const char *p = text; *p; p++) {
        uint16_t kc;
        uint8_t  shift;
        if (lookup_char(*p, &kc, &shift) != 0) {
            fprintf(stderr, "[vkbd_app] skip unmapped char 0x%02x\n",
                    (unsigned char)*p);
            skipped++;
            continue;
        }
        if (send_tap(fd, kc, shift) != 0) {
            close(fd);
            return -1;
        }
        sent++;
    }

    printf("[vkbd_app] typed %zu char(s), skipped %zu\n", sent, skipped);
    close(fd);
    return 0;
}

static int cmd_key(const char *kc_str)
{
    char *end;
    long kc = strtol(kc_str, &end, 0);
    if (*end != '\0' || kc <= 0 || kc >= KEY_MAX) {
        fprintf(stderr, "[vkbd_app] invalid keycode: %s\n", kc_str);
        return -1;
    }

    int fd = open(DEVICE_PATH, O_WRONLY);
    if (fd < 0) { perror("[vkbd_app] open " DEVICE_PATH); return -1; }

    if (send_tap(fd, (uint16_t)kc, 0) != 0) {
        close(fd);
        return -1;
    }
    printf("[vkbd_app] tapped keycode %ld\n", kc);
    close(fd);
    return 0;
}

static int cmd_raw(const char *kc_str, const char *val_str)
{
    char *end;
    long kc  = strtol(kc_str,  &end, 0); if (*end) goto bad;
    long val = strtol(val_str, &end, 0); if (*end) goto bad;
    if (kc <= 0 || kc >= KEY_MAX || val < 0 || val > VKBD_VALUE_AUTOREPEAT)
        goto bad;

    int fd = open(DEVICE_PATH, O_WRONLY);
    if (fd < 0) { perror("[vkbd_app] open " DEVICE_PATH); return -1; }

    struct vkbd_event ev = { .keycode = (uint16_t)kc, .value = (uint8_t)val };
    if (write_events(fd, &ev, 1) != 0) {
        close(fd);
        return -1;
    }
    printf("[vkbd_app] emitted raw keycode=%ld value=%ld\n", kc, val);
    close(fd);
    return 0;

bad:
    fprintf(stderr, "[vkbd_app] invalid arguments for 'raw'\n");
    return -1;
}

static int cmd_read(void)
{
    int fd = open(DEVICE_PATH, O_RDONLY);
    if (fd < 0) { perror("[vkbd_app] open " DEVICE_PATH); return -1; }

    struct vkbd_event buf[READ_BATCH];
    size_t total = 0;

    for (;;) {
        ssize_t n = read(fd, buf, sizeof(buf));
        if (n < 0) { perror("[vkbd_app] read"); close(fd); return -1; }
        if (n == 0) break;

        size_t records = (size_t)n / VKBD_EVENT_SIZE;
        for (size_t i = 0; i < records; i++) {
            const char *tag = "?";
            switch (buf[i].value) {
                case VKBD_VALUE_RELEASE:    tag = "RELEASE";   break;
                case VKBD_VALUE_PRESS:      tag = "PRESS";     break;
                case VKBD_VALUE_AUTOREPEAT: tag = "AUTOREPEAT"; break;
            }
            printf("  keycode=%-4u value=%u (%s)\n",
                   buf[i].keycode, buf[i].value, tag);
        }
        total += records;
    }

    printf("[vkbd_app] %zu trace event(s) drained from %s\n",
           total, DEVICE_PATH);
    close(fd);
    return 0;
}

/* --------------------------------------------------------------------------
 * Entry point
 * -------------------------------------------------------------------------- */

static void print_usage(const char *prog)
{
    printf("Usage:\n");
    printf("  %s type \"text\"           Type a literal string\n", prog);
    printf("  %s key  <keycode>         Press+release one keycode\n", prog);
    printf("  %s raw  <keycode> <val>   Emit one raw event (val: 0|1|2)\n", prog);
    printf("  %s read                   Drain trace from the driver\n", prog);
}

int main(int argc, char *argv[])
{
    if (argc < 2) { print_usage(argv[0]); return 1; }

    if (strcmp(argv[1], "type") == 0) {
        if (argc < 3) { print_usage(argv[0]); return 1; }
        return cmd_type(argv[2]) == 0 ? 0 : 1;
    }
    if (strcmp(argv[1], "key") == 0) {
        if (argc < 3) { print_usage(argv[0]); return 1; }
        return cmd_key(argv[2]) == 0 ? 0 : 1;
    }
    if (strcmp(argv[1], "raw") == 0) {
        if (argc < 4) { print_usage(argv[0]); return 1; }
        return cmd_raw(argv[2], argv[3]) == 0 ? 0 : 1;
    }
    if (strcmp(argv[1], "read") == 0) {
        return cmd_read() == 0 ? 0 : 1;
    }

    fprintf(stderr, "[vkbd_app] unknown command: %s\n", argv[1]);
    print_usage(argv[0]);
    return 1;
}
