#!/usr/bin/env python3
"""
virtual_keyboard.py - GUI Virtual Keyboard (binary-event edition)

Every key press is translated into one or more `struct vkbd_event` records
and written to /dev/vkbd. The kernel module replays each record through
the Linux input subsystem (input_report_key + input_sync), so the keystroke
reaches the focused application exactly as if it came from a physical
keyboard. No uinput. No evdev. No user-space injection.

Wire format (shared with kernel_driver/vkbd.h):
    struct vkbd_event {
        uint16_t keycode;   # linux/input-event-codes.h
        uint8_t  value;     # 0=release, 1=press, 2=autorepeat
    } __attribute__((packed));

Prerequisites:
    sudo apt install python3 python3-tk
    sudo insmod kernel_driver/vkbd.ko
    sudo chmod 666 /dev/vkbd

Usage:
    sudo python3 virtual_keyboard.py
"""

import tkinter as tk
import os
import struct

DEVICE_PATH = "/dev/vkbd"

# ---------------------------------------------------------------------------
# Wire protocol: struct vkbd_event { uint16_t keycode; uint8_t value; }  packed
# ---------------------------------------------------------------------------
EVENT_STRUCT = struct.Struct("<HB")

VALUE_RELEASE = 0
VALUE_PRESS   = 1

# ---------------------------------------------------------------------------
# Linux keycodes (from <linux/input-event-codes.h>)
# Hardcoded so the GUI has no evdev/uinput dependency.
# ---------------------------------------------------------------------------
KEY_ESC         = 1
KEY_1           = 2
KEY_2           = 3
KEY_3           = 4
KEY_4           = 5
KEY_5           = 6
KEY_6           = 7
KEY_7           = 8
KEY_8           = 9
KEY_9           = 10
KEY_0           = 11
KEY_MINUS       = 12
KEY_EQUAL       = 13
KEY_BACKSPACE   = 14
KEY_TAB         = 15
KEY_Q           = 16
KEY_W           = 17
KEY_E           = 18
KEY_R           = 19
KEY_T           = 20
KEY_Y           = 21
KEY_U           = 22
KEY_I           = 23
KEY_O           = 24
KEY_P           = 25
KEY_LEFTBRACE   = 26
KEY_RIGHTBRACE  = 27
KEY_ENTER       = 28
KEY_LEFTCTRL    = 29
KEY_A           = 30
KEY_S           = 31
KEY_D           = 32
KEY_F           = 33
KEY_G           = 34
KEY_H           = 35
KEY_J           = 36
KEY_K           = 37
KEY_L           = 38
KEY_SEMICOLON   = 39
KEY_APOSTROPHE  = 40
KEY_GRAVE       = 41
KEY_LEFTSHIFT   = 42
KEY_BACKSLASH   = 43
KEY_Z           = 44
KEY_X           = 45
KEY_C           = 46
KEY_V           = 47
KEY_B           = 48
KEY_N           = 49
KEY_M           = 50
KEY_COMMA       = 51
KEY_DOT         = 52
KEY_SLASH       = 53
KEY_RIGHTSHIFT  = 54
KEY_LEFTALT     = 56
KEY_SPACE       = 57
KEY_CAPSLOCK    = 58
KEY_F1          = 59
KEY_F2          = 60
KEY_F3          = 61
KEY_F4          = 62
KEY_F5          = 63
KEY_F6          = 64
KEY_F7          = 65
KEY_F8          = 66
KEY_F9          = 67
KEY_F10         = 68
KEY_HOME        = 102
KEY_UP          = 103
KEY_PAGEUP      = 104
KEY_LEFT        = 105
KEY_RIGHT       = 106
KEY_END         = 107
KEY_DOWN        = 108
KEY_PAGEDOWN    = 109
KEY_INSERT      = 110
KEY_DELETE      = 111
KEY_F11         = 87
KEY_F12         = 88

# char -> (keycode, needs_shift)
CHAR_TO_KEYCODE = {
    "a": (KEY_A, False), "b": (KEY_B, False), "c": (KEY_C, False),
    "d": (KEY_D, False), "e": (KEY_E, False), "f": (KEY_F, False),
    "g": (KEY_G, False), "h": (KEY_H, False), "i": (KEY_I, False),
    "j": (KEY_J, False), "k": (KEY_K, False), "l": (KEY_L, False),
    "m": (KEY_M, False), "n": (KEY_N, False), "o": (KEY_O, False),
    "p": (KEY_P, False), "q": (KEY_Q, False), "r": (KEY_R, False),
    "s": (KEY_S, False), "t": (KEY_T, False), "u": (KEY_U, False),
    "v": (KEY_V, False), "w": (KEY_W, False), "x": (KEY_X, False),
    "y": (KEY_Y, False), "z": (KEY_Z, False),

    "A": (KEY_A, True), "B": (KEY_B, True), "C": (KEY_C, True),
    "D": (KEY_D, True), "E": (KEY_E, True), "F": (KEY_F, True),
    "G": (KEY_G, True), "H": (KEY_H, True), "I": (KEY_I, True),
    "J": (KEY_J, True), "K": (KEY_K, True), "L": (KEY_L, True),
    "M": (KEY_M, True), "N": (KEY_N, True), "O": (KEY_O, True),
    "P": (KEY_P, True), "Q": (KEY_Q, True), "R": (KEY_R, True),
    "S": (KEY_S, True), "T": (KEY_T, True), "U": (KEY_U, True),
    "V": (KEY_V, True), "W": (KEY_W, True), "X": (KEY_X, True),
    "Y": (KEY_Y, True), "Z": (KEY_Z, True),

    "1": (KEY_1, False), "2": (KEY_2, False), "3": (KEY_3, False),
    "4": (KEY_4, False), "5": (KEY_5, False), "6": (KEY_6, False),
    "7": (KEY_7, False), "8": (KEY_8, False), "9": (KEY_9, False),
    "0": (KEY_0, False),

    "`":  (KEY_GRAVE,      False), "-":  (KEY_MINUS,      False),
    "=":  (KEY_EQUAL,      False), "[":  (KEY_LEFTBRACE,  False),
    "]":  (KEY_RIGHTBRACE, False), "\\": (KEY_BACKSLASH,  False),
    ";":  (KEY_SEMICOLON,  False), "'":  (KEY_APOSTROPHE, False),
    ",":  (KEY_COMMA,      False), ".":  (KEY_DOT,        False),
    "/":  (KEY_SLASH,      False),

    "~":  (KEY_GRAVE,      True),  "!":  (KEY_1,         True),
    "@":  (KEY_2,          True),  "#":  (KEY_3,         True),
    "$":  (KEY_4,          True),  "%":  (KEY_5,         True),
    "^":  (KEY_6,          True),  "&":  (KEY_7,         True),
    "*":  (KEY_8,          True),  "(":  (KEY_9,         True),
    ")":  (KEY_0,          True),  "_":  (KEY_MINUS,     True),
    "+":  (KEY_EQUAL,      True),  "{":  (KEY_LEFTBRACE, True),
    "}":  (KEY_RIGHTBRACE, True),  "|":  (KEY_BACKSLASH, True),
    ":":  (KEY_SEMICOLON,  True),  '"':  (KEY_APOSTROPHE, True),
    "<":  (KEY_COMMA,      True),  ">":  (KEY_DOT,       True),
    "?":  (KEY_SLASH,      True),

    " ":  (KEY_SPACE, False),
    "\n": (KEY_ENTER, False),
    "\t": (KEY_TAB,   False),
}

SPECIAL_KEYCODES = {
    "Backspace": KEY_BACKSPACE,
    "Tab":       KEY_TAB,
    "Caps":      KEY_CAPSLOCK,
    "Enter":     KEY_ENTER,
    "LShift":    KEY_LEFTSHIFT,
    "RShift":    KEY_RIGHTSHIFT,
    "Ctrl":      KEY_LEFTCTRL,
    "Alt":       KEY_LEFTALT,
    "Space":     KEY_SPACE,
    "Esc":       KEY_ESC,
    "F1": KEY_F1, "F2": KEY_F2, "F3": KEY_F3,  "F4": KEY_F4,
    "F5": KEY_F5, "F6": KEY_F6, "F7": KEY_F7,  "F8": KEY_F8,
    "F9": KEY_F9, "F10": KEY_F10, "F11": KEY_F11, "F12": KEY_F12,
    "Del":  KEY_DELETE, "Ins":  KEY_INSERT,
    "Home": KEY_HOME,   "End":  KEY_END,
    "PgUp": KEY_PAGEUP, "PgDn": KEY_PAGEDOWN,
    "Up":   KEY_UP,     "Down": KEY_DOWN,
    "Left": KEY_LEFT,   "Right": KEY_RIGHT,
}

# ---------------------------------------------------------------------------
# GUI styling
# ---------------------------------------------------------------------------
KEY_FONT = ("Consolas", 12, "bold")
KEY_FONT_SMALL = ("Consolas", 9, "bold")
DISPLAY_FONT = ("Consolas", 14)
STATUS_FONT = ("Consolas", 10)

BG_COLOR = "#2b2b2b"
KEY_BG = "#3c3f41"
KEY_FG = "#ffffff"
KEY_HOVER = "#505355"
SPECIAL_BG = "#4a4e52"
ACTIVE_SHIFT_BG = "#6a8f6a"


class VirtualKeyboard:
    def __init__(self, root):
        self.root = root
        self.root.title("Virtual Keyboard")
        self.root.resizable(False, False)
        self.root.configure(bg=BG_COLOR)
        self.root.attributes("-topmost", True)
        self.root.overrideredirect(False)

        self.shift_active = False
        self.caps_active = False
        self.shift_buttons = []
        self.caps_button = None
        self.letter_buttons = {}

        self.device_fd = None
        self._open_device()

        self._drag_offset_x = 0
        self._drag_offset_y = 0

        self._build_drag_bar()
        self._build_display()
        self._build_keyboard()
        self._build_status_bar()

        self.root.after(100, self._setup_no_focus)

    # ------------------------------------------------------------------
    # Device setup
    # ------------------------------------------------------------------
    def _open_device(self):
        try:
            self.device_fd = os.open(DEVICE_PATH, os.O_WRONLY)
            print(f"[vkbd_gui] opened {DEVICE_PATH} for binary event write")
        except OSError as e:
            self.device_fd = None
            print(f"[vkbd_gui] ERROR: cannot open {DEVICE_PATH}: {e}")
            print(f"[vkbd_gui]   Load the module: sudo insmod kernel_driver/vkbd.ko")
            print(f"[vkbd_gui]   Set perms:       sudo chmod 666 {DEVICE_PATH}")

    def _setup_no_focus(self):
        try:
            self.root.wm_attributes("-type", "dock")
        except tk.TclError:
            pass

    # ------------------------------------------------------------------
    # Event emission
    # ------------------------------------------------------------------
    def _write_events(self, events):
        """Write a list of (keycode, value) tuples as a single packed blob."""
        if self.device_fd is None or not events:
            return
        blob = b"".join(EVENT_STRUCT.pack(kc, val) for kc, val in events)
        try:
            os.write(self.device_fd, blob)
        except OSError as e:
            print(f"[vkbd_gui] write error: {e}")

    def _tap(self, keycode, needs_shift=False):
        """Emit press+release (wrapped in shift if needed) for one keycode."""
        events = []
        if needs_shift:
            events.append((KEY_LEFTSHIFT, VALUE_PRESS))
        events.append((keycode, VALUE_PRESS))
        events.append((keycode, VALUE_RELEASE))
        if needs_shift:
            events.append((KEY_LEFTSHIFT, VALUE_RELEASE))
        self._write_events(events)

    # ------------------------------------------------------------------
    # Key press handlers
    # ------------------------------------------------------------------
    def _on_key_press(self, label, char):
        use_upper = self.shift_active or self.caps_active

        if char and char.isalpha():
            actual_char = char.upper() if use_upper else char.lower()
        elif char and self.shift_active:
            actual_char = char
        else:
            actual_char = char

        if actual_char and actual_char in CHAR_TO_KEYCODE:
            keycode, needs_shift = CHAR_TO_KEYCODE[actual_char]
            self._tap(keycode, needs_shift=needs_shift)

        if actual_char:
            self.text_display.configure(state=tk.NORMAL)
            self.text_display.insert(tk.END, actual_char)
            self.text_display.see(tk.END)
            self.text_display.configure(state=tk.DISABLED)

        self._set_status(f"Key: {repr(actual_char)}  ->  /dev/vkbd (input_report_key)")

        if self.shift_active and not self.caps_active:
            self.shift_active = False
            self._update_shift_display()

    def _on_special_key(self, name):
        if name == "Backspace":
            self.text_display.configure(state=tk.NORMAL)
            content = self.text_display.get("1.0", tk.END)
            if len(content) > 1:
                self.text_display.delete("end-2c", "end-1c")
            self.text_display.configure(state=tk.DISABLED)
            self._tap(SPECIAL_KEYCODES["Backspace"])

        elif name in ("LShift", "RShift"):
            self.shift_active = not self.shift_active
            self._update_shift_display()

        elif name == "Caps":
            self.caps_active = not self.caps_active
            self._update_shift_display()
            self._tap(SPECIAL_KEYCODES["Caps"])

        elif name == "Tab":
            self._on_key_press("Tab", "\t")

        elif name == "Enter":
            self._on_key_press("Enter", "\n")

        elif name == "Space":
            self._on_key_press("Space", " ")

        elif name in SPECIAL_KEYCODES:
            self._tap(SPECIAL_KEYCODES[name])
            self._set_status(f"{name} -> /dev/vkbd")

    def _update_shift_display(self):
        use_upper = self.shift_active or self.caps_active
        for label, btn in self.letter_buttons.items():
            if label.isalpha() and len(label) == 1:
                btn.configure(text=label.upper() if use_upper else label.lower())
        color = ACTIVE_SHIFT_BG if self.shift_active else SPECIAL_BG
        for btn in self.shift_buttons:
            btn.configure(bg=color)
        if self.caps_button:
            self.caps_button.configure(
                bg=ACTIVE_SHIFT_BG if self.caps_active else SPECIAL_BG
            )

    # ------------------------------------------------------------------
    # Window dragging
    # ------------------------------------------------------------------
    def _start_drag(self, event):
        self._drag_offset_x = event.x_root - self.root.winfo_x()
        self._drag_offset_y = event.y_root - self.root.winfo_y()

    def _on_drag(self, event):
        new_x = event.x_root - self._drag_offset_x
        new_y = event.y_root - self._drag_offset_y
        self.root.geometry(f"+{new_x}+{new_y}")

    def _build_drag_bar(self):
        bar = tk.Frame(self.root, bg="#1a1a1a", height=24, cursor="fleur")
        bar.pack(fill=tk.X, side=tk.TOP)

        label = tk.Label(
            bar, text="\u2630  Virtual Keyboard  (drag to move)",
            font=("Consolas", 9, "bold"),
            bg="#1a1a1a", fg="#888888", cursor="fleur",
        )
        label.pack(side=tk.LEFT, padx=8, pady=2)

        for widget in (bar, label):
            widget.bind("<Button-1>", self._start_drag)
            widget.bind("<B1-Motion>", self._on_drag)

    # ------------------------------------------------------------------
    # GUI building
    # ------------------------------------------------------------------
    def _build_display(self):
        frame = tk.Frame(self.root, bg=BG_COLOR, padx=8, pady=8)
        frame.pack(fill=tk.X)

        tk.Label(frame, text="Typed Output:", font=("Consolas", 10),
                 fg="#aaaaaa", bg=BG_COLOR, anchor="w").pack(fill=tk.X)

        self.text_display = tk.Text(
            frame, height=3, width=80, font=DISPLAY_FONT,
            bg="#1e1e1e", fg="#00ff88", insertbackground="#00ff88",
            relief=tk.FLAT, borderwidth=2, wrap=tk.WORD, state=tk.DISABLED,
        )
        self.text_display.pack(fill=tk.X, pady=(2, 0))

    def _build_keyboard(self):
        kb = tk.Frame(self.root, bg=BG_COLOR, padx=8, pady=4)
        kb.pack()

        r0 = tk.Frame(kb, bg=BG_COLOR)
        r0.pack(anchor="w", pady=1)
        self._special(r0, "Esc", w=4)
        self._spacer(r0, 10)
        for i in range(1, 13):
            self._special(r0, f"F{i}", w=4)

        r1 = tk.Frame(kb, bg=BG_COLOR)
        r1.pack(anchor="w", pady=1)
        normal_r1 = ["`", "1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "-", "="]
        shift_r1  = ["~", "!", "@", "#", "$", "%", "^", "&", "*", "(", ")", "_", "+"]
        for n, s in zip(normal_r1, shift_r1):
            self._dual_key(r1, n, s)
        self._special(r1, "Backspace", w=8)

        r2 = tk.Frame(kb, bg=BG_COLOR)
        r2.pack(anchor="w", pady=1)
        self._special(r2, "Tab", w=6)
        for ch in "QWERTYUIOP":
            self._letter(r2, ch)
        self._dual_key(r2, "[", "{")
        self._dual_key(r2, "]", "}")
        self._dual_key(r2, "\\", "|")

        r3 = tk.Frame(kb, bg=BG_COLOR)
        r3.pack(anchor="w", pady=1)
        self.caps_button = self._special(r3, "Caps", w=7)
        for ch in "ASDFGHJKL":
            self._letter(r3, ch)
        self._dual_key(r3, ";", ":")
        self._dual_key(r3, "'", '"')
        self._special(r3, "Enter", w=9)

        r4 = tk.Frame(kb, bg=BG_COLOR)
        r4.pack(anchor="w", pady=1)
        self.shift_buttons.append(self._special(r4, "LShift", w=9, label="Shift"))
        for ch in "ZXCVBNM":
            self._letter(r4, ch)
        self._dual_key(r4, ",", "<")
        self._dual_key(r4, ".", ">")
        self._dual_key(r4, "/", "?")
        self.shift_buttons.append(self._special(r4, "RShift", w=9, label="Shift"))

        r5 = tk.Frame(kb, bg=BG_COLOR)
        r5.pack(anchor="w", pady=1)
        self._special(r5, "Ctrl", w=6)
        self._special(r5, "Alt", w=5)
        self._special(r5, "Space", w=36)
        self._special(r5, "Alt", w=5)
        self._special(r5, "Ctrl", w=6)
        self._spacer(r5, 10)
        self._special(r5, "Left", w=4, label="\u25c0")
        vbox = tk.Frame(r5, bg=BG_COLOR)
        vbox.pack(side=tk.LEFT, padx=1)
        self._special(vbox, "Up", w=4, label="\u25b2", pack_side=tk.TOP)
        self._special(vbox, "Down", w=4, label="\u25bc", pack_side=tk.TOP)
        self._special(r5, "Right", w=4, label="\u25b6")

    def _make_button(self, parent, text, command, width=4, bg=KEY_BG,
                     font=KEY_FONT, pack_side=tk.LEFT):
        btn = tk.Button(
            parent, text=text, width=width, height=1, font=font,
            bg=bg, fg=KEY_FG, activebackground=KEY_HOVER,
            activeforeground=KEY_FG, relief=tk.RAISED, borderwidth=1,
            command=command,
        )
        btn.bind("<Enter>", lambda e, b=btn, c=bg: b.configure(bg=KEY_HOVER))
        btn.bind("<Leave>", lambda e, b=btn, c=bg: b.configure(bg=c))
        btn.pack(side=pack_side, padx=1, pady=1)
        return btn

    def _letter(self, parent, ch):
        btn = self._make_button(
            parent, ch.lower(), lambda c=ch: self._on_key_press(c, c), width=4
        )
        self.letter_buttons[ch] = btn
        return btn

    def _dual_key(self, parent, normal, shifted):
        display = f"{shifted}\n{normal}"
        def handler(n=normal, s=shifted):
            if self.shift_active:
                self._on_key_press(s, s)
            else:
                self._on_key_press(n, n)
        self._make_button(parent, display, handler, width=4, font=KEY_FONT_SMALL)

    def _special(self, parent, name, w=4, label=None, pack_side=tk.LEFT):
        btn = self._make_button(
            parent, label or name,
            lambda n=name: self._on_special_key(n),
            width=w, bg=SPECIAL_BG, pack_side=pack_side,
        )
        return btn

    def _spacer(self, parent, width_px):
        tk.Frame(parent, width=width_px, bg=BG_COLOR).pack(side=tk.LEFT)

    # ------------------------------------------------------------------
    # Status bar
    # ------------------------------------------------------------------
    def _build_status_bar(self):
        frame = tk.Frame(self.root, bg="#1e1e1e", padx=8, pady=4)
        frame.pack(fill=tk.X, side=tk.BOTTOM)

        vkbd_ok = self.device_fd is not None
        vkbd_text = f"/dev/vkbd [{'OK' if vkbd_ok else 'N/A'}]"
        vkbd_color = "#00ff88" if vkbd_ok else "#ff4444"

        tk.Label(frame, text=vkbd_text, font=STATUS_FONT,
                 fg=vkbd_color, bg="#1e1e1e").pack(side=tk.LEFT, padx=(0, 15))
        tk.Label(frame, text="protocol: struct vkbd_event", font=STATUS_FONT,
                 fg="#888888", bg="#1e1e1e").pack(side=tk.LEFT)

        self.status_label = tk.Label(
            frame, text="Ready", font=STATUS_FONT,
            fg="#aaaaaa", bg="#1e1e1e", anchor="e",
        )
        self.status_label.pack(side=tk.RIGHT)

    def _set_status(self, msg):
        self.status_label.configure(text=msg)

    # ------------------------------------------------------------------
    # Cleanup
    # ------------------------------------------------------------------
    def cleanup(self):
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
