#!/usr/bin/env python3
"""
Switch2 Bridge - macOS Menubar App
==================================

A clean menubar app to connect your Switch 2 Pro Controller
and use it with Ryujinx.

Author: Aurélien Desert
Date: January 2026
License: MIT
"""

import asyncio
import json
import os
import threading
import sys
import ast

# ============================================================
# DEPENDENCY CHECK
# ============================================================

try:
    import rumps
except ImportError:
    print("❌ rumps not installed")
    print("   Run: pip install rumps")
    sys.exit(1)

try:
    from bleak import BleakClient, BleakScanner
except ImportError:
    print("❌ bleak not installed")
    print("   Run: pip install bleak")
    sys.exit(1)

try:
    from pynput.keyboard import Controller, Key
    from pynput.mouse import Controller as MouseController, Button
    keyboard = Controller()
    mouse = MouseController()
except ImportError:
    print("❌ pynput not installed")
    print("   Run: pip install pynput")
    print("\n   ⚠️  Grant Accessibility access in:")
    print("   System Settings → Privacy & Security → Accessibility")
    sys.exit(1)


# ============================================================
# CONSTANTS
# ============================================================

APP_NAME = "Switch2 Bridge"
INPUT_CHAR_UUID = "7492866c-ec3e-4619-8258-32755ffcc0f9"
CONFIG_DIR = os.path.join(os.path.expanduser("~"), "Library", "Application Support", APP_NAME)
CONFIGURATION_DIR = os.path.join(CONFIG_DIR, "configuration")
MAPPING_FILE = os.path.join(CONFIG_DIR, "button_mapping.json")
SETTINGS_FILE = os.path.join(CONFIG_DIR, "settings.json")
ACTIVE_CONFIG_FILE = "Default.json"


def open_accessibility_settings():
    if sys.platform != "darwin":
        return
    os.system("open 'x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility'")


def ensure_accessibility():
    if sys.platform != "darwin":
        return
    try:
        from Quartz import AXIsProcessTrustedWithOptions
        AXIsProcessTrustedWithOptions({"AXTrustedCheckOptionPrompt": True})
    except Exception:
        rumps.alert(
            title="Accessibility Permission Required",
            message=(
                "Switch2 Bridge needs Accessibility permission to send keyboard/mouse input.\n\n"
                "Open System Settings → Privacy & Security → Accessibility, then add/enable Switch2 Bridge."
            ),
            ok="Open Settings"
        )
        open_accessibility_settings()


def load_settings():
    global MOUSE_SENSITIVITY, MOUSE_INVERT_Y, RIGHT_STICK_DEADZONE, RIGHT_STICK_EXPONENT, RIGHT_STICK_SMOOTHING
    global ACTIVE_CONFIG_FILE
    if not os.path.exists(SETTINGS_FILE):
        return
    try:
        with open(SETTINGS_FILE, 'r', encoding='utf-8') as file_handle:
            data = json.load(file_handle)
    except Exception:
        return

    if not isinstance(data, dict):
        return

    if 'mouse_sensitivity' in data:
        try:
            MOUSE_SENSITIVITY = float(data['mouse_sensitivity'])
            if MOUSE_SENSITIVITY < 1.0:
                MOUSE_SENSITIVITY = 14.0
        except Exception:
            pass
    if 'mouse_invert_y' in data:
        MOUSE_INVERT_Y = bool(data['mouse_invert_y'])
    if 'right_stick_deadzone' in data:
        try:
            RIGHT_STICK_DEADZONE = float(data['right_stick_deadzone'])
        except Exception:
            pass
    if 'right_stick_exponent' in data:
        try:
            RIGHT_STICK_EXPONENT = float(data['right_stick_exponent'])
        except Exception:
            pass
    if 'right_stick_smoothing' in data:
        try:
            RIGHT_STICK_SMOOTHING = float(data['right_stick_smoothing'])
        except Exception:
            pass
    if 'active_config' in data:
        value = str(data['active_config']).strip()
        if value:
            ACTIVE_CONFIG_FILE = value


def save_settings():
    os.makedirs(CONFIG_DIR, exist_ok=True)
    data = {
        'mouse_sensitivity': MOUSE_SENSITIVITY,
        'mouse_invert_y': MOUSE_INVERT_Y,
        'right_stick_deadzone': RIGHT_STICK_DEADZONE,
        'right_stick_exponent': RIGHT_STICK_EXPONENT,
        'right_stick_smoothing': RIGHT_STICK_SMOOTHING,
        'active_config': ACTIVE_CONFIG_FILE,
    }
    try:
        with open(SETTINGS_FILE, 'w', encoding='utf-8') as file_handle:
            json.dump(data, file_handle, ensure_ascii=False, indent=2)
    except Exception:
        try:
            error_path = os.path.join(CONFIG_DIR, "settings_error.log")
            import traceback
            with open(error_path, "w", encoding="utf-8") as log_file:
                log_file.write(traceback.format_exc())
        except Exception:
            pass

# Default button to keyboard mapping (known working mapping)
BUTTON_KEYS = {
    'A': 'z', 'B': 'x', 'X': 'c', 'Y': 'v',
    'L': 'q', 'R': 'e', 'ZL': '1', 'ZR': '3',
    '+': 'p', '-': 'm', 'HOME': 'h', 'CAPT': 'o',
    'LS': 'f', 'RS': 'g', 'GL': '9', 'GR': '0',
    'DUP': Key.up, 'DDOWN': Key.down,
    'DLEFT': Key.left, 'DRIGHT': Key.right,
}

DEFAULT_BUTTON_KEYS = dict(BUTTON_KEYS)

SPLIT_FICTION_KEYS = {
    'A': 'space', 
    'B': 'q', 
    'X': 'lshift',
    'Y': 'e',
    'L': 'v', 
    'R': 'f', 
    'ZL': 'MOUSE_LEFT', 
    'ZR': 'MOUSE_RIGHT',
    '+': 'esc', 
    '-': 'tab',
    'HOME': 'm', 
    'CAPT': 'f1',
    'LS': 'v', 
    'RS': 'g', 
    'GL': 'lshift', 
    'GR': 'ctrl',
    'DUP': Key.up, 
    'DDOWN': Key.down,
    'DLEFT': Key.left, 
    'DRIGHT': Key.right,
}

MOUSE_BUTTONS = {
    'MOUSE_LEFT': Button.left,
    'MOUSE_RIGHT': Button.right,
    'MOUSE_MIDDLE': Button.middle,
}

PRESET_MAPPINGS = {
    'Default': DEFAULT_BUTTON_KEYS,
    'Split Fiction': SPLIT_FICTION_KEYS,
}

KEY_TO_NAME = {
    Key.space: 'SPACE',
    Key.shift: 'SHIFT',
    Key.shift_l: 'LSHIFT',
    Key.shift_r: 'RSHIFT',
    Key.ctrl: 'CTRL',
    Key.alt: 'ALT',
    Key.cmd: 'CMD',
    Key.up: 'UP',
    Key.down: 'DOWN',
    Key.left: 'LEFT',
    Key.right: 'RIGHT',
    Key.esc: 'ESC',
    Key.tab: 'TAB',
    Key.enter: 'ENTER',
    Key.f1: 'F1',
    Key.f2: 'F2',
    Key.f3: 'F3',
    Key.f4: 'F4',
    Key.f5: 'F5',
    Key.f6: 'F6',
    Key.f7: 'F7',
    Key.f8: 'F8',
    Key.f9: 'F9',
    Key.f10: 'F10',
    Key.f11: 'F11',
    Key.f12: 'F12',
}

NAME_TO_KEY = {v: k for k, v in KEY_TO_NAME.items()}


def key_to_string(key_value):
    if key_value == ' ':
        return 'SPACE'
    if key_value in MOUSE_BUTTONS.values():
        for name, button in MOUSE_BUTTONS.items():
            if key_value == button:
                return name
    if key_value in KEY_TO_NAME:
        return KEY_TO_NAME[key_value]
    if isinstance(key_value, str):
        return key_value
    return str(key_value)


def parse_key_input(text):
    if not text:
        return text

    t = text.strip()
    t_upper = t.upper()

    if t_upper.startswith('KEY.'):
        t_upper = t_upper[4:]

    if t_upper == 'SPACE':
        return ' '
    if t_upper in MOUSE_BUTTONS:
        return MOUSE_BUTTONS[t_upper]
    if t_upper == 'ESC':
        return Key.esc
    if t_upper == 'TAB':
        return Key.tab
    if t_upper in NAME_TO_KEY:
        return NAME_TO_KEY[t_upper]
    if t_upper in ('SHIFT', 'LSHIFT'):
        return Key.shift_l
    if t_upper == 'RSHIFT':
        return Key.shift_r
    if t_upper == 'CTRL':
        return Key.ctrl
    if t_upper == 'ALT':
        return Key.alt
    if t_upper in ('CMD', 'META', 'WIN'):
        return Key.cmd
    if t_upper in ('ENTER', 'RETURN'):
        return Key.enter

    if t_upper.startswith('F') and len(t_upper) in (2, 3):
        try:
            num = int(t_upper[1:])
            if 1 <= num <= 12:
                return getattr(Key, f'f{num}')
        except Exception:
            pass

    if len(t) == 1:
        return t.lower()

    return t[0].lower()


def _parse_conf_mapping(conf_text):
    if not conf_text:
        return None
    start = conf_text.find('{')
    end = conf_text.rfind('}')
    if start == -1 or end == -1 or end <= start:
        return None
    mapping_text = conf_text[start:end + 1]

    replacements = {
        'Key.up': "'UP'",
        'Key.down': "'DOWN'",
        'Key.left': "'LEFT'",
        'Key.right': "'RIGHT'",
        'Key.esc': "'ESC'",
        'Key.tab': "'TAB'",
        'Key.enter': "'ENTER'",
    }
    for original, replacement in replacements.items():
        mapping_text = mapping_text.replace(original, replacement)

    try:
        parsed = ast.literal_eval(mapping_text)
    except Exception:
        return None
    if not isinstance(parsed, dict):
        return None
    return {str(k): str(v) for k, v in parsed.items()}


def ensure_configuration_files():
    os.makedirs(CONFIGURATION_DIR, exist_ok=True)

    default_path = os.path.join(CONFIGURATION_DIR, "Default.json")
    split_path = os.path.join(CONFIGURATION_DIR, "Split Fiction.json")

    bundled_dir = os.path.join(os.path.dirname(__file__), "configuration")
    bundled_default = os.path.join(bundled_dir, "default.conf")
    bundled_split = os.path.join(bundled_dir, "SplitFiction.conf")

    bundled_default_data = None
    bundled_split_data = None
    try:
        if os.path.exists(bundled_default):
            with open(bundled_default, 'r', encoding='utf-8') as file_handle:
                bundled_default_data = _parse_conf_mapping(file_handle.read())
    except Exception:
        bundled_default_data = None

    try:
        if os.path.exists(bundled_split):
            with open(bundled_split, 'r', encoding='utf-8') as file_handle:
                bundled_split_data = _parse_conf_mapping(file_handle.read())
    except Exception:
        bundled_split_data = None

    if not os.path.exists(default_path):
        if bundled_default_data:
            data = bundled_default_data
        else:
            data = {button: key_to_string(value) for button, value in DEFAULT_BUTTON_KEYS.items()}
        try:
            with open(default_path, 'w', encoding='utf-8') as file_handle:
                json.dump(data, file_handle, ensure_ascii=False, indent=2)
        except Exception:
            pass

    if not os.path.exists(split_path):
        if bundled_split_data:
            data = bundled_split_data
        else:
            data = {button: key_to_string(value) for button, value in SPLIT_FICTION_KEYS.items()}
        try:
            with open(split_path, 'w', encoding='utf-8') as file_handle:
                json.dump(data, file_handle, ensure_ascii=False, indent=2)
        except Exception:
            pass


def list_configuration_files():
    if not os.path.exists(CONFIGURATION_DIR):
        return []
    try:
        entries = [f for f in os.listdir(CONFIGURATION_DIR) if f.lower().endswith('.json')]
        return sorted(entries, key=lambda x: x.lower())
    except Exception:
        return []


def get_active_config_path():
    return os.path.join(CONFIGURATION_DIR, ACTIVE_CONFIG_FILE)


def set_active_config(filename):
    global ACTIVE_CONFIG_FILE
    ACTIVE_CONFIG_FILE = filename
    save_settings()


def load_mapping():
    ensure_configuration_files()
    config_path = get_active_config_path()
    if not os.path.exists(config_path):
        files = list_configuration_files()
        if files:
            set_active_config(files[0])
            config_path = get_active_config_path()
        else:
            return
    try:
        with open(config_path, 'r', encoding='utf-8') as file_handle:
            data = json.load(file_handle)
    except Exception:
        return

    if not isinstance(data, dict):
        return

    for button, key_text in data.items():
        if button in BUTTON_KEYS:
            BUTTON_KEYS[button] = parse_key_input(str(key_text))


def save_mapping():
    os.makedirs(CONFIGURATION_DIR, exist_ok=True)
    data = {button: key_to_string(value) for button, value in BUTTON_KEYS.items()}
    with open(get_active_config_path(), 'w', encoding='utf-8') as file_handle:
        json.dump(data, file_handle, ensure_ascii=False, indent=2)

STICK_DEADZONE = 0.12
RIGHT_STICK_DEADZONE = 0.12
STICK_THRESHOLD = 0.25
MOUSE_SENSITIVITY = 18.0
MOUSE_INVERT_Y = False
RIGHT_STICK_EXPONENT = 1.7
RIGHT_STICK_SMOOTHING = 0.4
LAST_RIGHT_STICK = {'rx': 0.0, 'ry': 0.0}
LAST_RIGHT_STICK_PROCESSED = {'rx': 0.0, 'ry': 0.0}
LAST_RIGHT_STICK_FILTERED = {'rx': 0.0, 'ry': 0.0}
LAST_MOUSE_DELTA = {'dx': 0, 'dy': 0}
MOUSE_RESIDUAL = {'x': 0.0, 'y': 0.0}

load_settings()
ensure_configuration_files()
load_mapping()


SENSITIVITY_PRESETS = [5, 8, 10, 12, 15, 18, 20, 25, 30, 40, 50, 60]


def move_mouse_delta(delta_x, delta_y):
    if delta_x == 0 and delta_y == 0:
        return
    if sys.platform == "darwin":
        try:
            from Quartz import (
                CGEventCreate,
                CGEventGetLocation,
                CGEventCreateMouseEvent,
                CGEventSetIntegerValueField,
                CGEventPost,
                CGWarpMouseCursorPosition,
                kCGEventMouseMoved,
                kCGMouseEventDeltaX,
                kCGMouseEventDeltaY,
                kCGHIDEventTap,
                kCGSessionEventTap,
            )
            current = CGEventCreate(None)
            location = CGEventGetLocation(current)
            event = CGEventCreateMouseEvent(None, kCGEventMouseMoved, location, 0)
            CGEventSetIntegerValueField(event, kCGMouseEventDeltaX, int(delta_x))
            CGEventSetIntegerValueField(event, kCGMouseEventDeltaY, int(delta_y))
            CGEventPost(kCGHIDEventTap, event)
            CGEventPost(kCGSessionEventTap, event)
            # Fallback: warp cursor when delta events are ignored
            new_x = location.x + float(delta_x)
            new_y = location.y + float(delta_y)
            CGWarpMouseCursorPosition((new_x, new_y))
            return
        except Exception:
            pass

    try:
        mouse.move(int(delta_x), int(delta_y))
    except Exception:
        pass


def apply_response_curve(value, exponent):
    if value == 0.0:
        return 0.0
    sign = 1.0 if value > 0 else -1.0
    return sign * (abs(value) ** exponent)


# ============================================================
# CONTROLLER BRIDGE (from working ryujinx_bridge.py)
# ============================================================

class ControllerBridge:
    """Handles BLE connection and keyboard input simulation."""

    def __init__(self):
        self.is_connected = False
        self.is_searching = False
        self.controller_name = None
        self.packet_count = 0
        self.pressed_keys = set()
        self._client = None
        self._stop_event = threading.Event()
    
    def update_button_mapping(self, button, key):
        """Update the keyboard mapping for a specific button.
        
        Args:
            button: Button name (e.g., 'A', 'B', 'X', 'Y', 'L', 'R', etc.)
            key: Keyboard key to map to (e.g., 'z', 'x', or Key.up for special keys)
        """
        if button in BUTTON_KEYS:
            BUTTON_KEYS[button] = key
            save_mapping()
            print(f"✓ Mapped button '{button}' to key '{key}'")
        else:
            print(f"✗ Button '{button}' not found. Available buttons: {list(BUTTON_KEYS.keys())}")

    def _set_key(self, key, active):
        """Set key state (from working code)."""
        if key is None:
            return
        if isinstance(key, str) and len(key) > 1:
            key = parse_key_input(key)
        if key in MOUSE_BUTTONS.values():
            if active:
                if key not in self.pressed_keys:
                    self.pressed_keys.add(key)
                    try:
                        mouse.press(key)
                    except Exception:
                        self.pressed_keys.discard(key)
            else:
                if key in self.pressed_keys:
                    self.pressed_keys.discard(key)
                    try:
                        mouse.release(key)
                    except Exception:
                        pass
            return
        if active:
            if key not in self.pressed_keys:
                self.pressed_keys.add(key)
                try:
                    keyboard.press(key)
                except Exception:
                    self.pressed_keys.discard(key)
        else:
            if key in self.pressed_keys:
                self.pressed_keys.discard(key)
                try:
                    keyboard.release(key)
                except Exception:
                    pass

    def _on_data(self, sender, data: bytes):
        """Parse controller data - EXACT COPY from working ryujinx_bridge.py"""
        if len(data) < 11:
            return

        self.packet_count += 1

        # Button bytes
        b2, b3, b4 = data[2], data[3], data[4]

        # === FACE BUTTONS (byte 2) ===
        self._set_key(BUTTON_KEYS['B'], b2 & 0x01)
        self._set_key(BUTTON_KEYS['A'], b2 & 0x02)
        self._set_key(BUTTON_KEYS['Y'], b2 & 0x04)
        self._set_key(BUTTON_KEYS['X'], b2 & 0x08)
        self._set_key(BUTTON_KEYS['R'], b2 & 0x10)
        self._set_key(BUTTON_KEYS['ZR'], b2 & 0x20)
        self._set_key(BUTTON_KEYS['+'], b2 & 0x40)
        self._set_key(BUTTON_KEYS['RS'], b2 & 0x80)

        # === D-PAD + LEFT TRIGGERS (byte 3) ===
        self._set_key(BUTTON_KEYS['DDOWN'], b3 & 0x01)
        self._set_key(BUTTON_KEYS['DRIGHT'], b3 & 0x02)
        self._set_key(BUTTON_KEYS['DLEFT'], b3 & 0x04)
        self._set_key(BUTTON_KEYS['DUP'], b3 & 0x08)
        self._set_key(BUTTON_KEYS['L'], b3 & 0x10)
        self._set_key(BUTTON_KEYS['ZL'], b3 & 0x20)
        self._set_key(BUTTON_KEYS['-'], b3 & 0x40)
        self._set_key(BUTTON_KEYS['LS'], b3 & 0x80)

        # === SPECIAL BUTTONS (byte 4) ===
        self._set_key(BUTTON_KEYS['HOME'], b4 & 0x01)
        self._set_key(BUTTON_KEYS['GR'], b4 & 0x04)
        self._set_key(BUTTON_KEYS['GL'], b4 & 0x08)
        self._set_key(BUTTON_KEYS['CAPT'], b4 & 0x10)

        # === ANALOG STICKS ===
        lx_raw = data[5] | ((data[6] & 0x0F) << 8)
        ly_raw = ((data[6] & 0xF0) >> 4) | (data[7] << 4)
        rx_raw = data[8] | ((data[9] & 0x0F) << 8)
        ry_raw = ((data[9] & 0xF0) >> 4) | (data[10] << 4)

        lx = (lx_raw - 2048) / 2048.0
        ly = (ly_raw - 2048) / 2048.0
        rx = (rx_raw - 2048) / 2048.0
        ry = (ry_raw - 2048) / 2048.0

        LAST_RIGHT_STICK['rx'] = rx
        LAST_RIGHT_STICK['ry'] = ry

        if abs(lx) < STICK_DEADZONE:
            lx = 0.0
        if abs(ly) < STICK_DEADZONE:
            ly = 0.0
        if abs(rx) < RIGHT_STICK_DEADZONE:
            rx = 0.0
        if abs(ry) < RIGHT_STICK_DEADZONE:
            ry = 0.0

        if rx != 0.0:
            rx = apply_response_curve(rx, RIGHT_STICK_EXPONENT)
        if ry != 0.0:
            ry = apply_response_curve(ry, RIGHT_STICK_EXPONENT)

        if RIGHT_STICK_SMOOTHING > 0.0:
            rx = (RIGHT_STICK_SMOOTHING * rx) + ((1.0 - RIGHT_STICK_SMOOTHING) * LAST_RIGHT_STICK_FILTERED['rx'])
            ry = (RIGHT_STICK_SMOOTHING * ry) + ((1.0 - RIGHT_STICK_SMOOTHING) * LAST_RIGHT_STICK_FILTERED['ry'])
            LAST_RIGHT_STICK_FILTERED['rx'] = rx
            LAST_RIGHT_STICK_FILTERED['ry'] = ry

        LAST_RIGHT_STICK_PROCESSED['rx'] = rx
        LAST_RIGHT_STICK_PROCESSED['ry'] = ry

        # Left stick → WASD
        self._set_key('w', ly > STICK_THRESHOLD)
        self._set_key('s', ly < -STICK_THRESHOLD)
        self._set_key('a', lx < -STICK_THRESHOLD)
        self._set_key('d', lx > STICK_THRESHOLD)

        # Right stick → Mouse movement (camera control)
        if rx != 0.0 or ry != 0.0:
            delta_x = (rx * MOUSE_SENSITIVITY) + MOUSE_RESIDUAL['x']
            delta_y = ((-ry if MOUSE_INVERT_Y else ry) * MOUSE_SENSITIVITY) + MOUSE_RESIDUAL['y']

            move_x = int(delta_x)
            move_y = int(delta_y)

            MOUSE_RESIDUAL['x'] = delta_x - move_x
            MOUSE_RESIDUAL['y'] = delta_y - move_y

            LAST_MOUSE_DELTA['dx'] = move_x
            LAST_MOUSE_DELTA['dy'] = move_y

            if move_x != 0 or move_y != 0:
                move_mouse_delta(move_x, move_y)

    def _release_all_keys(self):
        """Release all pressed keys."""
        for key in list(self.pressed_keys):
            try:
                keyboard.release(key)
            except:
                pass
        self.pressed_keys.clear()

    async def _find_controller(self, timeout=5.0):
        """Scan for Switch 2 Pro Controller."""
        devices = await BleakScanner.discover(timeout=timeout, return_adv=True)

        for address, (device, adv) in devices.items():
            if adv.manufacturer_data:
                for company_id, data in adv.manufacturer_data.items():
                    if b'\x7e\x05' in data or b'\x69\x20' in data:
                        return address, device.name or "Switch 2 Pro Controller"
        return None, None

    async def _connect_async(self):
        """Async connection routine."""
        self.is_searching = True

        # Find controller
        address, name = await self._find_controller()

        if not address:
            self.is_searching = False
            return False

        self.is_searching = False

        # Connect
        try:
            self._client = BleakClient(address, timeout=30.0)
            await self._client.connect()

            if not self._client.is_connected:
                return False

            self.controller_name = name
            self.is_connected = True

            # Start notifications
            await self._client.start_notify(INPUT_CHAR_UUID, self._on_data)

            # Keep alive until stop requested or disconnected
            while not self._stop_event.is_set() and self._client.is_connected:
                await asyncio.sleep(0.1)

            # Cleanup
            if self._client.is_connected:
                await self._client.stop_notify(INPUT_CHAR_UUID)
                await self._client.disconnect()

        except Exception as e:
            print(f"Connection error: {e}")

        self._release_all_keys()
        self.is_connected = False
        self.controller_name = None
        return False

    def connect(self, callback=None):
        """Start connection in background thread."""
        self._stop_event.clear()

        def run():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            loop.run_until_complete(self._connect_async())
            loop.close()
            if callback:
                callback()

        thread = threading.Thread(target=run, daemon=True)
        thread.start()

    def disconnect(self):
        """Request disconnection."""
        self._stop_event.set()


# ============================================================
# MENUBAR APP
# ============================================================

class Switch2BridgeApp(rumps.App):

    def __init__(self):
        super().__init__(APP_NAME, title="🎮", quit_button=None)
        self.bridge = ControllerBridge()
        self._debug_window = None
        self._debug_label = None
        self._debug_timer = None
        self._tuning_window = None
        self._tuning_controls = {}
        self._tuning_slider_formats = {}
        self._tuning_value_labels = {}
        self._build_menu()

        # Status check timer
        self._timer = rumps.Timer(self._check_status, 1)
        self._timer.start()

    def _build_menu(self):
        """Build menu based on current state."""
        self.menu.clear()

        configs_menu = rumps.MenuItem("Mapping Configurations")
        config_files = list_configuration_files()
        if not config_files:
            configs_menu.add(rumps.MenuItem("No configs found", callback=None))
        else:
            for filename in config_files:
                title = os.path.splitext(filename)[0]
                item = rumps.MenuItem(title, callback=self._apply_config_item)
                item._config_filename = filename
                item.state = 1 if filename == ACTIVE_CONFIG_FILE else 0
                configs_menu.add(item)

        sensitivity_menu = rumps.MenuItem("Mouse Sensitivity")
        for value in SENSITIVITY_PRESETS:
            sensitivity_menu.add(rumps.MenuItem(str(value), callback=self._set_mouse_sensitivity_from_item))

        if self.bridge.is_searching:
            self.title = "🔍"
            self.menu = [
                rumps.MenuItem("Searching...", callback=None),
                None,
                rumps.MenuItem("Quit", callback=self._quit),
            ]

        elif self.bridge.is_connected:
            self.title = "🟢"
            invert_item = rumps.MenuItem("Invert Y Axis", callback=self._toggle_invert_y)
            invert_item.state = 1 if MOUSE_INVERT_Y else 0
            self.menu = [
                rumps.MenuItem(f"✓ {self.bridge.controller_name}", callback=None),
                rumps.MenuItem(f"   {self.bridge.packet_count} packets", callback=None),
                None,
                rumps.MenuItem("Disconnect", callback=self._disconnect),
                None,
                configs_menu,
                sensitivity_menu,
                rumps.MenuItem("Camera Tuning...", callback=self._show_camera_tuning),
                invert_item,
                rumps.MenuItem("Right Stick Debug", callback=self._toggle_right_stick_debug),
                rumps.MenuItem("Open Settings Folder...", callback=self._open_settings_folder),
                rumps.MenuItem("Open Configuration Folder...", callback=self._open_configuration_folder),
                rumps.MenuItem("Accessibility Settings...", callback=self._open_accessibility),
                rumps.MenuItem("Test Input...", callback=self._test_input),
                rumps.MenuItem("Quit", callback=self._quit),
            ]

        else:
            self.title = "🎮"
            invert_item = rumps.MenuItem("Invert Y Axis", callback=self._toggle_invert_y)
            invert_item.state = 1 if MOUSE_INVERT_Y else 0
            self.menu = [
                rumps.MenuItem("Connect Controller", callback=self._connect),
                None,
                rumps.MenuItem("○ Not connected", callback=None),
                None,
                configs_menu,
                sensitivity_menu,
                rumps.MenuItem("Camera Tuning...", callback=self._show_camera_tuning),
                invert_item,
                rumps.MenuItem("Right Stick Debug", callback=self._toggle_right_stick_debug),
                rumps.MenuItem("Open Settings Folder...", callback=self._open_settings_folder),
                rumps.MenuItem("Open Configuration Folder...", callback=self._open_configuration_folder),
                rumps.MenuItem("Accessibility Settings...", callback=self._open_accessibility),
                rumps.MenuItem("Test Input...", callback=self._test_input),
                rumps.MenuItem("Quit", callback=self._quit),
            ]

    def _check_status(self, _):
        """Periodic status check to update menu."""
        self._build_menu()

    def _connect(self, _):
        """Start connection."""
        self.bridge.connect(callback=self._build_menu)
        self._build_menu()

    def _disconnect(self, _):
        """Disconnect."""
        self.bridge.disconnect()

    def _open_accessibility(self, _):
        open_accessibility_settings()

    def _open_settings_folder(self, _):
        if sys.platform == "darwin":
            os.system(f"open '{CONFIG_DIR}'")

    def _open_configuration_folder(self, _):
        if sys.platform == "darwin":
            os.makedirs(CONFIGURATION_DIR, exist_ok=True)
            os.system(f"open '{CONFIGURATION_DIR}'")

    def _apply_config_item(self, sender):
        filename = getattr(sender, "_config_filename", None)
        if not filename:
            return
        set_active_config(filename)
        load_mapping()
        self.bridge._release_all_keys()
        self._build_menu()
        rumps.alert(
            title="Mapping Loaded",
            message=f"Loaded configuration: {os.path.splitext(filename)[0]}",
            ok="OK"
        )

    def _toggle_right_stick_debug(self, _):
        if sys.platform != "darwin":
            rumps.alert(
                title="Right Stick Debug",
                message="Live debug is only available on macOS.",
                ok="OK"
            )
            return

        if self._debug_window is not None:
            try:
                self._debug_window.close()
            except Exception:
                pass
            self._debug_window = None
            self._debug_label = None
            if self._debug_timer is not None:
                self._debug_timer.stop()
                self._debug_timer = None
            return

        try:
            from AppKit import NSPanel, NSTextField, NSMakeRect
        except Exception:
            rumps.alert(
                title="Right Stick Debug",
                message="AppKit not available. Please try again after reinstalling the app.",
                ok="OK"
            )
            return

        window = NSPanel.alloc().initWithContentRect_styleMask_backing_defer_(
            NSMakeRect(0, 0, 320, 120),
            3,
            2,
            False
        )
        window.setTitle_("Right Stick Debug")

        label = NSTextField.alloc().initWithFrame_(NSMakeRect(20, 30, 280, 60))
        label.setBezeled_(False)
        label.setEditable_(False)
        label.setDrawsBackground_(False)
        label.setStringValue_("Move the right stick...")

        window.contentView().addSubview_(label)
        window.center()
        window.makeKeyAndOrderFront_(None)

        self._debug_window = window
        self._debug_label = label

        self._debug_timer = rumps.Timer(self._update_right_stick_debug, 0.2)
        self._debug_timer.start()

    def _update_right_stick_debug(self, _):
        if self._debug_label is None:
            return
        rx = LAST_RIGHT_STICK['rx']
        ry = LAST_RIGHT_STICK['ry']
        prx = LAST_RIGHT_STICK_PROCESSED['rx']
        pry = LAST_RIGHT_STICK_PROCESSED['ry']
        dx = LAST_MOUSE_DELTA['dx']
        dy = LAST_MOUSE_DELTA['dy']
        self._debug_label.setStringValue_(
            f"raw rx={rx:.3f}  ry={ry:.3f}\n"
            f"proc rx={prx:.3f} ry={pry:.3f}\n"
            f"mouse dx={dx} dy={dy}"
        )

    def _set_mouse_sensitivity_from_item(self, sender):
        try:
            value = float(sender.title)
        except Exception:
            return
        global MOUSE_SENSITIVITY
        MOUSE_SENSITIVITY = value
        save_settings()
        rumps.alert(
            title="Mouse Sensitivity",
            message=f"Sensitivity set to {int(MOUSE_SENSITIVITY)}",
            ok="OK"
        )

    def _toggle_invert_y(self, sender):
        global MOUSE_INVERT_Y
        MOUSE_INVERT_Y = not MOUSE_INVERT_Y
        save_settings()
        sender.state = 1 if MOUSE_INVERT_Y else 0

    def _show_camera_tuning(self, _):
        if sys.platform != "darwin":
            rumps.alert(
                title="Camera Tuning",
                message="滑轨窗口仅在 macOS 可用。",
                ok="OK"
            )
            return

        try:
            from AppKit import NSPanel, NSTextField, NSSlider, NSButton, NSMakeRect, NSApp
        except Exception:
            rumps.alert(
                title="Camera Tuning",
                message="AppKit 不可用，请重新安装应用。",
                ok="OK"
            )
            return

        if self._tuning_window is not None:
            try:
                self._tuning_window.close()
            except Exception:
                pass
            self._tuning_window = None

        window = NSPanel.alloc().initWithContentRect_styleMask_backing_defer_(
            NSMakeRect(0, 0, 460, 260),
            3,
            2,
            False
        )
        window.setTitle_("Camera Tuning")
        window.setFloatingPanel_(True)
        window.setHidesOnDeactivate_(False)

        def make_label(text, x, y, w=160, h=18):
            label = NSTextField.alloc().initWithFrame_(NSMakeRect(x, y, w, h))
            label.setBezeled_(False)
            label.setEditable_(False)
            label.setDrawsBackground_(False)
            label.setStringValue_(text)
            return label

        def make_value_label(value_text, x, y, w=60, h=18):
            label = NSTextField.alloc().initWithFrame_(NSMakeRect(x, y, w, h))
            label.setBezeled_(True)
            label.setEditable_(False)
            label.setDrawsBackground_(True)
            label.setStringValue_(value_text)
            return label

        def make_slider(value, min_value, max_value, x, y, w=240, h=20):
            slider = NSSlider.alloc().initWithFrame_(NSMakeRect(x, y, w, h))
            slider.setMinValue_(min_value)
            slider.setMaxValue_(max_value)
            slider.setDoubleValue_(value)
            slider.setTarget_(self)
            slider.setAction_("updateCameraSlider:")
            return slider

        content = window.contentView()

        labels = [
            ("Sensitivity", MOUSE_SENSITIVITY, 1.0, 200.0, "{:.1f}"),
            ("Deadzone", RIGHT_STICK_DEADZONE, 0.0, 0.5, "{:.2f}"),
            ("Exponent", RIGHT_STICK_EXPONENT, 1.0, 3.0, "{:.2f}"),
            ("Smoothing", RIGHT_STICK_SMOOTHING, 0.0, 0.9, "{:.2f}"),
        ]

        self._tuning_controls = {}
        self._tuning_slider_formats = {}
        self._tuning_value_labels = {}

        base_y = 190
        spacing = 40
        for index, (name, value, min_v, max_v, fmt) in enumerate(labels):
            y = base_y - (index * spacing)
            content.addSubview_(make_label(name, 20, y + 2, 120, 18))
            slider = make_slider(value, min_v, max_v, 140, y, 240, 20)
            value_label = make_value_label(fmt.format(value), 390, y + 1, 60, 20)
            content.addSubview_(slider)
            content.addSubview_(value_label)
            self._tuning_controls[name.lower()] = slider
            self._tuning_slider_formats[slider] = fmt
            self._tuning_value_labels[slider] = value_label

        ok_button = NSButton.alloc().initWithFrame_(NSMakeRect(270, 20, 80, 28))
        ok_button.setTitle_("OK")
        ok_button.setTarget_(self)
        ok_button.setAction_("applyCameraTuning:")

        cancel_button = NSButton.alloc().initWithFrame_(NSMakeRect(360, 20, 80, 28))
        cancel_button.setTitle_("Cancel")
        cancel_button.setTarget_(self)
        cancel_button.setAction_("cancelCameraTuning:")

        content.addSubview_(ok_button)
        content.addSubview_(cancel_button)

        try:
            NSApp.activateIgnoringOtherApps_(True)
        except Exception:
            pass
        window.center()
        window.makeKeyAndOrderFront_(None)
        try:
            window.orderFrontRegardless()
        except Exception:
            pass
        self._tuning_window = window

    def updateCameraSlider_(self, sender):
        label = self._tuning_value_labels.get(sender)
        fmt = self._tuning_slider_formats.get(sender, "{:.2f}")
        if label is not None:
            label.setStringValue_(fmt.format(sender.doubleValue()))

    def applyCameraTuning_(self, _):
        global MOUSE_SENSITIVITY, RIGHT_STICK_DEADZONE, RIGHT_STICK_EXPONENT, RIGHT_STICK_SMOOTHING
        if not self._tuning_controls:
            return

        MOUSE_SENSITIVITY = max(1.0, min(200.0, self._tuning_controls["sensitivity"].doubleValue()))
        RIGHT_STICK_DEADZONE = max(0.0, min(0.5, self._tuning_controls["deadzone"].doubleValue()))
        RIGHT_STICK_EXPONENT = max(1.0, min(3.0, self._tuning_controls["exponent"].doubleValue()))
        RIGHT_STICK_SMOOTHING = max(0.0, min(0.9, self._tuning_controls["smoothing"].doubleValue()))
        save_settings()

        if self._tuning_window is not None:
            try:
                self._tuning_window.close()
            except Exception:
                pass
            self._tuning_window = None

    def cancelCameraTuning_(self, _):
        if self._tuning_window is not None:
            try:
                self._tuning_window.close()
            except Exception:
                pass
            self._tuning_window = None

    def _send_test_input(self):
        try:
            keyboard.press('a')
            keyboard.release('a')
        except Exception:
            pass
        try:
            move_mouse_delta(10, 0)
        except Exception:
            pass

    def _test_input(self, _):
        rumps.alert(
            title="Test Input",
            message=(
                "Click OK, then focus a text field within 2 seconds.\n"
                "The app will type 'a' and move the mouse slightly."
            ),
            ok="OK"
        )
        threading.Timer(1.5, self._send_test_input).start()

    def _quit(self, _):
        """Quit app."""
        save_settings()
        self.bridge.disconnect()
        rumps.quit_application()


# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":
    try:
        print(f"\n🎮 {APP_NAME}")
        print("   App is running in the menu bar.\n")
        print("   ⚠️  Grant Accessibility access if prompted:")
        print("   System Settings → Privacy & Security → Accessibility\n")

        ensure_accessibility()

        app = Switch2BridgeApp()
        app.run()
    except Exception as exc:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        log_path = os.path.join(CONFIG_DIR, "launch_error.log")
        try:
            import traceback
            with open(log_path, "w", encoding="utf-8") as log_file:
                log_file.write(traceback.format_exc())
        except Exception:
            pass
        try:
            rumps.alert(
                title="Launch Error",
                message=(
                    "The app failed to launch.\n\n"
                    f"Error: {exc}\n\n"
                    f"Log saved to:\n{log_path}"
                ),
                ok="OK"
            )
        except Exception:
            pass
