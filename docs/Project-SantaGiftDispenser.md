# Santa Gift Dispenser

![Santa Gift Dispenser](../assets/santa-dispenser.jpg)
<!-- TODO: add a photo of the build at assets/santa-dispenser.jpg -->

## Project overview

Santa Gift Dispenser is a talking, camera-driven Christmas gift box built on the RDK X5. It needs no display and no internet. When someone walks up, Santa wakes, looks at them and guesses their age, always flatteringly. Kids get a present straight away. Grown-ups have to earn theirs: Santa challenges them to rock-paper-scissors or a coin flip, played with real hand gestures in front of the camera. Santa teases the loser and offers a rematch until everyone wins, then two servo arms push the gift out while Jingle Bells plays in time with the motion. All vision runs on the RDK X5 BPU, and every spoken line is put together and voiced on the board.

## Links

- Repository: https://github.com/shebinjosejacob2014/Santa-Gift-Dispenser
- Demo video: https://www.youtube.com/watch?v=sglIk4zmvb4
- Creator/team: Coders Cafe
- Creator profile: https://www.youtube.com/@CodersCafeTech
- Source license: [CC BY-NC-SA 4.0](../LICENSE)

## Features

- **Kid or grown-up:** Santa estimates age from the face. Anyone who looks under 16 gets a gift at once, and the age he announces is always nudged a few years younger.
- **Hand-gesture games:** grown-ups play rock-paper-scissors (open hand = paper, victory sign = scissors, any other raised hand = rock) or call a coin flip (thumbs up = heads, open hand or thumbs down = tails).
- **Everybody wins eventually:** a loss earns a gentle tease and a rematch. After five losses Santa gives in, and if he can't read a hand at all, "Christmas magic" counts it as a win.
- **Never the same twice:** speech comes from a mix-and-match grammar of festive one-liners, with no repeats among recent lines. There are no fixed announcements.
- **Showmanship:** a fake-out where the arm starts to move and stops ("Oops, wrong button!"), a gift line spoken before the gift comes out, and a Jingle Bells jingle synced to the arm moves.
- **Private by design:** no images are stored or sent anywhere. The only network output is an optional LAN preview for debugging.

## How RDK X5 is used

Everything runs on the RDK X5. The heavy vision models are the stock TROS models on the BPU, which leaves the CPU free for age estimation, the game logic and speech.

- BPU, body/face/hand detection (TROS `mono2d_body_detection`): `multitask_body_head_face_hand_kps_960x544.hbm` finds faces, heads and hands in each USB camera frame.
- BPU, hand landmarks (TROS `hand_lmk_detection`): `handLMKs.hbm` gives 21 keypoints per hand. Santa's own rule in `santa/hands.py` uses them to tell rock from paper and scissors.
- BPU, gestures (TROS `hand_gesture_detection`): `gestureDet_8x21.hbm` names Palm, Victory and ThumbUp. Votes over about 1.5 s smooth out flicker.
- CPU, age estimation: OpenCV YuNet (`face_detection_yunet_2023mar.onnx`) plus a Caffe age net (`age_net.caffemodel`), run in a separate worker process so the game loop never stalls.
- CPU, voice: Piper TTS (`en_US-joe-medium.onnx`) with a compression/clarity filter. Lines are split into sentences, cached per sentence and streamed, so Santa starts talking while later sentences render.
- 40-pin GPIO, hardware PWM: two servos on pins 32 and 33 driven through sysfs `pwmchip0` channels 0 and 1 at 50 Hz, with no Arduino or servo HAT. Moves are timed against the clock so they stay in sync with the music under load.
- Audio and web: the onboard ES8326 audio output plays through PulseAudio, and the TROS websocket server on port 8000 shows `/santa_view`, the camera image labelled with what Santa is reading.

## System architecture

![Santa Gift Dispenser architecture](../assets/architecture.svg)

Two systemd services run on the board. `santa-vision.service` starts the TROS pipeline: USB camera, then body/face/hand detection, then hand landmarks, then gestures, all on the BPU. It publishes `/hobot_hand_gesture_detection` and `/image`. `santa.service` is the Python app. It turns those messages into people and hands, sends face crops to the age worker, and runs the game state machine (idle → wake → scan → kid gift or game → fake-out → dispense → bye). It speaks through Piper and drives the servos, and it republishes `/santa_view` for the debug preview.

## Bill of materials / BOM

| Item | Quantity | Notes |
| --- | ---: | --- |
| RDK X5 | 1 | Runs vision (BPU), game, voice and servo PWM |
| RDK X5 power supply | 1 | USB-C, 5 V / 5 A |
| microSD card | 1 | RDK OS (Ubuntu 22.04) with TROS Humble |
| USB webcam | 1 | Any UVC camera, 640x480 is enough |
| MG90 servo, 180° | 2 | Arm 1 (gift pusher) and arm 2 (hatch/kicker) |
| External servo supply | 1 | 5–6 V, at least 2 A; never use the RDK 5 V pin |
| Speaker | 1 | Board audio output (ES8326) |
| Jumper wires | ~6 | Signal to pins 32/33, common ground to RDK GND |
| Dispenser box with two arms | 1 | Mechanism from the original Arduino sketch (`dispenser/dispenser.ino`) |
| Small gifts | lots | Sweets or small wrapped presents that fit the chute |

## Build notes

- **Mechanical:** two arms work in sequence. Arm 2 rests at 0°, swings out to 160°, waits 0.5 s and returns. Then arm 1 rests at 180°, swings to 20°, holds for 3 s so the gift clears, and returns. The fake-out moves arm 2 only to 90° and back. Arms always return to rest with a slow sweep, including on shutdown.
- **Electrical:** servo signals go to 40-pin pins 32 (arm 1) and 33 (arm 2), which are hardware PWM channels 0 and 1. Servo power comes from a separate 5–6 V supply whose ground is joined to an RDK GND pin. A udev rule (`/etc/udev/rules.d/99-santa-pwm.rules`) lets the app write the PWM sysfs files without root.
- **Software:** the game is a tick-based state machine (`santa/game.py`) with unit tests for every flow (107 tests). Hand reads use every hand in view, even when the hand hides the face, and Santa asks players to hold their hand out, away from the face, where the detector is most reliable. Timings, angles and thresholds live in `santa/config.py` and can be overridden in `config.yaml`.

Wiring details are in [docs/WIRING.md](WIRING.md).

## Setup and run

Requirements: RDK X5 with the RDK OS (Ubuntu 22.04) and TROS Humble installed, a USB webcam, a speaker on the board audio output, and two servos wired as above. Python packages are listed in `requirements.txt`, plus `piper-tts==1.2.0`. Models are downloaded once, after which everything runs offline. File paths and commands on this page are relative to the `Code` folder.

```bash
cd ~/Santa/Code
./tools/fetch_models.sh && pip3 install --user -r requirements.txt piper-tts==1.2.0   # face, age and voice models
mkdir -p ros/config && cp /opt/tros/humble/lib/{mono2d_body_detection,hand_lmk_detection,hand_gesture_detection}/config/* ros/config/   # TROS BPU models
python3 tools/make_sfx.py && python3 tools/test_servos.py --dispense                    # jingle + sound effects; check the arms
sudo cp deploy/*.service /etc/systemd/system && sudo systemctl enable --now santa-vision santa   # start on boot
```

Logs: `journalctl -u santa -f`. Debug preview: `http://<rdk-ip>:8000`. Wiring and servo tests: [docs/WIRING.md](WIRING.md).

## Known limitations and safety

- Age estimation from a single face crop is rough, so a few adults will be waved through as kids. For a gift dispenser that is a feature.
- Hand detection depends on where the hand is held: it works best held out and away from the face, and fails with strong back-light.
- Piper renders at about real time on a loaded CPU, so the first time a new sentence is used it can start up to about 1 s late. Cached sentences play instantly.
- The game follows the nearest player. Crowds can confuse who is playing.
- Servos must be powered from their own supply. Powering them from the RDK 5 V pin can brown out or damage the board.
- Moving arms can pinch fingers. Keep the mechanism enclosed and supervise small children.
- The web preview on port 8000 has no authentication. Run it only on a trusted LAN, or stop `santa-vision`'s websocket for events.

## Future ideas

- A wake word or voice reply ("Santa, I want a rematch!") using an onboard speech model.
- A gift counter and a "Santa is out of presents" mode, using a sensor in the chute.
- More hand games, such as "Santa says" with gesture sequences or a finger-count guessing game.

## License

Copyright (c) 2026 Coders Cafe. This project is licensed under the [Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International License](../LICENSE) (CC BY-NC-SA 4.0). You may share and adapt it for non-commercial purposes if you credit Coders Cafe and share your version under the same license.

The sound effects in `assets/sfx` are generated procedurally by `tools/make_sfx.py`. The TROS models, Piper voice, YuNet and age-net models keep their own upstream licenses.
