#!/usr/bin/env python3
"""
virtual_keyboard.py - GUI Virtual Keyboard for /dev/vkbd

A full QWERTY virtual keyboard built with Tkinter that sends
each keystroke to the kernel driver via /dev/vkbd.

Usage:
    sudo chmod 666 /dev/vkbd
    python3 virtual_keyboard.py
"""

import tkinter as tk
from tkinter import messagebox
import sys
import os

DEVICE_PATH = "/dev/vkbd"

# Keyboard layout definition
ROW_NUMBERS = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0"]
ROW_1 = ["Q", "W", "E", "R", "T", "Y", "U", "I", "O", "P"]
ROW_2 = ["A", "S", "D", "F", "G", "H", "J", "K", "L"]
ROW_3 = ["Z", "X", "C", "V", "B", "N", "M"]

# Button sizing
KEY_WIDTH = 5
KEY_HEIGHT = 2
KEY_PADX = 2
KEY_PADY = 2
KEY_FONT = ("Consolas", 14, "bold")
DISPLAY_FONT = ("Consolas", 16)
STATUS_FONT = ("Consolas", 10)


class VirtualKeyboard:
    def __init__(self, root):
        self.root = root
        self.root.title("Virtual Keyboard - /dev/vkbd")
        self.root.resizable(False, False)
        self.root.configure(bg="#2b2b2b")

        self.device_fd = None
        self._open_device()

        self._build_display()
        self._build_keyboard()
        self._build_status_bar()

    def _open_device(self):
        """Open /dev/vkbd for writing."""
        try:
            self.device_fd = os.open(DEVICE_PATH, os.O_WRONLY)
        except OSError as e:
            self.device_fd = None
            print(f"[vkbd_gui] Warning: Cannot open {DEVICE_PATH}: {e}")
            print(f"[vkbd_gui] GUI will run but keystrokes won't reach the kernel.")
            print(f"[vkbd_gui] Make sure the module is loaded and permissions are set:")
            print(f"[vkbd_gui]   sudo insmod vkbd.ko")
            print(f"[vkbd_gui]   sudo chmod 666 /dev/vkbd")

    def _send_to_device(self, char):
        """Send a single character to /dev/vkbd."""
        if self.device_fd is not None:
            try:
                os.write(self.device_fd, char.encode("ascii"))
                self._set_status(f"Sent '{repr(char)[1:-1]}' to {DEVICE_PATH}")
                return True
            except OSError as e:
                self._set_status(f"Write error: {e}")
                return False
        else:
            self._set_status(f"Device not open - '{repr(char)[1:-1]}' not sent")
            return False

    def _build_display(self):
        """Build the text display area at the top."""
        display_frame = tk.Frame(self.root, bg="#2b2b2b", padx=10, pady=10)
        display_frame.pack(fill=tk.X)

        tk.Label(
            display_frame,
            text="Typed Output:",
            font=("Consolas", 11),
            fg="#aaaaaa",
            bg="#2b2b2b",
            anchor="w",
        ).pack(fill=tk.X)

        self.text_display = tk.Text(
            display_frame,
            height=4,
            width=60,
            font=DISPLAY_FONT,
            bg="#1e1e1e",
            fg="#00ff88",
            insertbackground="#00ff88",
            relief=tk.FLAT,
            borderwidth=2,
            wrap=tk.WORD,
            state=tk.DISABLED,
        )
        self.text_display.pack(fill=tk.X, pady=(4, 0))

    def _build_keyboard(self):
        """Build the full QWERTY keyboard layout."""
        keyboard_frame = tk.Frame(self.root, bg="#2b2b2b", padx=10, pady=5)
        keyboard_frame.pack()

        # Number row: 1-9, 0
        self._build_row(keyboard_frame, ROW_NUMBERS, row_index=0)

        # Letter rows
        self._build_row(keyboard_frame, ROW_1, row_index=1)
        self._build_row(keyboard_frame, ROW_2, row_index=2)
        self._build_row(keyboard_frame, ROW_3, row_index=3)

        # Bottom row: Space and Enter
        bottom_frame = tk.Frame(keyboard_frame, bg="#2b2b2b")
        bottom_frame.grid(row=4, column=0, columnspan=10, pady=KEY_PADY)

        self._make_key(bottom_frame, "Space", " ", width=30).pack(
            side=tk.LEFT, padx=KEY_PADX, pady=KEY_PADY
        )
        self._make_key(bottom_frame, "Enter", "\n", width=12).pack(
            side=tk.LEFT, padx=KEY_PADX, pady=KEY_PADY
        )

    def _build_row(self, parent, keys, row_index):
        """Build a single row of key buttons."""
        row_frame = tk.Frame(parent, bg="#2b2b2b")
        row_frame.grid(row=row_index, column=0, columnspan=10, pady=KEY_PADY)

        for key in keys:
            btn = self._make_key(row_frame, key, key)
            btn.pack(side=tk.LEFT, padx=KEY_PADX, pady=KEY_PADY)

    def _make_key(self, parent, label, char, width=KEY_WIDTH):
        """Create a single keyboard button."""
        btn = tk.Button(
            parent,
            text=label,
            width=width,
            height=KEY_HEIGHT,
            font=KEY_FONT,
            bg="#3c3f41",
            fg="#ffffff",
            activebackground="#505355",
            activeforeground="#ffffff",
            relief=tk.RAISED,
            borderwidth=1,
            command=lambda c=char: self._on_key_press(c),
        )
        # Hover effects
        btn.bind("<Enter>", lambda e, b=btn: b.configure(bg="#505355"))
        btn.bind("<Leave>", lambda e, b=btn: b.configure(bg="#3c3f41"))
        return btn

    def _on_key_press(self, char):
        """Handle a key button click."""
        # Send to kernel device
        self._send_to_device(char)

        # Update text display
        self.text_display.configure(state=tk.NORMAL)
        self.text_display.insert(tk.END, char)
        self.text_display.see(tk.END)
        self.text_display.configure(state=tk.DISABLED)

    def _build_status_bar(self):
        """Build the status bar at the bottom."""
        status_frame = tk.Frame(self.root, bg="#1e1e1e", padx=10, pady=5)
        status_frame.pack(fill=tk.X, side=tk.BOTTOM)

        device_state = "CONNECTED" if self.device_fd is not None else "NOT CONNECTED"
        device_color = "#00ff88" if self.device_fd is not None else "#ff4444"

        self.device_label = tk.Label(
            status_frame,
            text=f"Device: {DEVICE_PATH} [{device_state}]",
            font=STATUS_FONT,
            fg=device_color,
            bg="#1e1e1e",
            anchor="w",
        )
        self.device_label.pack(side=tk.LEFT)

        self.status_label = tk.Label(
            status_frame,
            text="Ready",
            font=STATUS_FONT,
            fg="#aaaaaa",
            bg="#1e1e1e",
            anchor="e",
        )
        self.status_label.pack(side=tk.RIGHT)

    def _set_status(self, msg):
        """Update the status bar message."""
        self.status_label.configure(text=msg)

    def cleanup(self):
        """Close the device file descriptor."""
        if self.device_fd is not None:
            try:
                os.close(self.device_fd)
            except OSError:
                pass


def main():
    root = tk.Tk()
    app = VirtualKeyboard(root)

    def on_close():
        app.cleanup()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)
    root.mainloop()


if __name__ == "__main__":
    main()
