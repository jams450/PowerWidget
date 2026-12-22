# Peripheral Batteries

Battery readout for wireless peripherals attached through 2.4 GHz dongles on this
machine, plus a KDE Plasma 6 panel widget that shows it.

## What it reads

| Device | How |
|---|---|
| ROYUAN 2.4G Wireless Keyboard (`3151:4011` dongle) | Vendor HID feature report opcode `0xF7` on the receiver configuration interface (`usage page 0xFFFF`, 64-byte feature report, report ID 0) |
| VXE NordicMouse (`3554:f58a` dongle) | Kernel `kysona` driver → `/sys/class/power_supply/*-battery` (`POWER_SUPPLY_SCOPE=Device`) |

Any other kernel-exposed peripheral battery (`POWER_SUPPLY_TYPE=Battery` and
`POWER_SUPPLY_SCOPE=Device`) is listed automatically.

Stock Plasma battery widgets only read UPower, and UPower does not enumerate the
`kysona` peripheral supply on this machine, so they show nothing.

## Files

```
batt.py                            reader (stdlib only, no root once the udev rule is in place)
tests/test_batt.py                 unit tests for request framing, reply parsing, sysfs scan
plasmoid/                          KDE Plasma 6 applet (QML)
udev/99-peripherals-battery.rules  grants user access to the keyboard's hidraw node
```

## Command line

```bash
./batt.py          # human readable
./batt.py --json   # machine readable, used by the widget
./batt.py --help
```

Before the udev rule is installed, the keyboard line reports
`permission denied reading /dev/hidraw9; install udev/99-peripherals-battery.rules`
because `/dev/hidraw*` is root-only.

## Install

1. udev rule (one time, needs root):

   ```bash
   sudo install -m 644 udev/99-peripherals-battery.rules /etc/udev/rules.d/
   sudo udevadm control --reload-rules
   sudo udevadm trigger --subsystem-match=hidraw
   ```

   Replugging the keyboard dongle has the same effect. Afterwards `./batt.py` must
   show the keyboard percentage without `sudo`.

2. Plasma widget (user level):

   ```bash
   kpackagetool6 --type Plasma/Applet --install plasmoid
   ```

   On a later update, add `--upgrade`. Then right-click the panel → Add Widgets →
   "Peripheral Batteries". The compact form shows keyboard and mouse percentages
   and re-reads the devices every 60 s; hover for the tooltip, click for the full
   readout.

If the project directory moves, update `scriptPath` at the top of
`plasmoid/contents/ui/main.qml`.

## Tests

```bash
python3 -m unittest discover -s tests -v
```
