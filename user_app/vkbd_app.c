/*
 * vkbd_app.c - User-space Virtual Keyboard Application
 *
 * Sends keystroke data to the kernel driver via /dev/vkbd
 * and reads back stored data for verification.
 *
 * Usage:
 *   ./vkbd_app write "text to send"
 *   ./vkbd_app read
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <fcntl.h>
#include <unistd.h>
#include <errno.h>

#define DEVICE_PATH "/dev/vkbd"
#define BUFFER_SIZE 1024

/*
 * write_to_device - Open device and write keystroke data
 */
static int write_to_device(const char *data)
{
    int fd;
    ssize_t bytes_written;
    size_t len;

    fd = open(DEVICE_PATH, O_WRONLY);
    if (fd < 0) {
        perror("[vkbd_app] Failed to open " DEVICE_PATH " for writing");
        return -1;
    }

    len = strlen(data);
    bytes_written = write(fd, data, len);
    if (bytes_written < 0) {
        perror("[vkbd_app] Failed to write to device");
        close(fd);
        return -1;
    }

    printf("[vkbd_app] Sent %zd bytes to %s\n", bytes_written, DEVICE_PATH);
    close(fd);
    return 0;
}

/*
 * read_from_device - Open device and read buffered keystroke data
 */
static int read_from_device(void)
{
    int fd;
    ssize_t bytes_read;
    char buffer[BUFFER_SIZE];

    fd = open(DEVICE_PATH, O_RDONLY);
    if (fd < 0) {
        perror("[vkbd_app] Failed to open " DEVICE_PATH " for reading");
        return -1;
    }

    memset(buffer, 0, BUFFER_SIZE);
    bytes_read = read(fd, buffer, BUFFER_SIZE - 1);
    if (bytes_read < 0) {
        perror("[vkbd_app] Failed to read from device");
        close(fd);
        return -1;
    }

    if (bytes_read == 0) {
        printf("[vkbd_app] No data in device buffer\n");
    } else {
        printf("[vkbd_app] Read %zd bytes from %s: %s\n",
               bytes_read, DEVICE_PATH, buffer);
    }

    close(fd);
    return 0;
}

/*
 * print_usage - Display usage information
 */
static void print_usage(const char *progname)
{
    printf("Usage:\n");
    printf("  %s write \"text\"  - Send keystrokes to kernel driver\n", progname);
    printf("  %s read          - Read stored keystrokes from kernel driver\n", progname);
}

int main(int argc, char *argv[])
{
    if (argc < 2) {
        print_usage(argv[0]);
        return 1;
    }

    if (strcmp(argv[1], "write") == 0) {
        if (argc < 3) {
            fprintf(stderr, "[vkbd_app] Error: 'write' requires a text argument\n");
            print_usage(argv[0]);
            return 1;
        }
        return write_to_device(argv[2]);
    } else if (strcmp(argv[1], "read") == 0) {
        return read_from_device();
    } else {
        fprintf(stderr, "[vkbd_app] Error: Unknown command '%s'\n", argv[1]);
        print_usage(argv[0]);
        return 1;
    }
}
