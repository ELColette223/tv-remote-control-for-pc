"""Configuration constants for SKY D40 controller.

Keep only tunable system settings here. Command maps remain in main module.
"""

# Serial / runtime defaults
SERIAL_PORT_DEFAULT = 'auto'
BAUD_RATE = 115200
MODE_DEFAULT = 'serial'

# UI / input
KEYPAD_TIMEOUT = 0.85  # seconds to reset multi-press keypad sequence
MOUSE_SENSITIVITY = 5
NOTIFICATION_TIMEOUT = 2  # seconds

# Auto-acceleration
MOVEMENT_KEYS = ["UP", "DOWN", "LEFT", "RIGHT", "VOL+", "VOL-", "CH+", "CH-"]
AUTO_ACCEL_THRESHOLD = 4  # presses to trigger auto accel
KEY_TIMEOUT = 2.0  # seconds to reset per-key counter
REPEAT_ACCEL_STEP = 0.1
REPEAT_ACCEL_MAX = 8

# Debug enable
DEBUG = False