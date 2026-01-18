# 🎮 Switch 2 Pro Controller - macOS BLE Bridge

**The first working Bluetooth LE client for the Nintendo Switch 2 Pro Controller on macOS.**

A Python-based bridge that connects to the Switch 2 Pro Controller via BLE and translates inputs to keyboard presses for use with emulators like Ryujinx.

<p align="center">
  <img src="assets/demo.gif" alt="Demo" width="600">
</p>

[![macOS](https://img.shields.io/badge/macOS-Ventura%2B-blue?logo=apple)](https://www.apple.com/macos)
[![Python](https://img.shields.io/badge/Python-3.9%2B-green?logo=python)](https://python.org)
[![License](https://img.shields.io/badge/License-MIT-yellow)](LICENSE)

---

## ⚠️ What This Is (and Isn't)

**This is NOT a system driver.** It won't make your controller appear in System Preferences or work natively with games.

**This IS:**
- ✅ A BLE client that reads controller inputs via Bluetooth Low Energy
- ✅ A keyboard bridge that converts inputs to key presses for Ryujinx
- ✅ A reference implementation for the Switch 2 Pro Controller BLE protocol

## 🚀 Features

- ✅ **Full button mapping** - All buttons, triggers, D-pad working
- ✅ **Analog sticks** - Both sticks with 12-bit precision
- ✅ **Grip buttons** - Switch 2 exclusive GL/GR buttons supported
- ✅ **Ryujinx compatible** - Keyboard bridge for emulator support
- ✅ **No pairing required** - Bypasses macOS Bluetooth limitations

## 🤔 Why This Exists

The Nintendo Switch 2 Pro Controller (Product ID: `0x2069`) doesn't work with macOS natively:

| Method | Status | Problem |
|--------|--------|---------|
| USB | ❌ | Firmware blocks non-Switch connections |
| Bluetooth Classic | ❌ | macOS can't discover/pair with it |
| Bluetooth LE | ✅ | Works with custom BLE client (this project) |

This bridge connects via BLE using the `bleak` library, reads the raw input data, and converts it to keyboard presses that Ryujinx can use.

## 📋 Requirements

- macOS Ventura (13.0) or later
- Python 3.9+
- Nintendo Switch 2 Pro Controller

## 🔧 Installation

```bash
# Clone the repository
git clone https://github.com/AurelienDesert/switch2-mac-bridge.git
cd switch2-mac-bridge

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```
