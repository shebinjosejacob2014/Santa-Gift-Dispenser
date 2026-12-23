# Wiring — Santa's Magic Mirror

## Servos (hardware PWM, no Arduino)

| Servo | Signal → RDK 40-pin | PWM (sysfs) | Rest |
|---|---|---|---|
| Arm 1 | pin **32** (verified) | `pwmchip0/pwm0` (pwm@34170000 ch0) | 180° |
| Arm 2 | pin **33** (verified) | `pwmchip0/pwm1` (pwm@34170000 ch1) | 0° |

- Servo **power (red)** → external 5–6 V supply (≥ 2 A for two servos). **Never** the RDK 5 V pin.
- Servo **ground (brown/black)** → supply GND **and** an RDK GND pin (e.g. pin 30 or 34). Common ground is required.
- 50 Hz, 500–2500 µs pulse = 0–180°. 3.3 V signal drives most hobby servos.
- If an arm doesn't move, swap `arm1_pwm`/`arm2_pwm` channels in `config.yaml`, or check `srpi-config` PWM setting.
- Permissions: `/etc/udev/rules.d/99-santa-pwm.rules` gives group `gpio` write access to PWM sysfs.

Test (from the `Code` folder): `python3 tools/test_servos.py --rest | --fakeout | --dispense`

## Camera
USB webcam in any USB-A port → `/dev/video0`.

## Audio
Speaker on the board's audio output (ES8326 codec, ALSA card 0). Set volume with `alsamixer -c 0`.
