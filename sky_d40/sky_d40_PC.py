import serial
import time
import re
import subprocess
import pyautogui
from plyer import notification
import argparse
import threading
from flask import Flask, request, jsonify
import serial.tools.list_ports
import platform

# Config
try:
    from . import config as cfg
except Exception:
    # Fallback when running as script
    import config as cfg

def e_print(*args, **kwargs):
    DEBUG = getattr(cfg, 'DEBUG', False)
    if DEBUG:
        import sys
        print(*args, file=sys.stderr, **kwargs)

class SamsungRemoteControl:
    def __init__(self, serial_port='auto', baud_rate=115200, mode='serial'):

        # Auto-detection is allowed, but webhook mode doesn't need serial
        if mode == 'serial' and not serial_port:
            serial_port = 'auto'

        # Multi-press mapping cell phone style
        self.keypad_map = {
            '2': 'abc',
            '3': 'def',
            '4': 'ghi',
            '5': 'jkl',
            '6': 'mno',
            '7': 'pqrs',
            '8': 'tuv',
            '9': 'wxyz',
            '0': ' '
        }
        self.keypad_last_digit = None
        self.keypad_press_count = 0
        self.keypad_last_time = 0
        self.keypad_timeout = getattr(cfg, 'KEYPAD_TIMEOUT', 0.85)  # seconds to reset sequence

        self.serial_port = serial_port
        self.baud_rate = baud_rate
        self.ser = None
        self.mouse_mode = False  # False = keyboard, True = mouse
        self.mouse_sensitivity = getattr(cfg, 'MOUSE_SENSITIVITY', 5)
        self.running = False
        self.mode = mode  # 'serial' or 'webhook'

        # SKY D40 Commands Arduino mapping
        self.commands = {
            0xE51A2F86: "POWER",
            0xED122F86: "VOL+",
            0xE41B2F86: "VOL-",
            0xF8072F86: "CH+",
            0xFE012F86: "CH-",
            0xF50A2F86: "MUTE",
            0x639C2F86: "GUIDE",
            0x7D822F86: "MENU",
            0x6C932F86: "MOSAIC",
            0xFC032F86: "INFO",
            0xEA152F86: "PLUS",
            0x708F2F86: "INFO_MIDDLE",
            0xE01F2F86: "RED",
            0xE11E2F86: "GREEN",
            0xFB042F86: "YELLOW",
            0xF6092F86: "BLUE",
            0x748B2F86: "UP",
            0x6E912F86: "DOWN",
            0x77882F86: "LEFT",
            0x629D2F86: "RIGHT",
            0xEF102F86: "CONFIRMA",
            0x79862F86: "RETURN",
            0xFD022F86: "1",
            0xEC132F86: "2",
            0xF30C2F86: "3",
            0xE9162F86: "4",
            0xEB142F86: "5",
            0xE8172F86: "6",
            0xE7182F86: "7",
            0xF20D2F86: "8",
            0xE6192F86: "9",
            0xF10E2F86: "0",
        }

        # SKY D40 Commands ESP8266 mapping
        self.commands_esp8266 = {
            0X61F458A7: "POWER",
            0X61F448B7: "VOL+",
            0X61F4D827: "VOL-",
            0X61F4E01F: "CH+",
            0X61F4807F: "CH-",
            0X61F450AF: "MUTE",
            0X61F439C6: "GUIDE",
            0X61F441BE: "MENU",
            0X61F4C936: "MOSAIC",
            0X61F4C03F: "INFO",
            0X61F4A857: "PLUS",
            0X61F4F10E: "INFO_MIDDLE",
            0X61F4F807: "RED",
            0X61F47887: "GREEN",
            0X61F420DF: "YELLOW",
            0X61F4906F: "BLUE",
            0X61F4D12E: "UP",
            0X61F48976: "DOWN",
            0X61F411EE: "LEFT",
            0X61F4B946: "RIGHT",
            0X61F408F7: "CONFIRMA",
            0X61F4619E: "RETURN",
            0X61F440BF: "1",
            0X61F4C837: "2",
            0X61F430CF: "3",
            0X61F46897: "4",
            0X61F428D7: "5",
            0X61F4E817: "6",
            0X61F418E7: "7",
            0X61F4B04F: "8",
            0X61F49867: "9",
            0X61F4708F: "0",
        }

        # Repeat control
        self.last_command = None
        self.repeat_count = 0
        self.repeat_accel = 1.0  # Acceleration factor
        self.repeat_accel_step = getattr(cfg, 'REPEAT_ACCEL_STEP', 0.1)  # Increment per repeat
        self.repeat_accel_max = getattr(cfg, 'REPEAT_ACCEL_MAX', 3)  # Maximum limit

        # Auto acceleration for movement/volume keys
        self.movement_keys = getattr(cfg, 'MOVEMENT_KEYS', ["UP", "DOWN", "LEFT", "RIGHT", "VOL+", "VOL-", "CH+", "CH-"])
        self.key_repeat_count = {}
        self.key_repeat_timer = {}
        self.auto_accel_threshold = getattr(cfg, 'AUTO_ACCEL_THRESHOLD', 4)  # presses to trigger auto acceleration
        self.key_timeout = getattr(cfg, 'KEY_TIMEOUT', 2.0)  # seconds to reset key count
    
    def auto_detect_arduino(self):
        """Auto-detect Arduino/ESP8266 on COM ports (Windows only)"""
        if platform.system() != 'Windows':
            return None
            
        arduino_keywords = ['Arduino', 'ESP8266', 'NodeMCU', 'CH340', 'CP2102', 'FTDI', 'USB-SERIAL']
        detected_ports = []
        
        try:
            ports = serial.tools.list_ports.comports()
            e_print("🔍 Scanning COM ports for Arduino/ESP8266...")
            
            for port in ports:
                port_info = f"{port.device} - {port.description} - {port.manufacturer}"
                e_print(f"   Found: {port_info}")
                
                # Check if any Arduino keyword is in the port description
                for keyword in arduino_keywords:
                    if keyword.lower() in port_info.lower():
                        detected_ports.append(port.device)
                        break
            
            if detected_ports:
                selected_port = detected_ports[0]  # Use first detected
                e_print(f"🎯 Auto-selected: {selected_port}")
                return selected_port
            else:
                e_print("❌ No Arduino/ESP8266 found. Available ports:")
                for port in ports:
                    e_print(f"   {port.device} - {port.description}")
                return None
                
        except Exception as e:
            e_print(f"❌ Error scanning ports: {e}")
            return None

    def connect_serial(self):
        """Connects to Arduino serial port with continuous retry"""
        retry_count = 0
        while True:
            retry_count += 1
            e_print(f"🔄 Connection attempt #{retry_count}")
            
            # Auto-detect if no port specified or if specified port doesn't exist
            if not self.serial_port or self.serial_port == 'auto':
                detected_port = self.auto_detect_arduino()
                if detected_port:
                    self.serial_port = detected_port
                else:
                    e_print("❌ No Arduino/ESP8266 detected, retrying in 3 seconds...")
                    time.sleep(3)
                    continue
            
            try:
                self.ser = serial.Serial(self.serial_port, self.baud_rate, timeout=1)
                time.sleep(2)  # Wait for Arduino initialization
                e_print(f"🔌 Connected to {self.serial_port}")
                return True
            except (serial.SerialException, FileNotFoundError) as e:
                e_print(f"❌ Connection error on {self.serial_port}: {e}")
                # Try auto-detection as fallback
                if self.serial_port != 'auto':
                    e_print("🔄 Trying auto-detection as fallback...")
                    detected_port = self.auto_detect_arduino()
                    if detected_port and detected_port != self.serial_port:
                        try:
                            self.serial_port = detected_port
                            self.ser = serial.Serial(self.serial_port, self.baud_rate, timeout=1)
                            time.sleep(2)
                            e_print(f"🔌 Connected to {self.serial_port} (auto-detected)")
                            return True
                        except Exception as e2:
                            e_print(f"❌ Auto-detection also failed: {e2}")
                
                # Reset to auto for next attempt
                self.serial_port = 'auto'
                e_print("🔄 Retrying connection in 3 seconds...")
                time.sleep(3)
            except Exception as e:
                e_print(f"❌ Unexpected connection error: {e}")
                self.serial_port = 'auto'
                e_print("🔄 Retrying connection in 3 seconds...")
                time.sleep(3)
    
    def parse_command(self, line):
        """
        Extracts IR code from serial line.
        Supports formats:
        - "Código recebido: XXXXXX (0xXXXXXXXX)"
        - "0xEF102F86, Address: 0x2F86, Command: 0x10"
        - "0XEF102F86, ..." (maiúsculo)
        """
        # Find all 0x... hex occurrences and pick the longest hex sequence found
        # This handles inputs like '0xEF102F86NEC' (we'll pick 'EF102F86') and
        # ignore shorter/invalid suffixes like '0x2743RC6' (we'll prefer 8-digit codes)
        hex_matches = re.findall(r'0[xX]([0-9A-Fa-f]+)', line)
        if hex_matches:
            # Choose longest match (prefer 8-digit NEC codes); trim to 8 if longer
            best = max(hex_matches, key=len)
            if len(best) > 8:
                best = best[:8]
            try:
                return int(best, 16)
            except ValueError:
                # Fallback: try to find any 8-digit group specifically
                mm = re.search(r'0[xX]([0-9A-Fa-f]{8})', line)
                if mm:
                    return int(mm.group(1), 16)
        # Try old pattern
        match = re.search(r'Código recebido: (\d+)', line)
        if match:
            return int(match.group(1))
        return None

    
    def execute_action(self, command_code):
        if command_code in self.commands:
            command = self.commands[command_code]
            mapa = "Arduino"
        elif command_code in self.commands_esp8266:
            command = self.commands_esp8266[command_code]
            mapa = "ESP8266"
        else:
            return

        e_print(f"[DEBUG] Código 0x{command_code:X} reconhecido no mapa: {mapa}")

        # Auto acceleration for movement/volume keys
        current_time = time.time()
        # If switching between different movement/volume keys, reset acceleration so
        # switching does not inherit the previous key's accumulated accel.
        if command in self.movement_keys:
            if self.last_command and self.last_command != command:
                # Switching keys: clear acceleration and per-key counters for the new key
                self.repeat_accel = 2.0
                self.repeat_count = 0
                # reset the counter for this command (safe to overwrite)
                self.key_repeat_count[command] = 0
                # reset timer for this command so it starts fresh
                self.key_repeat_timer[command] = current_time

                e_print(f"Switching movement/volume key to {command}, resetting acceleration and counters")

            # Reset count if timeout passed
            if command in self.key_repeat_timer:
                if current_time - self.key_repeat_timer[command] > self.key_timeout:
                    # Timeout without repeats: clear per-key counter
                    self.key_repeat_count[command] = 0
                    # And reset global repeat acceleration so subsequent presses start fresh
                    self.repeat_accel = 2.0
                    self.repeat_count = 0

                    e_print(f"Timeout on {command}, resetting repeat count and acceleration")

            # Increment count
            self.key_repeat_count[command] = self.key_repeat_count.get(command, 0) + 1
            self.key_repeat_timer[command] = current_time

            # Auto acceleration
            if self.key_repeat_count[command] >= self.auto_accel_threshold:
                self.repeat_accel = self.repeat_accel_max
                e_print(f"🚀 Auto-acceleration activated for {command} (x{self.repeat_accel})")

        # If it's a REPEAT, only repeat if last command is valid and different from REPEAT
        if command == "REPEAT":
            if self.last_command and self.last_command != "REPEAT":
                self.repeat_count += 1
                # Incremental acceleration
                if self.repeat_accel < self.repeat_accel_max:
                    self.repeat_accel = min(self.repeat_accel_max, self.repeat_accel + self.repeat_accel_step)
                e_print(f"🔁 Repeat #{self.repeat_count} (x{self.repeat_accel:.2f}): {self.last_command}")
                self.execute_command_action(self.last_command, repeat_accel=self.repeat_accel)
                # Adjust wait time to accelerate
                time.sleep(max(0.01, 0.05 / self.repeat_accel))
            return

        # Normal command - reset counter and save as last, but only if it's not REPEAT
        self.repeat_count = 0
        if command not in self.movement_keys:  # Don't reset accel for movement keys
            self.repeat_accel = 1.0
        self.last_command = command
        e_print(f"🎮 Executing: {command}")
        self.execute_command_action(command, repeat_accel=self.repeat_accel)
        
    def execute_command_action(self, command, repeat_accel=1.0):
        """Executes specific command action. repeat_accel controls repeat acceleration."""
        try:
            if command == "POWER":
                pyautogui.hotkey('winleft', 'l')
            elif command == "MUTE":
                pyautogui.press('volumemute')
            elif command == "RETURN":
                pyautogui.press('esc')
            elif command == "BLUE":
                pyautogui.press('backspace')
            elif command == "MOSAIC":
                subprocess.Popen(['osk.exe'], shell=True)
            elif command == "INFO":
                self.mouse_mode = not self.mouse_mode
                mode = "🖱️ MOUSE" if self.mouse_mode else "⌨️ KEYBOARD"
                e_print(f"🔄 Mode changed to: {mode}")
                self.show_notification(f"Mode: {mode}")
            elif command in ["UP", "DOWN", "LEFT", "RIGHT"]:
                self.handle_navigation(command, repeat_accel=repeat_accel)
            elif command == "CONFIRMA":
                if self.mouse_mode:
                    e_print("🔘 Click")
                    pyautogui.click()
                else:
                    e_print("🔘 Pressing enter")
                    pyautogui.press('enter')
            elif command in ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0"]:
                self.handle_keypad_input(command)
            elif command == "VOL+":
                for _ in range(int(repeat_accel)):
                    pyautogui.press('volumeup')
            elif command == "VOL-":
                for _ in range(int(repeat_accel)):
                    pyautogui.press('volumedown')
            elif command == "CH+":
                for _ in range(int(repeat_accel)):
                    pyautogui.press('pageup')
            elif command == "CH-":
                for _ in range(int(repeat_accel)):
                    pyautogui.press('pagedown')
        except Exception as e:
            e_print(f"❌ Error executing {command}: {e}")
 
    def handle_keypad_input(self, digit):
        """Implements multi-press cell phone style for numbers."""
        now = time.time()
        
        # If digit changed or timeout passed, send previous character
        if (self.keypad_last_digit != digit and self.keypad_last_digit is not None) or (now - self.keypad_last_time > self.keypad_timeout):
            self.commit_keypad_char()
            self.keypad_press_count = 0
        
        self.keypad_last_time = now
        
        if self.keypad_last_digit == digit:
            self.keypad_press_count += 1
            
            if self.keypad_press_count == 2:
                # Second press: delete number and type first letter
                pyautogui.press('backspace')  # Delete number
                chars = self.keypad_map.get(digit, '')
                if chars:
                    pyautogui.typewrite(chars[0])  # First letter
                    e_print(f"[KEYPAD NUM] {digit * self.keypad_press_count} → '{chars[0]}' (wait or press another number to confirm)")
            elif self.keypad_press_count > 2:
                # Third press and beyond: delete and type next letter
                chars = self.keypad_map.get(digit, '')
                if chars:
                    pyautogui.press('backspace')  # Delete previous letter
                    idx = (self.keypad_press_count - 2) % len(chars)
                    pyautogui.typewrite(chars[idx])
                    e_print(f"[KEYPAD NUM] {digit * self.keypad_press_count} → '{chars[idx]}' (wait or press another number to confirm)")
            else:
                # First press: type the number
                pyautogui.typewrite(digit)
                e_print(f"[KEYPAD NUM] {digit} → '{digit}' (wait or press again for letters)")
        else:
            # Changed digit: first press of new digit
            self.keypad_press_count = 1
            pyautogui.typewrite(digit)
            e_print(f"[KEYPAD NUM] {digit} → '{digit}' (wait or press again for letters)")
            
        self.keypad_last_digit = digit

    def commit_keypad_char(self):
        """Sends the character selected by multi-press."""
        # No need to do anything, as we already typed in real time
        self.keypad_last_digit = None
        self.keypad_press_count = 0
    
    def handle_navigation(self, direction, repeat_accel=1.0):
        """Handles navigation according to mode (mouse or keyboard), with acceleration."""
        if self.mouse_mode:
            x, y = pyautogui.position()
            delta = int(self.mouse_sensitivity * repeat_accel)
            if direction == "UP":
                pyautogui.moveTo(x, y - delta)
            elif direction == "DOWN":
                pyautogui.moveTo(x, y + delta)
            elif direction == "LEFT":
                pyautogui.moveTo(x - delta, y)
            elif direction == "RIGHT":
                pyautogui.moveTo(x + delta, y)
        else:
            direction_keys = {
                "UP": "up",
                "DOWN": "down",
                "LEFT": "left",
                "RIGHT": "right"
            }
            for _ in range(int(repeat_accel)):
                pyautogui.press(direction_keys[direction])
    def show_notification(self, message):
        """Shows temporary notification"""
        notification.notify(
            title="Sky D40",
            message=message,
            timeout=2  # seconds
        )
    
    def run(self):
        print(f"System ready to receive commands!")
        SamsungRemoteControl.show_notification(self, "ℹ️ Remember to press \"INFO\" to toggle mouse/keyboard mode.")
        """Main loop: choices between serial or webhook mode."""
        if self.mode == 'webhook':
            app = Flask(__name__)
            self.running = True

            @app.route('/ir', methods=['POST'])
            def ir_webhook():
                data = request.get_json(force=True)
                ir_signal = data.get('ir_signal', '')
                e_print(f"[WEBHOOK] Received: {ir_signal}")
                command_code = self.parse_command(ir_signal)
                if command_code:
                    self.execute_action(command_code)
                    return jsonify({'status': 'ok'}), 200
                return jsonify({'status': 'ignored'}), 400

            def flask_thread():
                e_print("\n System ready to receive commands via webhook. POST to /ir. Press Ctrl+C to stop.\n")
                SamsungRemoteControl.show_notification(self, "🔗 System ready (webhook)")
                app.run(host='0.0.0.0', port=5000, debug=False, use_reloader=False)

            t = threading.Thread(target=flask_thread)
            t.daemon = True
            t.start()
            try:
                while self.running:
                    time.sleep(1)
            except KeyboardInterrupt:
                e_print("\n🛑 Stopping system...")
            finally:
                self.stop()
        else:
            self.connect_serial()  # Will retry until successful
            self.running = True
            e_print("\n🎮 System ready to receive commands (serial). Press Ctrl+C to stop.\n")
            SamsungRemoteControl.show_notification(self, "🔗 System ready (serial)")
            try:
                while self.running:
                    if self.ser and self.ser.in_waiting:
                        line = self.ser.readline().decode('utf-8', errors='ignore').strip()
                        if line:
                            e_print(f"{line}")
                            command_code = self.parse_command(line)
                            if command_code:
                                self.execute_action(command_code)
                    elif not self.ser:
                        # If connection was lost, try to reconnect
                        e_print("🔌 Connection lost, attempting to reconnect...")
                        self.connect_serial()
                    time.sleep(0.01)
            except KeyboardInterrupt:
                e_print("\n🛑 Stopping system...")
            finally:
                self.stop()
    
    def stop(self):
        """Stops the system and closes connections"""
        self.running = False
        if self.ser:
            self.ser.close()
        e_print("✅ System stopped.")


def main():
    # Settings
    BAUD_RATE = 115200

    # Argumentos de linha de comando
    parser = argparse.ArgumentParser(description='SKY D40 - Remote Control - Serial/Webhook')
    parser.add_argument('--mode', choices=['serial', 'webhook'], default='serial', help='Operation mode: serial or webhook (Default: serial)')
    parser.add_argument('--serial-port', default='auto', help='Serial Port (ex: COM5, or "auto" for auto-detection)')
    parser.add_argument('--baud', type=int, default=BAUD_RATE, help='Baud rate (Default: 115200)')
    args = parser.parse_args()

    # Disable pyautogui fail-safe for full control
    pyautogui.FAILSAFE = False

    print("\n=== SKY D40 - Remote Control System - by Gustavo Henn ===\n")
    print(f"Mode: {args.mode}, Serial Port: {args.serial_port}, Baud Rate: {args.baud}")
    print("Press Ctrl+C to stop the system.")

    # Auto-restart loop for robustness
    restart_count = 0
    while True:
        try:
            restart_count += 1
            e_print(f"🔄 Starting system (attempt #{restart_count})")
            
            # Create and start controller
            controller = SamsungRemoteControl(args.serial_port, args.baud, mode=args.mode)
            controller.run()
            break  # Exit if run() completes normally
            
        except KeyboardInterrupt:
            e_print("\n🛑 User requested shutdown...")
            break
        except Exception as e:
            e_print(f"❌ System crashed: {e}")
            e_print(f"🔄 Auto-restarting in 3 seconds... (attempt #{restart_count + 1})")
            time.sleep(3)
        finally:
            try:
                if 'controller' in locals():
                    controller.stop()
            except:
                pass

if __name__ == "__main__":
    main()
