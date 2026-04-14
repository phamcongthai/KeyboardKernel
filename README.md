# Virtual Keyboard Subsystem (Linux Input Edition)

A Linux kernel module plus user-space tooling that emulates a physical
keyboard. The driver registers itself with the **Linux Input Subsystem** as
an `input_dev`, and any process that can write to `/dev/vkbd` can inject
real keystrokes into whatever application currently has focus — no
`uinput`, no `evdev` dependency in user-space.

## Architecture

```
+-----------------------+         struct vkbd_event          +---------------------+
|  GUI (Python/Tk)      | --- (keycode:u16, value:u8) -----> |   /dev/vkbd (cdev)  |
|  CLI (vkbd_app)       |   packed 3-byte records stream      |        vkbd.c       |
+-----------------------+                                    +----------+----------+
                                                                        |
                                                         input_report_key(keycode, value)
                                                                 input_sync()
                                                                        |
                                                                        v
                                                        +-------------------------------+
                                                        |  Linux Input Subsystem        |
                                                        |  (evdev -> X11/Wayland/tty)   |
                                                        +-------------------------------+
```

The driver advertises `EV_KEY` + `EV_REP` capabilities for every standard
keyboard keycode. It is visible in `/proc/bus/input/devices` and owns a
`/dev/input/eventN` node just like any real USB/PS2 keyboard.

## Wire Protocol

Events are written to `/dev/vkbd` as a stream of packed records:

```c
struct vkbd_event {
    uint16_t keycode;   /* linux/input-event-codes.h  (KEY_A, KEY_LEFTSHIFT, ...) */
    uint8_t  value;     /* 0=release  1=press  2=autorepeat */
} __attribute__((packed));   /* 3 bytes on every ABI */
```

Callers MUST write whole records — `count % 3 != 0` is rejected with
`-EINVAL`. To type an uppercase `A` the caller emits four events:

```
{KEY_LEFTSHIFT, PRESS}  {KEY_A, PRESS}  {KEY_A, RELEASE}  {KEY_LEFTSHIFT, RELEASE}
```

The driver also keeps a 256-slot kfifo ring of the most recent events.
Reading `/dev/vkbd` drains that ring as packed `vkbd_event` records —
useful for tests and diagnostics.

## Project Structure

```
KeyboardKernal/
├── kernel_driver/
│   ├── vkbd.h              # Shared wire-protocol header (struct vkbd_event)
│   ├── vkbd.c              # Kernel module: cdev + input_dev registration
│   └── Makefile            # Out-of-tree kernel module build
├── user_app/
│   ├── vkbd_app.c          # CLI that emits struct vkbd_event records
│   ├── virtual_keyboard.py # Tk GUI that emits struct vkbd_event records
│   └── Makefile            # Builds vkbd_app (includes ../kernel_driver)
├── Plan.md
├── README.md
├── knowledge.txt
└── requirements.txt
```

## Dependencies

All work inside a Linux VM (Ubuntu 20.04+ recommended).

```bash
sudo apt update
sudo apt install -y build-essential linux-headers-$(uname -r) gcc make \
                    python3 python3-tk
```

Nothing else. The GUI deliberately uses **only** the Python standard
library (`tkinter`, `os`, `struct`) — `python3-evdev` is no longer
required and `/dev/uinput` is no longer touched.

Verify:

```bash
ls /lib/modules/$(uname -r)/build           # kernel headers
python3 -c "import tkinter; print('tk OK')" # Tk present
```

## Build & Load

```bash
# 1. Build the kernel module
cd kernel_driver/
make
# -> vkbd.ko

# 2. Load and expose the device
sudo insmod vkbd.ko
sudo chmod 666 /dev/vkbd

# 3. Confirm the input device exists
cat /proc/bus/input/devices | grep -A2 "Virtual Keyboard Subsystem"
ls /dev/input/by-path/ | grep vkbd || ls /dev/input/event*

# 4. Build the CLI
cd ../user_app/
make
# -> vkbd_app
```

Expected `dmesg` on insmod:

```
[vkbd] loading virtual keyboard subsystem driver
[vkbd] major=XXX minor=0
[vkbd] /dev/vkbd created
[vkbd] registered input device "Virtual Keyboard Subsystem"
[vkbd] driver loaded successfully
```

## CLI Usage (`vkbd_app`)

```bash
# Type an arbitrary string (letters, digits, shifted symbols, space)
./vkbd_app type "Hello, Kernel!"

# Tap a single keycode (28 = KEY_ENTER, 1 = KEY_ESC)
./vkbd_app key 28

# Send a single raw event
#   value: 0=release, 1=press, 2=autorepeat
./vkbd_app raw 30 1   # press KEY_A
./vkbd_app raw 30 0   # release KEY_A

# Drain the diagnostic trace ring
./vkbd_app read
```

Give another app focus, run `./vkbd_app type "hi"`, and "hi" appears in
that app — the path is `vkbd_app -> /dev/vkbd -> input_report_key ->
evdev -> focused window`.

## GUI Usage (`virtual_keyboard.py`)

```bash
sudo insmod kernel_driver/vkbd.ko
sudo chmod 666 /dev/vkbd
sudo python3 user_app/virtual_keyboard.py
```

Features:

- Full QWERTY layout (letters, digits, shifted symbols, F1–F12, arrows,
  Home/End/PgUp/PgDn, Ins/Del).
- Shift / Caps / Ctrl / Alt with visual feedback.
- Draggable title bar — grab the dark strip at the top to move the window.
- Always-on-top so it stays visible while another app has focus.
- Every click is translated into packed `struct vkbd_event` records and
  written to `/dev/vkbd`. The kernel replays them into the input layer.

Status bar should read `/dev/vkbd [OK]   protocol: struct vkbd_event`.

## Verification

```bash
# 1. Open a text editor or Firefox address bar and give it focus.
# 2. In another terminal:
./vkbd_app type "hello world"
# 3. The string appears in the focused app.

# 4. Watch the driver's view of events:
./vkbd_app read
#   keycode=35   value=1 (PRESS)
#   keycode=35   value=0 (RELEASE)
#   ...

# 5. Confirm kernel-side activity:
sudo dmesg | tail
```

## Unload

```bash
sudo rmmod vkbd
sudo dmesg | tail -3
```

Expected:

```
[vkbd] input device unregistered
[vkbd] driver unloaded
```

## Advanced (Phase 2) Notes

- `kfifo` is already used for the diagnostic trace ring (thread-safe,
  lock-free on the producer/consumer boundary).
- `pr_info` / `pr_debug` are used throughout for traceability —
  enable the driver's `pr_debug` output with:
  ```bash
  echo 'file vkbd.c +p' | sudo tee /sys/kernel/debug/dynamic_debug/control
  ```
- `poll` / `fasync` hooks are not yet wired up; adding them is the
  natural next step for async consumers of the trace ring.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `insmod: Invalid module format` | Rebuild against the running kernel: `make clean && make` after `sudo apt install linux-headers-$(uname -r)` |
| `open(/dev/vkbd): Permission denied` | `sudo chmod 666 /dev/vkbd` |
| `write: Invalid argument` | The caller sent a partial record; every write must be a multiple of 3 bytes |
| Keystrokes don't reach the target app | Confirm the target app has focus; confirm `/proc/bus/input/devices` lists "Virtual Keyboard Subsystem" |
| `ModuleNotFoundError: tkinter` | `sudo apt install python3-tk` |
