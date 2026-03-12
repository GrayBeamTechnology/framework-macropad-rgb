#!/usr/bin/env python3
"""Framework 16 RGB Macropad — layer-aware color controller with day/night modes.

Usage:
    macropad_colors.py                  # Set colors based on current numlock + theme state
    macropad_colors.py --watch          # Watch for numlock/theme changes and update continuously
    macropad_colors.py --mode day       # Force day mode
    macropad_colors.py --mode night     # Force night mode
    macropad_colors.py --layer numlock  # Force numlock layer colors
    macropad_colors.py --layer fn       # Force FN layer colors
    macropad_colors.py --off            # Disable remote RGB (return to firmware control)
"""

import argparse
import os
import signal
import sys
import time

from RgbRemote import RgbRemote

# --- Layout position to LED index mapping ---
# Derived from macropad.c g_led_config key matrix + macropad.h LAYOUT macro
# LAYOUT positions (top-left to bottom-right, row by row):
#   Row 0: Esc,  Calc, =,    Bksp
#   Row 1: Num,  /,    *,    -
#   Row 2: 7,    8,    9,    +
#   Row 3: 4,    5,    6,    +
#   Row 4: 1,    2,    3,    Enter
#   Row 5: 0,    0,    .,    Enter
LAYOUT_TO_LED = [
    5,  2, 22, 17,   # Row 0
    4,  0, 20, 18,   # Row 1
    7,  1, 21, 16,   # Row 2
    6,  3, 23, 19,   # Row 3
    9, 11, 15, 13,   # Row 4
    8, 10, 14, 12,   # Row 5
]

# --- Key categories per layer ---

# _NUMLOCK layer (numlock ON)
# Esc=func, Calc=func, ==oper, Bksp=func
# Num=func, /=oper, *=oper, -=oper
# 7=num, 8=num, 9=num, +=oper
# 4=num, 5=num, 6=num, +=oper
# 1=num, 2=num, 3=num, Enter=enter
# 0=num, 0=num, .=oper, Enter=enter
NUMLOCK_TYPES = [
    'func',  'func',  'oper',  'func',
    'func',  'oper',  'oper',  'oper',
    'num',   'num',   'num',   'oper',
    'num',   'num',   'num',   'oper',
    'num',   'num',   'num',   'enter',
    'num',   'num',   'oper',  'enter',
]

# _FN layer (numlock OFF)
# RGB_TOG=rgb, RGB_SPI=rgb, RGB_HUI=rgb, RGB_SAI=rgb
# NumLock=func, RGB_SPD=rgb, RGB_HUD=rgb, RGB_SAD=rgb
# Home=nav, Up=nav, PgUp=nav, RGB_MOD=rgb
# Left=nav, (none)=off, Right=nav, RGB_RMOD=rgb
# End=nav, Down=nav, PgDn=nav, BL_STEP=bl
# Ins=nav, Ins=nav, Del=nav, BL_STEP=bl
FN_TYPES = [
    'rgb',   'rgb',   'rgb',   'rgb',
    'func',  'rgb',   'rgb',   'rgb',
    'nav',   'nav',   'nav',   'rgb',
    'nav',   'cplt',  'nav',   'rgb',
    'nav',   'nav',   'nav',   'bl',
    'nav',   'nav',   'nav',   'bl',
]

# --- Color palettes ---

DAY_COLORS = {
    # Numlock layer
    'num':   (0, 180, 255),     # cyan — number keys
    'oper':  (255, 120, 0),     # orange — operators
    'func':  (200, 0, 255),     # magenta — function keys
    'enter': (0, 255, 60),      # green — enter
    # FN layer
    'nav':   (0, 140, 255),     # blue — navigation
    'rgb':   (255, 60, 180),    # pink — RGB controls
    'bl':    (255, 200, 0),     # yellow — backlight
    'cplt':  (0, 255, 180),     # teal — copilot key
}

NIGHT_COLORS = {
    # Deep reds, brighter
    'num':   (150, 20, 0),      # deep red-orange
    'oper':  (100, 12, 0),      # ember
    'func':  (180, 0, 0),       # deep red
    'enter': (130, 30, 0),      # dark amber
    'nav':   (120, 15, 0),      # deep burnt red
    'rgb':   (150, 8, 0),       # blood red
    'bl':    (130, 25, 0),      # dark amber
    'cplt':  (80, 0, 60),       # deep plum — copilot key
}


def get_numlock_state():
    """Read numlock state from the macropad's sysfs LED."""
    paths = [
        '/sys/class/leds/input63::numlock/brightness',
        '/sys/class/leds/input67::numlock/brightness',
    ]
    for path in paths:
        try:
            with open(path) as f:
                return int(f.read().strip()) == 1
        except (FileNotFoundError, ValueError):
            continue
    # Fallback: try any numlock LED
    import glob
    for path in sorted(glob.glob('/sys/class/leds/input*::numlock/brightness')):
        try:
            with open(path) as f:
                return int(f.read().strip()) == 1
        except (FileNotFoundError, ValueError):
            continue
    return True  # default to numlock on


def get_cosmic_dark_mode():
    """Check if COSMIC desktop is in dark mode."""
    path = os.path.expanduser('~/.config/cosmic/com.system76.CosmicTheme.Mode/v1/is_dark')
    try:
        with open(path) as f:
            return f.read().strip().lower() == 'true'
    except FileNotFoundError:
        return False


def is_night_mode():
    """Determine night mode from COSMIC dark theme or time of day."""
    if get_cosmic_dark_mode():
        return True
    hour = time.localtime().tm_hour
    return hour >= 21 or hour < 6


def apply_colors(led, layer, night):
    """Set all 24 LEDs based on layer and day/night mode."""
    palette = NIGHT_COLORS if night else DAY_COLORS
    types = NUMLOCK_TYPES if layer == 'numlock' else FN_TYPES

    for pos, key_type in enumerate(types):
        led_idx = LAYOUT_TO_LED[pos]
        r, g, b = palette[key_type]
        led.set_led(led_idx, r, g, b)


def apply_current_state(led):
    """Detect current state and apply colors."""
    numlock_on = get_numlock_state()
    night = is_night_mode()
    layer = 'numlock' if numlock_on else 'fn'
    apply_colors(led, layer, night)
    return layer, night


def watch(led):
    """Watch for state changes and update LEDs."""
    prev_layer = None
    prev_night = None

    def handle_signal(sig, frame):
        print("\nDisabling remote RGB...")
        try:
            led.disable()
        except Exception:
            pass
        sys.exit(0)

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    print("Watching for numlock/theme changes... (Ctrl+C to stop)")
    led.enable()

    while True:
        numlock_on = get_numlock_state()
        night = is_night_mode()
        layer = 'numlock' if numlock_on else 'fn'

        if layer != prev_layer or night != prev_night:
            mode_str = "night" if night else "day"
            print(f"  -> {layer} / {mode_str}")
            apply_colors(led, layer, night)
            prev_layer = layer
            prev_night = night

        time.sleep(0.3)


def main():
    parser = argparse.ArgumentParser(description='Framework 16 macropad LED color controller')
    parser.add_argument('--watch', action='store_true', help='Watch for state changes')
    parser.add_argument('--mode', choices=['day', 'night'], help='Force day or night mode')
    parser.add_argument('--layer', choices=['numlock', 'fn'], help='Force layer')
    parser.add_argument('--off', action='store_true', help='Disable remote RGB')
    args = parser.parse_args()

    led = RgbRemote(0x32ac, 0x0013)

    if args.off:
        led.disable()
        print("Remote RGB disabled")
        return

    led.enable()

    if args.watch:
        watch(led)
        return

    # One-shot: apply colors based on args or auto-detect
    layer = args.layer or ('numlock' if get_numlock_state() else 'fn')
    night = {'day': False, 'night': True}.get(args.mode, is_night_mode())

    mode_str = "night" if night else "day"
    print(f"Setting: {layer} / {mode_str}")
    apply_colors(led, layer, night)


if __name__ == '__main__':
    main()
