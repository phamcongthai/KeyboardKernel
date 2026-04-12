CC = gcc
CFLAGS = -Wall -Wextra -O2
TARGET = vkbd_app

all: $(TARGET)

$(TARGET): vkbd_app.c
	$(CC) $(CFLAGS) -o $(TARGET) vkbd_app.c

clean:
	rm -f $(TARGET)
