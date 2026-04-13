# Virtual Keyboard Kernel Driver

A Linux kernel module (character device driver) paired with a user-space application that simulates a virtual keyboard. The user-space app sends keystroke data to the kernel driver via `/dev/vkbd`, and the driver stores it in a kernel buffer for read-back.

## Project Structure

```
KeyboardKernal/
├── kernel_driver/
│   ├── vkbd.c          # Kernel module source (character device driver)
│   └── Makefile         # Kernel module build file
├── user_app/
│   ├── vkbd_app.c           # CLI virtual keyboard application (C)
│   ├── virtual_keyboard.py  # GUI virtual keyboard (Python + Tkinter)
│   └── Makefile             # CLI app build file
├── Plan.md              # Design plan and architecture
├── README.md            # This file
├── knowledge.txt        # Technical reference material
└── requirements.txt     # Project requirements
```

## Prerequisites

Run these inside your **Linux VM** (Ubuntu 20.04+ recommended):

```bash
sudo apt update
sudo apt install build-essential linux-headers-$(uname -r) gcc make python3 python3-tk python3-evdev
```

---

## Step-by-Step Testing Guide

### Step 1: Build the Kernel Module

```bash
cd kernel_driver/
make
```

**Expected result:** `vkbd.ko` file is created in `kernel_driver/`.

### Step 2: Load the Module

```bash
sudo insmod vkbd.ko
```

### Step 3: Check dmesg Logs

```bash
dmesg | tail -5
```

**Expected output:**
```
[xxxx.xxx] [vkbd] Initializing virtual keyboard driver
[xxxx.xxx] [vkbd] Registered with major number 240
[xxxx.xxx] [vkbd] Device class created
[xxxx.xxx] [vkbd] Device node created at /dev/vkbd
[xxxx.xxx] [vkbd] Driver loaded successfully
```

### Step 4: Verify Module is Loaded

```bash
lsmod | grep vkbd
```

**Expected output:**
```
vkbd                   16384  0
```

```bash
cat /proc/devices | grep vkbd
```

**Expected output:**
```
240 vkbd
```

### Step 5: Verify Device Node

```bash
ls -l /dev/vkbd
```

**Expected output:**
```
crw-------  1 root root  240, 0  ...  /dev/vkbd
```

### Step 6: Set Device Permissions

```bash
sudo chmod 666 /dev/vkbd
```

### Step 7: Build the User-Space App

```bash
cd user_app/
make
```

**Expected result:** `vkbd_app` executable is created.

### Step 8: Send Keystrokes to the Driver

```bash
./vkbd_app write "Hello Kernel"
```

**Expected console output:**
```
[vkbd_app] Sent 12 bytes to /dev/vkbd
```

### Step 9: Verify Kernel Received Data

```bash
dmesg | tail -3
```

**Expected output:**
```
[xxxx.xxx] [vkbd] Device opened
[xxxx.xxx] [vkbd] Received 12 bytes from user: Hello Kernel
[xxxx.xxx] [vkbd] Device closed
```

### Step 10: Read Back from the Device

```bash
./vkbd_app read
```

**Expected console output:**
```
[vkbd_app] Read 12 bytes from /dev/vkbd: Hello Kernel
```

### Step 11: Verify Read in dmesg

```bash
dmesg | tail -3
```

**Expected output:**
```
[xxxx.xxx] [vkbd] Device opened
[xxxx.xxx] [vkbd] Sent 12 bytes to user
[xxxx.xxx] [vkbd] Device closed
```

### Step 12: Unload the Module

```bash
sudo rmmod vkbd
dmesg | tail -2
```

**Expected output:**
```
[xxxx.xxx] [vkbd] Device node destroyed
[xxxx.xxx] [vkbd] Driver unloaded successfully
```

---

## Quick Test (All-in-One)

```bash
# Build everything
cd kernel_driver && make && cd ../user_app && make && cd ..

# Load module
sudo insmod kernel_driver/vkbd.ko
sudo chmod 666 /dev/vkbd

# Write and read
user_app/vkbd_app write "Test keystroke data"
user_app/vkbd_app read

# Check kernel logs
dmesg | tail -10

# Cleanup
sudo rmmod vkbd
```

---

## GUI Virtual Keyboard (Full Layout + System Input)

A full-size GUI virtual keyboard that can **type into any Linux application** (Firefox, Terminal, LibreOffice, etc.) using the Linux `uinput` subsystem.

### Features

- Full QWERTY layout: letters, numbers, symbols, F1-F12, arrow keys
- Dual-label keys showing normal/shifted characters (e.g., `! / 1`)
- Shift and Caps Lock with visual toggle feedback
- Modifier keys: Ctrl, Alt, Tab, Backspace, Delete, Esc
- Navigation keys: arrows, Home, End, PgUp, PgDn, Ins, Del
- **Types into other apps** via Linux `uinput` (appears as a real keyboard)
- Sends every keystroke to `/dev/vkbd` (kernel driver) simultaneously
- Always-on-top window so you can click buttons while another app has focus

### Prerequisites

```bash
sudo apt install python3 python3-tk python3-evdev
```

### Run

```bash
# 1. Load kernel module and set permissions
sudo insmod kernel_driver/vkbd.ko
sudo chmod 666 /dev/vkbd

# 2. Allow uinput access (needed to type into other apps)
sudo chmod 666 /dev/uinput

# 3. Launch the GUI keyboard
python3 user_app/virtual_keyboard.py
```

### GUI Layout

```
+--------------------------------------------------------------------------+
| Typed Output:                                                            |
| [  display area showing typed characters                               ] |
+--------------------------------------------------------------------------+
| [Esc]     [F1][F2][F3][F4][F5][F6][F7][F8][F9][F10][F11][F12]           |
| [~ `][1!][2@][3#][4$][5%][6^][7&][8*][9(][0)][-_][=+][Backspace]        |
| [Tab ][Q][W][E][R][T][Y][U][I][O][P][[{][]}][\|]                        |
| [Caps  ][A][S][D][F][G][H][J][K][L][;:]['"][  Enter  ]                  |
| [ Shift  ][Z][X][C][V][B][N][M][,<][.>][/?][ Shift  ]                   |
| [Ctrl][Alt][          Space              ][Alt][Ctrl]  [<][^v][>]        |
+--------------------------------------------------------------------------+
| /dev/vkbd [OK]   uinput [OK]                              Ready         |
+--------------------------------------------------------------------------+
```

### How to Type into Firefox (Example)

1. Run the virtual keyboard (see above)
2. Open Firefox in your Linux VM
3. Click on the Firefox address bar or search box
4. Click buttons on the virtual keyboard GUI
5. Characters appear in Firefox as if typed on a real keyboard

### Example: Click "H" then "I"

**GUI text display shows:** `hi`

**Firefox/other app receives:** `hi` (typed into the focused input field)

**dmesg output:**
```
[xxxx.xxx] [vkbd] Device opened
[xxxx.xxx] [vkbd] Received 1 bytes from user: h
[xxxx.xxx] [vkbd] Received 1 bytes from user: i
```

### Status Bar

The bottom status bar shows connection status for both outputs:

| Status | Meaning |
|--------|---------|
| `/dev/vkbd [OK]` | Kernel driver connected, keystrokes logged in dmesg |
| `/dev/vkbd [N/A]` | Module not loaded, run `sudo insmod vkbd.ko` |
| `uinput [OK]` | System input active, typing works in other apps |
| `uinput [N/A]` | Cannot inject keys, run `sudo chmod 666 /dev/uinput` |

---

## Alternative Testing (Without User App)

You can also test the driver directly using shell commands:

```bash
# Write to device
echo "Hello from shell" > /dev/vkbd

# Read from device
cat /dev/vkbd

# Check kernel logs
dmesg | tail -5
```

---

## Troubleshooting

| Problem | Solution |
|---------|----------|
| `insmod: ERROR: could not insert module` | Check `dmesg` for details; ensure kernel headers match |
| `Permission denied` on `/dev/vkbd` | Run `sudo chmod 666 /dev/vkbd` |
| `No such file or directory` for `/dev/vkbd` | Module not loaded; run `sudo insmod vkbd.ko` |
| Build fails with missing headers | Run `sudo apt install linux-headers-$(uname -r)` |
| `Device or resource busy` | Another process has the device open; close it first |
| `uinput [N/A]` in status bar | Run `sudo chmod 666 /dev/uinput` or run the app with `sudo` |
| `python-evdev not installed` | Run `sudo apt install python3-evdev` or `pip3 install evdev` |
| Keyboard doesn't type into Firefox | Ensure `uinput [OK]` shows in status bar; click Firefox first, then click keys |
