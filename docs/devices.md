# Devices

## Arduino Uno-Q

| Username | Password |
| --- | --- |
| `arduino` | `arduino` |

Open a shell on the board over a USB-C cable:

```bash
adb shell
```

The commands below run from your computer's terminal, with the board plugged in.
Enter the board's password when asked.

### Update and upgrade

```bash
adb shell -t 'sudo apt update && sudo apt upgrade'
```

Press `Y` to install the updates. Keep the board plugged in until it finishes, then restart it:

```bash
adb shell -t 'sudo reboot'
```

### Shut down

```bash
adb shell -t 'sudo poweroff'
```

Wait about 30 seconds before you unplug the cable.
