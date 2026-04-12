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
sudo apt install build-essential linux-headers-$(uname -r) gcc make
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

## GUI Virtual Keyboard

A full QWERTY GUI keyboard built with Python + Tkinter.

### Prerequisites

```bash
sudo apt install python3 python3-tk
```

### Run

```bash
# Ensure module is loaded and device is accessible
sudo insmod kernel_driver/vkbd.ko
sudo chmod 666 /dev/vkbd

# Launch the GUI keyboard
python3 user_app/virtual_keyboard.py
```

### GUI Layout

```
+----------------------------------------------------+
| Typed Output:                                      |
| [  display area showing typed characters         ] |
+----------------------------------------------------+
| [1] [2] [3] [4] [5] [6] [7] [8] [9] [0]          |
| [Q] [W] [E] [R] [T] [Y] [U] [I] [O] [P]          |
|  [A] [S] [D] [F] [G] [H] [J] [K] [L]              |
|   [Z] [X] [C] [V] [B] [N] [M]                      |
|        [     Space     ] [ Enter ]                  |
+----------------------------------------------------+
| Device: /dev/vkbd [CONNECTED]           Ready      |
+----------------------------------------------------+
```

### Example: Click "H" then "I"

**GUI text display shows:** `HI`

**dmesg output:**
```
[xxxx.xxx] [vkbd] Device opened
[xxxx.xxx] [vkbd] Received 1 bytes from user: H
[xxxx.xxx] [vkbd] Received 1 bytes from user: I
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
