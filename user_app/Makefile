CC = gcc
CFLAGS = -Wall -Wextra -O2 -I../kernel_driver
TARGET = vkbd_app

all: $(TARGET)

$(TARGET): vkbd_app.c ../kernel_driver/vkbd.h
	$(CC) $(CFLAGS) -o $(TARGET) vkbd_app.c

clean:
	rm -f $(TARGET)
