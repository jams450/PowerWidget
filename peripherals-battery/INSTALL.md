# Install and permissions

This guide covers installing the peripheral battery reader and its KDE Plasma 6
panel widget, and states exactly which privileges each step needs.

## Permissions at a glance

| Step | Root required? | Writes to |
|---|---|---|
| Install the udev rule | **Yes** (`sudo`) | `/etc/udev/rules.d/70-peripherals-battery.rules` |
| Reload udev rules | **Yes** (`sudo`) | udev runtime state |
| Install the Plasma widget | No | `~/.local/share/plasma/plasmoids/` |
| Run `batt.py` (or the widget) | No, once the rule is installed | nothing (read-only) |
| Symlink `batt` into `~/.local/bin` (widget default lookup) | No | `~/.local/bin/batt` |
| Remove everything | udev rule needs `sudo`; widget is user-level | |

No system service, no daemon, no setuid binary and no world-readable permission
change is involved. The widget runs as your user and only reads files.

The udev rule uses `TAG+="uaccess"`, so systemd-logind grants access to the
**active local session user only** (an ACL on the device node), and only to the
hidraw node whose USB parents are vendor `3151`, product `4011` and interface
`02` — the ROYUAN receiver configuration interface. Other hidraw nodes of the
same receiver and the VXE mouse dongle are not touched.

The mouse battery needs no extra permission: the kernel `kysona` driver exposes
it under `/sys/class/power_supply/`, which is world-readable.

## Requirements

- Linux with the `kysona` HID driver for the VXE mouse (built into the running
  kernel here, 7.3) and the ROYUAN 2.4G receiver (`3151:4011`).
- Python 3 (standard library only; no packages to install).
- KDE Plasma 6 with `kpackagetool6` for the panel widget (optional).
- `udevadm` (part of systemd) for installing and verifying the rule.

## 1. Install the udev rule (needs root)

Without this rule `/dev/hidraw*` is `crw------- root root`, so the keyboard
query fails with `permission denied reading /dev/hidrawN; install
udev/70-peripherals-battery.rules`. The mouse line already works.

From the repository root:

```bash
cd ~/Proyectos/Power-Linux/peripherals-battery
sudo install -m 644 udev/70-peripherals-battery.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules
sudo udevadm trigger --subsystem-match=hidraw
```

Replugging the keyboard dongle has the same effect as the trigger command.

Keep the rule file numbered below 73: systemd's `73-seat-late.rules` schedules
the `uaccess` builtin for devices tagged `uaccess`, so a higher number (for
example `99-`) would add the tag too late and no ACL would be applied. The rule
also matches through `ENV{ID_VENDOR_ID}`, `ENV{ID_MODEL_ID}` and
`ENV{ID_USB_INTERFACE_NUM}` because a single rule cannot combine `ATTRS`
keys that live on different parent devices (USB device vs USB interface).

Verify:

```bash
udevadm verify udev/70-peripherals-battery.rules   # syntax check
./batt.py                                          # no sudo
```

Expected output with the keyboard awake, for example:

```
Keyboard  74 %  online
Mouse  55 %  3.925 V  Discharging  (Compx VXE NordicMouse 1K Dongle)
```

If you prefer not to install the rule, the CLI still works with `sudo` for the
keyboard line (`sudo ./batt.py`), but the Plasma widget will show the keyboard as
unavailable.

## 2. Install the Plasma widget (no root)

User-level only; nothing is written outside your home directory:

```bash
cd ~/Proyectos/Power-Linux/peripherals-battery
kpackagetool6 --type Plasma/Applet --install plasmoid
```

For a later update of the package use `--upgrade` instead of `--install`.

Then make the reader available to the widget. With no path configured, the
widget runs the `batt` command from `PATH`; either create a user-level symlink:

```bash
mkdir -p ~/.local/bin
ln -sf ~/Proyectos/Power-Linux/peripherals-battery/batt.py ~/.local/bin/batt
```

and make sure `~/.local/bin` is on your `PATH`, or open the widget settings
(right-click the widget → **Configure Peripheral Batteries…**) and set **Reader
script** to the absolute path of `batt.py` (for example
`$HOME/Proyectos/Power-Linux/peripherals-battery/batt.py`).

Then right-click the panel → **Add Widgets** → **Peripheral Batteries**. The
compact entry shows keyboard and mouse percentages; hover for the tooltip and
click for the full readout. It re-reads the devices every 60 seconds.

## 3. Optional checks

```bash
python3 -m unittest discover -s tests -v   # reader unit tests
./batt.py --help                           # CLI options
```

## Uninstall

```bash
# widget (user level)
kpackagetool6 --type Plasma/Applet --remove org.local.peripheralsbattery

# udev rule (needs root)
sudo rm /etc/udev/rules.d/70-peripherals-battery.rules
sudo udevadm control --reload-rules
sudo udevadm trigger --subsystem-match=hidraw
```

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `Keyboard: permission denied reading /dev/hidrawN` | The udev rule is not installed, or the session user has no ACL: run step 1, then `sudo udevadm trigger --subsystem-match=hidraw` or replug the dongle. |
| Keyboard shows `sleeping/off` | The receiver reports the keyboard as RF-silent (asleep or powered off). Press a key to wake it; the percentage may show `—` while asleep. |
| `ROYUAN 2.4G receiver not found` | The dongle is unplugged or the `3151:4011` device is not present (`lsusb`, `ls /sys/class/hidraw/`). |
| Widget shows nothing for the mouse | The kernel did not expose the peripheral battery; check `ls /sys/class/power_supply/` for a `*-battery` node and `dmesg` for the `kysona` driver. |
| Widget shows an old value | It polls every 60 s; wait for the next cycle or reopen the popup. |
| Widget reports `batt` not found / reader error | No reader path is configured and `batt` is not on `PATH`: create the symlink above or set **Reader script** in the widget settings. |
| `permission denied` persists after installing the rule | Check the tag and ACL: `udevadm info -q all -n /dev/hidraw9 \| grep TAGS` must include `uaccess`, and `getfacl /dev/hidraw9` must list your user. If the tag is missing, the rule file name is numbered 73 or higher or udev was not reloaded; if the ACL is missing, rerun `sudo udevadm trigger --subsystem-match=hidraw` or replug the dongle. |
