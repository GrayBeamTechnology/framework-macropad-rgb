# Framework 16 Macropad RGB Controller

Per-key RGB color control for the Framework Laptop 16 macropad module, with layer-aware color coding and automatic day/night mode switching.

![Framework Macropad RGB](https://graybeam.tech/images/blog-framework-macropad-rgb.png)

## What this does

- **Color-coded keys by function** — numbers, operators, function keys, and enter each get a distinct color so you can see what layer you're on at a glance
- **Automatic layer switching** — monitors numlock state and updates colors when you switch between numpad and navigation layers
- **Day/night mode** — vibrant colors during the day, deep reds at night (triggered by COSMIC dark mode or time of day)
- **Kitty protocol fix** — replaces numpad keycodes with regular equivalents so keys work in modern terminals (Ghostty, Kitty, WezTerm)

## Color scheme

### Numlock ON (numpad)

| Key type | Day | Night |
|----------|-----|-------|
| Numbers (0-9) | Cyan | Deep red-orange |
| Operators (+, -, *, /, =, .) | Orange | Ember |
| Function (Esc, Calc, Bksp, Num) | Magenta | Deep red |
| Enter | Green | Dark amber |

### Numlock OFF (navigation)

| Key type | Day | Night |
|----------|-----|-------|
| Navigation (arrows, Home/End, PgUp/PgDn) | Blue | Burnt red |
| Copilot (center of arrow cluster) | Teal | Deep plum |
| RGB controls | Pink | Blood red |
| Backlight stepping | Yellow | Amber |

## Prerequisites

- Framework Laptop 16 with the RGB Macropad module
- QMK firmware with `rgb_remote` support (included in this repo)
- Python 3 with the `hid` package
- Linux (tested on Fedora 43 with COSMIC desktop)

## Setup

### 1. Install Python HID library

```bash
pip install hid
```

### 2. Flash the modified QMK firmware

The modified keymap uses regular keycodes instead of numpad-specific ones, fixing compatibility with terminals that use the Kitty keyboard protocol.

```bash
# Clone the Framework QMK fork
git clone https://github.com/FrameworkComputer/qmk_firmware.git
cd qmk_firmware
git submodule update --init --recursive

# Copy the modified keymap
cp -r /path/to/this/repo/qmk/keymap/* keyboards/framework/macropad/keymaps/default/

# Build
qmk compile -kb framework/macropad -km default

# Flash (put macropad in bootloader mode first)
# Option 1: Copy UF2 file to the RPI-RP2 drive
cp framework_macropad_default.uf2 /run/media/$USER/RPI-RP2/

# Option 2: Use qmk flash (waits for bootloader)
qmk flash -kb framework/macropad -km default
```

**Entering bootloader mode:** You can trigger bootloader mode from software using `fwupdtool` (no physical button needed):

```bash
# Find the macropad's device GUID
fwupdmgr get-devices | grep -A 5 'Macropad'

# Trigger bootloader — macropad reboots and mounts as RPI-RP2
sudo fwupdtool detach <device-id-or-guid>

# Mount and flash
sudo mount /dev/sdX1 /mnt
sudo cp framework_macropad_default.uf2 /mnt/
sync
sudo umount /mnt
```

Alternatively, use Via ([usevia.app](https://usevia.app)) to remap a key to `QK_BOOT`, or press the physical BOOTSEL button on the RP2040 while plugging in.

### 3. Set up the color controller

```bash
# Clone this repo
git clone https://github.com/GrayBeamTechnology/framework-macropad-rgb.git
cd framework-macropad-rgb

# Test it
python3 macropad_colors.py --layer numlock --mode day
python3 macropad_colors.py --layer fn --mode night

# Auto-detect current state
python3 macropad_colors.py

# Watch for changes (runs continuously)
python3 macropad_colors.py --watch
```

### 4. Install the systemd service

```bash
cp macropad-colors.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now macropad-colors.service
```

The service watches for numlock toggles and dark mode changes, updating LED colors automatically.

## Day/Night mode detection

The controller checks two sources:

1. **COSMIC desktop dark mode** — reads `~/.config/cosmic/com.system76.CosmicTheme.Mode/v1/is_dark`
2. **Time of day fallback** — if COSMIC config isn't found, night mode activates between 9pm and 6am

To integrate with other desktop environments, modify the `is_night_mode()` function in `macropad_colors.py`.

## LED index mapping

The Framework macropad has 24 per-key RGB LEDs driven by an IS31FL3743A controller. The mapping from physical layout position to LED index is non-obvious due to the matrix wiring:

```
Layout position -> LED index:
Row 0 (Esc, Calc, =, Bksp):     5,  2, 22, 17
Row 1 (Num, /, *, -):            4,  0, 20, 18
Row 2 (7, 8, 9, +):              7,  1, 21, 16
Row 3 (4, 5, 6, +):              6,  3, 23, 19
Row 4 (1, 2, 3, Enter):          9, 11, 15, 13
Row 5 (0, 0, ., Enter):          8, 10, 14, 12
```

This mapping is derived from the `g_led_config` matrix in `macropad.c`.

## Usage

```
macropad_colors.py                  # Auto-detect state and set colors
macropad_colors.py --watch          # Watch for changes continuously
macropad_colors.py --mode day       # Force day palette
macropad_colors.py --mode night     # Force night palette
macropad_colors.py --layer numlock  # Force numlock layer colors
macropad_colors.py --layer fn       # Force FN layer colors
macropad_colors.py --off            # Disable remote RGB (return to firmware animations)
```

## Surviving firmware updates

If you accept a Framework firmware update through fwupd/GNOME Software, it will overwrite your custom QMK build with stock firmware (which lacks `rgb_remote`). Your colors will stop working.

**To recover:** Flash the custom UF2 again using the bootloader instructions above, then run `python3 macropad_colors.py` to reapply colors.

**To prevent future nags:** Make sure your custom firmware is built on top of the latest Framework release (currently v0.3.1). When `device_version` in `info.json` matches what fwupd expects, it won't offer an update. See the [blog post](https://graybeam.tech/framework-macropad-rgb/) for detailed rebase instructions.

## Credits

- **[Adam Pippin](https://gitlab.com/nucleardog)** — created the `rgb_remote` USB protocol for controlling Framework macropad LEDs from the host. The `RgbRemote.py` HID interface and QMK firmware modifications (`rgb_remote.c/h`) are his work, released under CC0. His [QMK fork](https://gitlab.com/nucleardog/qmk_firmware_fw16) made this entire project possible.
- **[Framework Computer](https://frame.work)** — for building an open, modular laptop with QMK firmware support and a raw HID interface for LED control. This project exists because Framework chose openness over lock-in.
- **[QMK Firmware](https://qmk.fm)** — the open-source keyboard firmware that makes custom keymaps and RGB control possible.
- Built with [Claude Code](https://claude.ai/code) by [Gray Beam Technology](https://graybeam.tech).

## Blog post

Read the full write-up: [Making the Framework 16 Macropad Actually Useful with Per-Key RGB and OS Integration](https://graybeam.tech/framework-macropad-rgb/)

## License

MIT
