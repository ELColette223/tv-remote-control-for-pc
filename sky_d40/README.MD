
# sky_d40 Remote Control Mapping

## Script `sky_d40_PC.py`

This script allows you to map the keys of the `sky_d40` remote control for use with a PC. It uses the `pynput` library to listen for key presses and send corresponding commands based on the remote's key mappings.

### Features
- Maps IR remote codes to readable command names
- Listens for remote key presses and triggers actions on the PC
- Easily customizable key mapping


### Requirements
- Python 3.x
- `pynput` library (install with `pip install pynput`)

### Installation
1. Make sure you have Python 3 installed on your system.
2. Install the required dependencies:
   ```sh
   pip install -r requirements.txt
   ```
3. Edit config on `config.py`
4. Connect your IR receiver to your PC (e.g., via USB).

#### Detail: for `sky_d40_esp8266.ino` you need to configure your Wi-Fi credentials and the IP address of your PC in the Arduino sketch.

### Usage
Run the script with Python:
```sh
python sky_d40_PC.py
```

The script will start listening for IR signals from the `sky_d40` remote. When a mapped key is pressed, the corresponding command will be triggered on your PC.

You can customize the actions for each command by editing the script and modifying the `self.commands` dictionary and the handler functions.

### How it works
The script listens for IR codes from the remote control. When a code is received, it looks up the code in the `self.commands` dictionary to find the corresponding command name. You can then define what action should be taken for each command (e.g., adjust volume, open a menu, etc.).

The mapping is shown below:

## Map keys for controller sky_d40

Map of the `sky_d40` can be found in `sky_d40_PC.py` in the `self.commands` dictionary.

You can check the [remote_map.png](remote_map.png) to see the physical layout and mapping of the keys on the remote control.
