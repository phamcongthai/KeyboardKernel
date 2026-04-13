# Virtual Keyboard Kernel Driver

A Linux kernel module (character device driver) paired with a user-space application that simulates a virtual keyboard. The user-space app sends keystroke data to the kernel driver via `/dev/vkbd`, and the driver stores it in a kernel buffer for read-back. The GUI virtual keyboard can **type into any Linux application** (Firefox, Terminal, etc.) via the Linux `uinput` subsystem.

## Project Structure

```
KeyboardKernal/
├── kernel_driver/
│   ├── vkbd.c               # Kernel module source (character device driver)
│   └── Makefile              # Kernel module build file
├── user_app/
│   ├── vkbd_app.c            # CLI virtual keyboard application (C)
│   ├── virtual_keyboard.py   # GUI virtual keyboard (Python + Tkinter + evdev)
│   └── Makefile              # CLI app build file
├── Plan.md                   # Design plan and architecture
├── README.md                 # This file
├── knowledge.txt             # Technical reference material
└── requirements.txt          # Project requirements
```

---

## MANDATORY: Install All Dependencies First

**You MUST install ALL of the following packages BEFORE building or testing anything.**
Skipping any package will cause build failures or `[N/A]` errors at runtime.

Run these commands inside your **Linux VM** (Ubuntu 20.04+ recommended):

```bash
# Step 1: Update package list
sudo apt update

# Step 2: Install build tools and kernel headers (for compiling the kernel module)
sudo apt install -y build-essential linux-headers-$(uname -r) gcc make

# Step 3: Install Python and Tkinter (for the GUI keyboard)
sudo apt install -y python3 python3-tk

# Step 4: Install python3-evdev (REQUIRED for typing into other apps like Firefox)
# WITHOUT this library, uinput will show [N/A] and the keyboard CANNOT type into other apps
sudo apt install -y python3-evdev
```

**If `python3-evdev` is not available via apt**, install it with pip:

```bash
pip3 install evdev
```

### Verify All Dependencies Are Installed

```bash
# Verify kernel headers
ls /lib/modules/$(uname -r)/build

# Verify Python + Tkinter
python3 -c "import tkinter; print('Tkinter OK')"

# Verify python-evdev (THIS IS THE MOST COMMON MISSING PACKAGE)
python3 -c "from evdev import UInput, ecodes; print('evdev OK')"
```

**All three checks MUST print OK before proceeding.** If any check fails, go back and install the missing package.

---

## Step-by-Step Testing Guide (Use sudo)

### Step 1: Build the Kernel Module

```bash
cd kernel_driver/
sudo make
```

**Expected result:** `vkbd.ko` file is created.

### Step 2: Load the Module

```bash
sudo insmod vkbd.ko
```

### Step 3: Check dmesg Logs

```bash
sudo dmesg | tail -5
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
sudo lsmod | grep vkbd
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

### Step 7: Build the User-Space CLI App

```bash
cd user_app/
make
```

**Expected result:** `vkbd_app` executable is created.

### Step 8: Send Keystrokes to the Driver (CLI)

```bash
./vkbd_app write "Hello Kernel"
```

**Expected console output:**
```
[vkbd_app] Sent 12 bytes to /dev/vkbd
```

### Step 9: Verify Kernel Received Data

```bash
sudo dmesg | tail -3
```

**Expected output:**
```
[xxxx.xxx] [vkbd] Device opened
[xxxx.xxx] [vkbd] Received 12 bytes from user: Hello Kernel
[xxxx.xxx] [vkbd] Device closed
```

### Step 10: Read Back from the Device (CLI)

```bash
./vkbd_app read
```

**Expected console output:**
```
[vkbd_app] Read 12 bytes from /dev/vkbd: Hello Kernel
```

### Step 11: Verify Read in dmesg

```bash
sudo dmesg | tail -3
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
sudo dmesg | tail -2
```

**Expected output:**
```
[xxxx.xxx] [vkbd] Device node destroyed
[xxxx.xxx] [vkbd] Driver unloaded successfully
```

---

## GUI Virtual Keyboard — Full Test (Use sudo)

### Features

- Full QWERTY layout: letters, numbers, symbols, F1-F12, arrow keys
- Dual-label keys showing normal/shifted characters (e.g., `! / 1`)
- Shift and Caps Lock with visual toggle feedback
- Modifier keys: Ctrl, Alt, Tab, Backspace, Delete, Esc
- Navigation keys: arrows, Home, End, PgUp, PgDn, Ins, Del
- **Types into other apps** via Linux `uinput` (appears as a real keyboard)
- Sends every keystroke to `/dev/vkbd` (kernel driver) simultaneously
- Always-on-top window so you can click buttons while another app has focus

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

### Step-by-Step GUI Test

```bash
# Step 1: Load the kernel module
sudo insmod kernel_driver/vkbd.ko

# Step 2: Set permissions for vkbd device
sudo chmod 666 /dev/vkbd

# Step 3: Load uinput module (REQUIRED for typing into other apps)
sudo modprobe uinput

# Step 4: Set permissions for uinput device
sudo chmod 666 /dev/uinput

# Step 5: Verify both devices are ready
ls -l /dev/vkbd /dev/uinput
# Expected: both should show crw-rw-rw- (666 permissions)

# Step 6: Verify python-evdev is installed (WILL NOT WORK WITHOUT THIS)
python3 -c "from evdev import UInput, ecodes; print('evdev OK')"
# MUST print "evdev OK" — if not, run: sudo apt install python3-evdev

# Step 7: Launch the GUI keyboard with sudo
sudo python3 user_app/virtual_keyboard.py
```

**Expected terminal output on launch:**
```
[vkbd_gui] Registering XX key capabilities
[vkbd_gui]   Key range: 1-108 (KEY_MAX=767)
[vkbd_gui] uinput device created successfully
[vkbd_gui]   Device node: /dev/input/eventXX
[vkbd_gui]   Name: vkbd-virtual-keyboard
[vkbd_gui]   Vendor: 0x0001  Product: 0x0001  Version: 1
[vkbd_gui]   Typing into other apps is now ACTIVE
```

**Expected status bar:** `/dev/vkbd [OK]   uinput [OK]`

**If status bar shows `uinput [N/A]`**, check the terminal output for the exact error and refer to the Troubleshooting section below.

### Test: Typing into Firefox

1. Launch the virtual keyboard (Step 7 above)
2. Verify status bar shows `/dev/vkbd [OK]   uinput [OK]`
3. Open **Firefox** in your Linux VM
4. Click on the **Firefox address bar** (so Firefox has focus)
5. Click buttons on the virtual keyboard GUI: H, E, L, L, O
6. **Firefox address bar** should show: `hello`
7. **GUI "Typed Output" box** should also show: `hello`

### Verify in Kernel Logs

```bash
sudo dmesg | tail -10
```

**Expected output:**
```
[xxxx.xxx] [vkbd] Device opened
[xxxx.xxx] [vkbd] Received 1 bytes from user: h
[xxxx.xxx] [vkbd] Received 1 bytes from user: e
[xxxx.xxx] [vkbd] Received 1 bytes from user: l
[xxxx.xxx] [vkbd] Received 1 bytes from user: l
[xxxx.xxx] [vkbd] Received 1 bytes from user: o
```

This proves the full data flow: **GUI button click -> /dev/vkbd (kernel driver) + uinput (Firefox)**

### Cleanup

```bash
# Close the GUI keyboard (Ctrl+C in terminal or close the window)
# Then unload the kernel module
sudo rmmod vkbd
sudo dmesg | tail -2
```

---

## Quick Test — All-in-One (Copy & Paste)

### CLI Test

```bash
# Build
cd kernel_driver && sudo make && cd ../user_app && make && cd ..

# Load module and set permissions
sudo insmod kernel_driver/vkbd.ko
sudo chmod 666 /dev/vkbd

# Write and read
user_app/vkbd_app write "Test keystroke data"
user_app/vkbd_app read

# Check kernel logs
sudo dmesg | tail -10

# Cleanup
sudo rmmod vkbd
```

### GUI Test

```bash
# Build kernel module
cd kernel_driver && sudo make && cd ..

# Load modules and set permissions
sudo insmod kernel_driver/vkbd.ko
sudo chmod 666 /dev/vkbd
sudo modprobe uinput
sudo chmod 666 /dev/uinput

# Verify dependencies
python3 -c "from evdev import UInput, ecodes; print('evdev OK')"

# Launch GUI keyboard (use sudo)
sudo python3 user_app/virtual_keyboard.py
```

---

## Alternative Testing (Without User App)

You can also test the driver directly using shell commands:

```bash
# Write to device
echo "Hello from shell" > /dev/vkbd

# Read from device
cat /dev/vkbd

# Check kernel logs
sudo dmesg | tail -5
```

---

## Troubleshooting

| Problem | Solution |
|---------|----------|
| `insmod: ERROR: could not insert module` | Run `sudo dmesg` for details; ensure kernel headers match with `sudo apt install linux-headers-$(uname -r)` |
| `Permission denied` on `/dev/vkbd` | Run `sudo chmod 666 /dev/vkbd` |
| `No such file or directory` for `/dev/vkbd` | Module not loaded; run `sudo insmod vkbd.ko` |
| Build fails with missing headers | Run `sudo apt install linux-headers-$(uname -r)` |
| `Device or resource busy` | Another process has the device open; close it first |
| **`uinput [N/A]` in status bar** | **Most likely `python3-evdev` is not installed. Run `sudo apt install python3-evdev` or `pip3 install evdev`. Then also run `sudo modprobe uinput && sudo chmod 666 /dev/uinput`** |
| `ModuleNotFoundError: No module named 'evdev'` | Run `sudo apt install python3-evdev` or `pip3 install evdev` |
| `/dev/uinput` does not exist | Run `sudo modprobe uinput` to load the uinput kernel module |
| Keyboard GUI opens but can't type into Firefox | 1) Check status bar shows `uinput [OK]`. 2) Run with `sudo`. 3) Click Firefox first to give it focus, then click keyboard buttons |
| `Tkinter not found` | Run `sudo apt install python3-tk` |
