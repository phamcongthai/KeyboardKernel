# Plan.md — Virtual Keyboard Kernel Driver System

---

## 1. Key Extracted Insights (from knowledge.txt)

- **Character device driver model** operates through 4 layers: Application -> Character Device File (CDF) -> Character Device Driver -> Character Device
- Entities in the model can exist independently; connections must be established explicitly via registration
- Applications connect to device files by name; device files connect to drivers via **major/minor numbers** (not by name)
- Since kernel 2.6, multiple drivers can share the same major number with different minor numbers
- **Three critical kernel data structures**: `file_operations`, `file`, and `inode` (defined in `<linux/fs.h>`)
- `file_operations` is a collection of function pointers that establishes the connection between the driver and VFS; each open file gets its own set via `f_op`
- A driver must declare a concrete instance of `file_operations` and define the handler functions (open, read, write, release, etc.)
- **Device registration** is a 2-step process:
  1. Create `struct file_operations`, initialize `struct cdev` with `cdev_init()`
  2. Register with VFS using `cdev_add()`
- The `file` structure fields: `f_mode`, `f_pos`, `f_flags`, `f_op`, `private_data`, `f_dentry`
- The `inode` structure: `i_rdev` holds the actual device number; `i_cdev` points to the `struct cdev`
- **Build workflow**: Write Makefile -> `make` -> produces `.ko` file -> `insmod` to load -> `lsmod` to verify -> `cat /proc/devices` for major number -> `dmesg` for logs -> `rmmod` to unload
- VFS decodes file types and routes file operations to the corresponding device driver
- `copy_from_user` / `copy_to_user` are required for safe data transfer between user space and kernel space

---

## 2. System Architecture

```
+--------------------------------------------------+
|                   USER SPACE                      |
|                                                   |
|  +--------------------------------------------+  |
|  |  Virtual Keyboard App (vkbd_app)            |  |
|  |  - Accepts keystroke input via CLI           |  |
|  |  - Writes keystrokes to /dev/vkbd            |  |
|  |  - Reads back stored keystrokes              |  |
|  +--------------------------------------------+  |
|              |  write()       |  read()           |
+--------------+----------------+-------------------+
               |                |
         ======|================|======= Kernel Boundary
               |                |
+--------------+----------------+-------------------+
|                  KERNEL SPACE                     |
|                                                   |
|  +--------------------------------------------+  |
|  |  VFS (Virtual File System)                   |  |
|  |  - Routes syscalls to driver via             |  |
|  |    file_operations                           |  |
|  +--------------------------------------------+  |
|              |                |                    |
|  +--------------------------------------------+  |
|  |  vkbd_driver (Character Device Driver)       |  |
|  |  - Registered via cdev_init() + cdev_add()   |  |
|  |  - file_operations: open, read, write,       |  |
|  |    release                                   |  |
|  |  - Kernel buffer stores received keystrokes  |  |
|  |  - printk logging on all operations          |  |
|  +--------------------------------------------+  |
|              |                                    |
|  +--------------------------------------------+  |
|  |  Kernel Buffer (circular, 1024 bytes)        |  |
|  |  - Written by user-space via write()         |  |
|  |  - Read back by user-space via read()        |  |
|  +--------------------------------------------+  |
|                                                   |
+---------------------------------------------------+
```

### Data Flow

```
Virtual Keyboard App
    |
    | open("/dev/vkbd", O_WRONLY)
    | write(fd, "Hello", 5)
    v
VFS -> file_operations -> vkbd_write()
    |
    | copy_from_user(kernel_buf, user_buf, len)
    | printk("[vkbd] Received %d bytes\n", len)
    v
Kernel Buffer (stores keystroke data)
    |
    | (User reads back via separate read operation)
    | read(fd, buf, len)
    v
VFS -> file_operations -> vkbd_read()
    |
    | copy_to_user(user_buf, kernel_buf, len)
    | printk("[vkbd] Sent %d bytes to user\n", len)
    v
User-space app displays the data
```

---

## 3. Design Decisions

### Communication Method: Character Device (`/dev/vkbd`)

**Justification:**
- knowledge.txt explicitly covers character device drivers as the primary mechanism for byte-oriented data transfer
- Keystroke data is inherently byte-oriented (character by character), making a character device the natural fit
- The `file_operations` framework provides a clean, well-understood interface (open/read/write/release)
- Direct mapping to standard POSIX syscalls means the user-space app uses standard C I/O

### Alternatives Considered

| Method | Why Not Chosen |
|--------|---------------|
| **Netlink sockets** | Overkill for simple keystroke relay; not covered in knowledge.txt |
| **procfs / sysfs** | Intended for status/config, not bidirectional data streams |
| **ioctl** | Appropriate for control commands, not bulk data transfer |
| **Shared memory (mmap)** | Adds complexity with synchronization; unnecessary for this scale |

### Device Number Allocation

- Using `alloc_chrdev_region()` for dynamic major number allocation (avoids conflicts)
- Single minor number (0) since we only need one device instance

### Buffer Design

- Fixed-size kernel buffer (1024 bytes)
- Simple write-pointer tracking (not circular for simplicity)
- Reset on read (read returns all buffered data and resets)

---

## 4. Implementation Plan

### Phase 1 — Environment Setup

**Build tools required (inside Linux VM):**
```bash
sudo apt update
sudo apt install build-essential linux-headers-$(uname -r) gcc make
```

**Kernel headers** are needed for module compilation — `linux-headers-$(uname -r)` provides them.

**VMware workflow:**
1. Create/use a Linux VM (Ubuntu 22.04 LTS recommended)
2. Install build tools inside the VM
3. Transfer project files to the VM (shared folders, scp, or git)
4. Build and test entirely within the VM

### Phase 2 — Kernel Driver

**Module lifecycle:**
- `module_init(vkbd_init)` — called on `insmod`, registers the device
- `module_exit(vkbd_exit)` — called on `rmmod`, unregisters and cleans up

**Device registration (following knowledge.txt 2-step process):**
1. `alloc_chrdev_region()` — obtain dynamic major/minor numbers
2. `cdev_init()` — initialize `struct cdev` with our `file_operations`
3. `cdev_add()` — register the cdev with the kernel
4. `class_create()` + `device_create()` — auto-create `/dev/vkbd`

**file_operations to implement:**
- `.open` — log device open, return 0
- `.read` — `copy_to_user()` buffer contents to user space
- `.write` — `copy_from_user()` user data into kernel buffer
- `.release` — log device close, return 0

### Phase 3 — User-Space App

**Input simulation:**
- CLI program accepts keystrokes as command-line argument or interactive input
- Opens `/dev/vkbd` for writing
- Writes keystroke string to the device
- Optionally reads back from the device to verify

### Phase 4 — Communication Layer

**Data format:**
- Raw bytes (ASCII characters) — no encoding overhead
- Null-terminated strings for convenience

**Buffer handling:**
- Kernel side: fixed 1024-byte buffer, tracks current length
- `write()`: appends to buffer (up to capacity), returns bytes written
- `read()`: copies buffer to user space, resets buffer, returns bytes read

---

## 5. Testing & Verification (CRITICAL)

### Step-by-step Testing Procedure

#### 1. Build the module
```bash
cd kernel_driver/
make
# Expected: vkbd.ko file is created
```

#### 2. Load the module
```bash
sudo insmod vkbd.ko
```

#### 3. Check dmesg logs
```bash
dmesg | tail -5
# Expected output:
# [xxxx.xxx] [vkbd] Initializing virtual keyboard driver
# [xxxx.xxx] [vkbd] Registered with major number XXX
# [xxxx.xxx] [vkbd] Device class created
# [xxxx.xxx] [vkbd] Device node created at /dev/vkbd
```

#### 4. Verify module is loaded
```bash
lsmod | grep vkbd
# Expected: vkbd  16384  0

cat /proc/devices | grep vkbd
# Expected: XXX vkbd
```

#### 5. Verify device node exists
```bash
ls -l /dev/vkbd
# Expected: crw-------  1 root root  XXX, 0  ...  /dev/vkbd
```

#### 6. Set permissions (for non-root testing)
```bash
sudo chmod 666 /dev/vkbd
```

#### 7. Run user-space app — Send input
```bash
cd user_app/
make
./vkbd_app write "Hello Kernel"
# Expected console output:
# [vkbd_app] Sent 12 bytes to /dev/vkbd
```

#### 8. Verify kernel received data (dmesg)
```bash
dmesg | tail -3
# Expected output:
# [xxxx.xxx] [vkbd] Device opened
# [xxxx.xxx] [vkbd] Received 12 bytes from user: Hello Kernel
# [xxxx.xxx] [vkbd] Device closed
```

#### 9. Read back from device
```bash
./vkbd_app read
# Expected console output:
# [vkbd_app] Read from /dev/vkbd: Hello Kernel
```

#### 10. Verify read in dmesg
```bash
dmesg | tail -3
# Expected output:
# [xxxx.xxx] [vkbd] Device opened
# [xxxx.xxx] [vkbd] Sent 12 bytes to user
# [xxxx.xxx] [vkbd] Device closed
```

#### 11. Unload module
```bash
sudo rmmod vkbd
dmesg | tail -2
# Expected:
# [xxxx.xxx] [vkbd] Device node destroyed
# [xxxx.xxx] [vkbd] Driver unloaded successfully
```

### Concrete Proof of Correct Operation

| Verification Method | What It Proves |
|---------------------|---------------|
| `dmesg` printk logs on write | Kernel driver received user-space data |
| `dmesg` printk logs on read | Kernel driver sent buffered data back |
| User app read output matches write input | End-to-end data integrity |
| `/proc/devices` listing | Driver registered correctly with kernel |
| `/dev/vkbd` existence | Device node created successfully |

---

## 6. Assumptions

- Linux VM is running a kernel version >= 4.x (Ubuntu 20.04+ or equivalent)
- User has root/sudo access inside the VM
- Kernel headers matching the running kernel are installable
- VMware tools or shared folders are available for file transfer
- Single-user access to the device (no concurrency handling needed)
- ASCII input only (no multi-byte/Unicode handling)

---

## 7. Risks

| Risk | Impact | Mitigation |
|------|--------|-----------|
| Kernel version mismatch with headers | Build failure | Ensure `linux-headers-$(uname -r)` matches exactly |
| Buffer overflow if user writes > 1024 bytes | Kernel crash / security issue | Enforce bounds checking in `vkbd_write()` |
| Missing `copy_from_user`/`copy_to_user` | Security vulnerability, potential kernel oops | Strictly use these APIs, never direct pointer dereference |
| Device file permissions | Cannot access from user space | Use `class_create` + `device_create` for auto-creation, set permissions |
| Module taints kernel | Warning messages | Expected for out-of-tree modules, not a real issue |
| Concurrent access to buffer | Race condition / data corruption | Not handled (single-user assumption); could add mutex if needed |

---

## 8. Open Questions

1. Should the buffer be circular (overwrite oldest data) or linear (reject when full)?
   - **Decision**: Linear with rejection — simpler, sufficient for demo purposes
2. Should the device support multiple simultaneous opens?
   - **Decision**: No — single open at a time, return `-EBUSY` on second open
3. Is there a specific key encoding format required (scancodes vs ASCII)?
   - **Decision**: ASCII for simplicity — maps directly to typed characters
4. Should the driver auto-create the `/dev/vkbd` node or require manual `mknod`?
   - **Decision**: Auto-create using `class_create()` + `device_create()` for better UX
