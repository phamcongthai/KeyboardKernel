#!/usr/bin/env python3
"""
virtual_keyboard.py - Full GUI Virtual Keyboard with System Input

A complete QWERTY virtual keyboard that:
  1. Sends keystrokes to the kernel driver via /dev/vkbd
  2. Injects keystrokes into the Linux input subsystem via uinput
     so you can type into ANY application (Firefox, Terminal, etc.)

Prerequisites:
    sudo apt install python3 python3-tk python3-evdev
    sudo chmod 666 /dev/vkbd
    sudo chmod 666 /dev/uinput   (or run with sudo)

Usage:
    sudo python3 virtual_keyboard.py
"""

import tkinter as tk
import os
import sys
import time
import traceback
import errno

# ---------------------------------------------------------------------------
# Try to import evdev for system-wide keystroke injection
# ---------------------------------------------------------------------------
try:
    from evdev import UInput, ecodes
    EVDEV_AVAILABLE = True
except ImportError:
    EVDEV_AVAILABLE = False
    print("[vkbd_gui] WARNING: python-evdev not installed.")
    print("[vkbd_gui] Typing into other apps (Firefox, etc.) will NOT work.")
    print("[vkbd_gui] Install it:  sudo apt install python3-evdev")
    print("[vkbd_gui]         or:  pip3 install evdev")
    print()

DEVICE_PATH = "/dev/vkbd"

# ---------------------------------------------------------------------------
# Mapping: character -> (evdev keycode, needs_shift)
# ---------------------------------------------------------------------------
CHAR_TO_KEYCODE = {
    # Letters
    "a": (ecodes.KEY_A, False), "b": (ecodes.KEY_B, False),
    "c": (ecodes.KEY_C, False), "d": (ecodes.KEY_D, False),
    "e": (ecodes.KEY_E, False), "f": (ecodes.KEY_F, False),
    "g": (ecodes.KEY_G, False), "h": (ecodes.KEY_H, False),
    "i": (ecodes.KEY_I, False), "j": (ecodes.KEY_J, False),
    "k": (ecodes.KEY_K, False), "l": (ecodes.KEY_L, False),
    "m": (ecodes.KEY_M, False), "n": (ecodes.KEY_N, False),
    "o": (ecodes.KEY_O, False), "p": (ecodes.KEY_P, False),
    "q": (ecodes.KEY_Q, False), "r": (ecodes.KEY_R, False),
    "s": (ecodes.KEY_S, False), "t": (ecodes.KEY_T, False),
    "u": (ecodes.KEY_U, False), "v": (ecodes.KEY_V, False),
    "w": (ecodes.KEY_W, False), "x": (ecodes.KEY_X, False),
    "y": (ecodes.KEY_Y, False), "z": (ecodes.KEY_Z, False),
    # Uppercase (shift required)
    "A": (ecodes.KEY_A, True), "B": (ecodes.KEY_B, True),
    "C": (ecodes.KEY_C, True), "D": (ecodes.KEY_D, True),
    "E": (ecodes.KEY_E, True), "F": (ecodes.KEY_F, True),
    "G": (ecodes.KEY_G, True), "H": (ecodes.KEY_H, True),
    "I": (ecodes.KEY_I, True), "J": (ecodes.KEY_J, True),
    "K": (ecodes.KEY_K, True), "L": (ecodes.KEY_L, True),
    "M": (ecodes.KEY_M, True), "N": (ecodes.KEY_N, True),
    "O": (ecodes.KEY_O, True), "P": (ecodes.KEY_P, True),
    "Q": (ecodes.KEY_Q, True), "R": (ecodes.KEY_R, True),
    "S": (ecodes.KEY_S, True), "T": (ecodes.KEY_T, True),
    "U": (ecodes.KEY_U, True), "V": (ecodes.KEY_V, True),
    "W": (ecodes.KEY_W, True), "X": (ecodes.KEY_X, True),
    "Y": (ecodes.KEY_Y, True), "Z": (ecodes.KEY_Z, True),
    # Numbers
    "1": (ecodes.KEY_1, False), "2": (ecodes.KEY_2, False),
    "3": (ecodes.KEY_3, False), "4": (ecodes.KEY_4, False),
    "5": (ecodes.KEY_5, False), "6": (ecodes.KEY_6, False),
    "7": (ecodes.KEY_7, False), "8": (ecodes.KEY_8, False),
    "9": (ecodes.KEY_9, False), "0": (ecodes.KEY_0, False),
    # Symbols (no shift)
    "`": (ecodes.KEY_GRAVE, False),
    "-": (ecodes.KEY_MINUS, False),
    "=": (ecodes.KEY_EQUAL, False),
    "[": (ecodes.KEY_LEFTBRACE, False),
    "]": (ecodes.KEY_RIGHTBRACE, False),
    "\\": (ecodes.KEY_BACKSLASH, False),
    ";": (ecodes.KEY_SEMICOLON, False),
    "'": (ecodes.KEY_APOSTROPHE, False),
    ",": (ecodes.KEY_COMMA, False),
    ".": (ecodes.KEY_DOT, False),
    "/": (ecodes.KEY_SLASH, False),
    # Symbols (shift required)
    "~": (ecodes.KEY_GRAVE, True),
    "!": (ecodes.KEY_1, True),
    "@": (ecodes.KEY_2, True),
    "#": (ecodes.KEY_3, True),
    "$": (ecodes.KEY_4, True),
    "%": (ecodes.KEY_5, True),
    "^": (ecodes.KEY_6, True),
    "&": (ecodes.KEY_7, True),
    "*": (ecodes.KEY_8, True),
    "(": (ecodes.KEY_9, True),
    ")": (ecodes.KEY_0, True),
    "_": (ecodes.KEY_MINUS, True),
    "+": (ecodes.KEY_EQUAL, True),
    "{": (ecodes.KEY_LEFTBRACE, True),
    "}": (ecodes.KEY_RIGHTBRACE, True),
    "|": (ecodes.KEY_BACKSLASH, True),
    ":": (ecodes.KEY_SEMICOLON, True),
    '"': (ecodes.KEY_APOSTROPHE, True),
    "<": (ecodes.KEY_COMMA, True),
    ">": (ecodes.KEY_DOT, True),
    "?": (ecodes.KEY_SLASH, True),
    # Whitespace
    " ": (ecodes.KEY_SPACE, False),
    "\n": (ecodes.KEY_ENTER, False),
    "\t": (ecodes.KEY_TAB, False),
} if EVDEV_AVAILABLE else {}

# Special key name -> evdev keycode (no character output)
SPECIAL_KEYCODES = {
    "Backspace": ecodes.KEY_BACKSPACE,
    "Tab": ecodes.KEY_TAB,
    "Caps": ecodes.KEY_CAPSLOCK,
    "Enter": ecodes.KEY_ENTER,
    "LShift": ecodes.KEY_LEFTSHIFT,
    "RShift": ecodes.KEY_RIGHTSHIFT,
    "Ctrl": ecodes.KEY_LEFTCTRL,
    "Alt": ecodes.KEY_LEFTALT,
    "Space": ecodes.KEY_SPACE,
    "Esc": ecodes.KEY_ESC,
    "F1": ecodes.KEY_F1, "F2": ecodes.KEY_F2,
    "F3": ecodes.KEY_F3, "F4": ecodes.KEY_F4,
    "F5": ecodes.KEY_F5, "F6": ecodes.KEY_F6,
    "F7": ecodes.KEY_F7, "F8": ecodes.KEY_F8,
    "F9": ecodes.KEY_F9, "F10": ecodes.KEY_F10,
    "F11": ecodes.KEY_F11, "F12": ecodes.KEY_F12,
    "Del": ecodes.KEY_DELETE,
    "Ins": ecodes.KEY_INSERT,
    "Home": ecodes.KEY_HOME,
    "End": ecodes.KEY_END,
    "PgUp": ecodes.KEY_PAGEUP,
    "PgDn": ecodes.KEY_PAGEDOWN,
    "Up": ecodes.KEY_UP,
    "Down": ecodes.KEY_DOWN,
    "Left": ecodes.KEY_LEFT,
    "Right": ecodes.KEY_RIGHT,
} if EVDEV_AVAILABLE else {}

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
        # Prevent the keyboard window from stealing focus from other apps
        self.root.attributes("-topmost", True)
        self.root.overrideredirect(False)

        self.shift_active = False
        self.caps_active = False
        self.shift_buttons = []
        self.caps_button = None
        self.letter_buttons = {}  # label -> button widget

        self.device_fd = None
        self.uinput_dev = None

        self._open_device()
        self._open_uinput()

        self._drag_offset_x = 0
        self._drag_offset_y = 0

        self._build_drag_bar()
        self._build_display()
        self._build_keyboard()
        self._build_status_bar()

        # Try to prevent keyboard window from taking focus
        self.root.after(100, self._setup_no_focus)

    # ------------------------------------------------------------------
    # Device setup
    # ------------------------------------------------------------------
    def _open_device(self):
        """Open /dev/vkbd for writing."""
        try:
            self.device_fd = os.open(DEVICE_PATH, os.O_WRONLY)
        except OSError as e:
            self.device_fd = None
            print(f"[vkbd_gui] Warning: Cannot open {DEVICE_PATH}: {e}")

    def _open_uinput(self):
        """Create a uinput virtual keyboard for injecting into other apps."""
        if not EVDEV_AVAILABLE:
            return

        # --- Step 1: Pre-flight checks on /dev/uinput ---
        uinput_path = "/dev/uinput"
        if not os.path.exists(uinput_path):
            print(f"[vkbd_gui] ERROR: {uinput_path} does not exist.")
            print(f"[vkbd_gui]   The uinput kernel module may not be loaded.")
            print(f"[vkbd_gui]   Try: sudo modprobe uinput")
            return

        # Check read/write access
        if not os.access(uinput_path, os.R_OK | os.W_OK):
            import stat
            st = os.stat(uinput_path)
            mode = stat.filemode(st.st_mode)
            print(f"[vkbd_gui] ERROR: Cannot read/write {uinput_path}")
            print(f"[vkbd_gui]   Current permissions: {mode}  uid={st.st_uid} gid={st.st_gid}")
            print(f"[vkbd_gui]   Running as: uid={os.getuid()} gid={os.getgid()}")
            print(f"[vkbd_gui]   Fix: sudo chmod 666 {uinput_path}")
            return

        # --- Step 2: Build and validate key capabilities ---
        all_keys = set()
        for char, (keycode, _) in CHAR_TO_KEYCODE.items():
            # Validate each keycode is a real integer within the valid range
            if not isinstance(keycode, int) or keycode < 0 or keycode > ecodes.KEY_MAX:
                print(f"[vkbd_gui] WARNING: Invalid keycode {keycode} for char '{char}', skipping")
                continue
            all_keys.add(keycode)

        for name, keycode in SPECIAL_KEYCODES.items():
            if not isinstance(keycode, int) or keycode < 0 or keycode > ecodes.KEY_MAX:
                print(f"[vkbd_gui] WARNING: Invalid keycode {keycode} for special key '{name}', skipping")
                continue
            all_keys.add(keycode)

        all_keys.add(ecodes.KEY_LEFTSHIFT)

        sorted_keys = sorted(all_keys)
        print(f"[vkbd_gui] Registering {len(sorted_keys)} key capabilities")
        print(f"[vkbd_gui]   Key range: {min(sorted_keys)}-{max(sorted_keys)} (KEY_MAX={ecodes.KEY_MAX})")

        # --- Step 3: Create UInput with explicit device identity ---
        try:
            self.uinput_dev = UInput(
                events={ecodes.EV_KEY: sorted_keys},
                name="vkbd-virtual-keyboard",
                vendor=0x1,
                product=0x1,
                version=1,
            )
            devnode = getattr(self.uinput_dev, 'device', None)
            devpath = getattr(devnode, 'path', 'unknown') if devnode else 'unknown'
            print(f"[vkbd_gui] uinput device created successfully")
            print(f"[vkbd_gui]   Device node: {devpath}")
            print(f"[vkbd_gui]   Name: vkbd-virtual-keyboard")
            print(f"[vkbd_gui]   Vendor: 0x0001  Product: 0x0001  Version: 1")
            print(f"[vkbd_gui]   Typing into other apps is now ACTIVE")

        except OSError as e:
            self.uinput_dev = None
            err = e.errno
            print(f"[vkbd_gui] ERROR: UInput creation failed with OSError")
            print(f"[vkbd_gui]   Message : {e}")
            print(f"[vkbd_gui]   errno   : {err} ({errno.errorcode.get(err, 'UNKNOWN')})")

            if err == errno.EACCES:
                print(f"[vkbd_gui]   Cause: Permission denied on /dev/uinput")
                print(f"[vkbd_gui]   Fix:   sudo chmod 666 /dev/uinput")
            elif err == errno.EINVAL:
                print(f"[vkbd_gui]   Cause: Invalid argument — likely a bad keycode in capabilities")
                print(f"[vkbd_gui]   The UI_DEV_CREATE ioctl rejected the device configuration")
                print(f"[vkbd_gui]   Check: kernel version, KEY_MAX, and registered keycodes")
            elif err == errno.ENODEV or err == errno.ENOENT:
                print(f"[vkbd_gui]   Cause: uinput device/module not available")
                print(f"[vkbd_gui]   Fix:   sudo modprobe uinput")
            else:
                print(f"[vkbd_gui]   Full traceback:")
                traceback.print_exc()

        except Exception as e:
            self.uinput_dev = None
            print(f"[vkbd_gui] ERROR: Unexpected exception during UInput creation")
            print(f"[vkbd_gui]   Type: {type(e).__name__}")
            print(f"[vkbd_gui]   Message: {e}")
            print(f"[vkbd_gui]   Full traceback:")
            traceback.print_exc()

    def _setup_no_focus(self):
        """Attempt to set override-redirect so the window doesn't steal focus."""
        try:
            self.root.wm_attributes("-type", "dock")
        except tk.TclError:
            pass

    # ------------------------------------------------------------------
    # Send keystrokes
    # ------------------------------------------------------------------
    def _send_to_device(self, char):
        """Send a character to /dev/vkbd."""
        if self.device_fd is not None:
            try:
                os.write(self.device_fd, char.encode("ascii"))
                return True
            except OSError:
                return False
        return False

    def _inject_key(self, keycode, shift=False):
        """Inject a key event via uinput so other apps receive it."""
        if self.uinput_dev is None:
            return
        try:
            if shift:
                self.uinput_dev.write(ecodes.EV_KEY, ecodes.KEY_LEFTSHIFT, 1)
                self.uinput_dev.syn()
            self.uinput_dev.write(ecodes.EV_KEY, keycode, 1)  # key down
            self.uinput_dev.syn()
            self.uinput_dev.write(ecodes.EV_KEY, keycode, 0)  # key up
            self.uinput_dev.syn()
            if shift:
                self.uinput_dev.write(ecodes.EV_KEY, ecodes.KEY_LEFTSHIFT, 0)
                self.uinput_dev.syn()
        except Exception as e:
            print(f"[vkbd_gui] uinput inject error: {e}")

    # ------------------------------------------------------------------
    # Key press handler
    # ------------------------------------------------------------------
    def _on_key_press(self, label, char):
        """Handle a regular key button click."""
        use_upper = self.shift_active or self.caps_active

        if char and char.isalpha():
            actual_char = char.upper() if use_upper else char.lower()
        elif char and self.shift_active:
            actual_char = char  # symbol keys already carry the shifted char
        else:
            actual_char = char

        # 1) Send to /dev/vkbd
        if actual_char:
            self._send_to_device(actual_char)

        # 2) Inject into system via uinput
        if EVDEV_AVAILABLE and actual_char and actual_char in CHAR_TO_KEYCODE:
            keycode, needs_shift = CHAR_TO_KEYCODE[actual_char]
            self._inject_key(keycode, shift=needs_shift)

        # 3) Update display
        if actual_char:
            self.text_display.configure(state=tk.NORMAL)
            self.text_display.insert(tk.END, actual_char)
            self.text_display.see(tk.END)
            self.text_display.configure(state=tk.DISABLED)

        self._set_status(f"Key: {repr(actual_char)}  ->  /dev/vkbd + uinput")

        # Release shift after one key (like real keyboard behavior)
        if self.shift_active and not self.caps_active:
            self.shift_active = False
            self._update_shift_display()

    def _on_special_key(self, name):
        """Handle special key presses (Backspace, Shift, etc.)."""
        if name == "Backspace":
            # Remove last char from display
            self.text_display.configure(state=tk.NORMAL)
            content = self.text_display.get("1.0", tk.END)
            if len(content) > 1:  # always has trailing \n
                self.text_display.delete("end-2c", "end-1c")
            self.text_display.configure(state=tk.DISABLED)
            # Send backspace to device + uinput
            self._send_to_device("\b")
            if EVDEV_AVAILABLE:
                self._inject_key(SPECIAL_KEYCODES["Backspace"])

        elif name in ("LShift", "RShift"):
            self.shift_active = not self.shift_active
            self._update_shift_display()

        elif name == "Caps":
            self.caps_active = not self.caps_active
            self._update_shift_display()
            if EVDEV_AVAILABLE:
                self._inject_key(SPECIAL_KEYCODES["Caps"])

        elif name == "Tab":
            self._on_key_press("Tab", "\t")

        elif name == "Enter":
            self._on_key_press("Enter", "\n")

        elif name == "Space":
            self._on_key_press("Space", " ")

        elif name in ("Ctrl", "Alt"):
            # Toggle modifier - inject only
            if EVDEV_AVAILABLE and name in SPECIAL_KEYCODES:
                self._inject_key(SPECIAL_KEYCODES[name])
            self._set_status(f"{name} pressed")

        elif name in SPECIAL_KEYCODES:
            # F-keys, arrows, etc. - inject only
            if EVDEV_AVAILABLE:
                self._inject_key(SPECIAL_KEYCODES[name])
            self._set_status(f"{name} pressed")

    def _update_shift_display(self):
        """Update button labels and colors based on Shift/Caps state."""
        use_upper = self.shift_active or self.caps_active
        for label, btn in self.letter_buttons.items():
            if label.isalpha() and len(label) == 1:
                btn.configure(text=label.upper() if use_upper else label.lower())
        # Highlight shift buttons
        color = ACTIVE_SHIFT_BG if self.shift_active else SPECIAL_BG
        for btn in self.shift_buttons:
            btn.configure(bg=color)
        # Highlight caps button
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
        """Draggable title bar — click and drag to move the keyboard."""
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
        """Build the text display area."""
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
        """Build the full keyboard."""
        kb = tk.Frame(self.root, bg=BG_COLOR, padx=8, pady=4)
        kb.pack()

        # ---- Row 0: Esc, F1-F12 ----
        r0 = tk.Frame(kb, bg=BG_COLOR)
        r0.pack(anchor="w", pady=1)
        self._special(r0, "Esc", w=4)
        self._spacer(r0, 10)
        for i in range(1, 13):
            self._special(r0, f"F{i}", w=4)

        # ---- Row 1: `  1 2 3 4 5 6 7 8 9 0 - = Backspace ----
        r1 = tk.Frame(kb, bg=BG_COLOR)
        r1.pack(anchor="w", pady=1)
        normal_r1 = ["`", "1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "-", "="]
        shift_r1  = ["~", "!", "@", "#", "$", "%", "^", "&", "*", "(", ")", "_", "+"]
        for n, s in zip(normal_r1, shift_r1):
            self._dual_key(r1, n, s)
        self._special(r1, "Backspace", w=8)

        # ---- Row 2: Tab Q W E R T Y U I O P [ ] \ ----
        r2 = tk.Frame(kb, bg=BG_COLOR)
        r2.pack(anchor="w", pady=1)
        self._special(r2, "Tab", w=6)
        for ch in "QWERTYUIOP":
            self._letter(r2, ch)
        self._dual_key(r2, "[", "{")
        self._dual_key(r2, "]", "}")
        self._dual_key(r2, "\\", "|")

        # ---- Row 3: Caps A S D F G H J K L ; ' Enter ----
        r3 = tk.Frame(kb, bg=BG_COLOR)
        r3.pack(anchor="w", pady=1)
        self.caps_button = self._special(r3, "Caps", w=7)
        for ch in "ASDFGHJKL":
            self._letter(r3, ch)
        self._dual_key(r3, ";", ":")
        self._dual_key(r3, "'", '"')
        self._special(r3, "Enter", w=9)

        # ---- Row 4: Shift Z X C V B N M , . / Shift ----
        r4 = tk.Frame(kb, bg=BG_COLOR)
        r4.pack(anchor="w", pady=1)
        self.shift_buttons.append(self._special(r4, "LShift", w=9, label="Shift"))
        for ch in "ZXCVBNM":
            self._letter(r4, ch)
        self._dual_key(r4, ",", "<")
        self._dual_key(r4, ".", ">")
        self._dual_key(r4, "/", "?")
        self.shift_buttons.append(self._special(r4, "RShift", w=9, label="Shift"))

        # ---- Row 5: Ctrl Alt Space Alt Ctrl | arrows ----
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
        """Create a styled button."""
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
        """Add a letter key."""
        btn = self._make_button(
            parent, ch.lower(), lambda c=ch: self._on_key_press(c, c), width=4
        )
        self.letter_buttons[ch] = btn
        return btn

    def _dual_key(self, parent, normal, shifted):
        """Add a key with normal/shifted characters (e.g., 1/!)."""
        display = f"{shifted}\n{normal}"
        def handler(n=normal, s=shifted):
            if self.shift_active:
                self._on_key_press(s, s)
            else:
                self._on_key_press(n, n)
        self._make_button(parent, display, handler, width=4, font=KEY_FONT_SMALL)

    def _special(self, parent, name, w=4, label=None, pack_side=tk.LEFT):
        """Add a special key (Shift, Enter, etc.)."""
        btn = self._make_button(
            parent, label or name,
            lambda n=name: self._on_special_key(n),
            width=w, bg=SPECIAL_BG, pack_side=pack_side,
        )
        return btn

    def _spacer(self, parent, width_px):
        """Add empty spacing."""
        tk.Frame(parent, width=width_px, bg=BG_COLOR).pack(side=tk.LEFT)

    # ------------------------------------------------------------------
    # Status bar
    # ------------------------------------------------------------------
    def _build_status_bar(self):
        frame = tk.Frame(self.root, bg="#1e1e1e", padx=8, pady=4)
        frame.pack(fill=tk.X, side=tk.BOTTOM)

        vkbd_ok = self.device_fd is not None
        uinput_ok = self.uinput_dev is not None

        vkbd_text = f"/dev/vkbd [{'OK' if vkbd_ok else 'N/A'}]"
        uinput_text = f"uinput [{'OK' if uinput_ok else 'N/A'}]"

        vkbd_color = "#00ff88" if vkbd_ok else "#ff4444"
        uinput_color = "#00ff88" if uinput_ok else "#ff4444"

        tk.Label(frame, text=vkbd_text, font=STATUS_FONT,
                 fg=vkbd_color, bg="#1e1e1e").pack(side=tk.LEFT, padx=(0, 15))
        tk.Label(frame, text=uinput_text, font=STATUS_FONT,
                 fg=uinput_color, bg="#1e1e1e").pack(side=tk.LEFT)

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
        if self.uinput_dev is not None:
            try:
                self.uinput_dev.close()
            except Exception:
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
