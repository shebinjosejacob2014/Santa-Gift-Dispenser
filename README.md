# Santa Gift Dispenser: A Talking, Hand-Reading Gift Box on the RDK X5

![Santa Gift Dispenser with presents and baubles](assets/Santa.jpg)

*Kids get a present. Grown-ups have to beat Santa first.*

## The Story: Santa Needed a Day Job

Every December the same thing happens at our office party. The gift table fills up, someone shouts "help yourselves!", and within ten minutes it looks like a raccoon got there first. The kids have no idea which box is theirs, the grown-ups are too polite to dig in, and nobody remembers who gave what.

So we asked a simple question: what if the presents were handed out by someone who actually *looked* at you?

Not a button. Not a vending machine. A Santa. One who notices when you walk up, says hello, guesses your age (always a few kind years younger), and decides what you deserve.

The rules wrote themselves:

- **Little ones** don't wait. Santa spots them, cheers, and the gift comes straight out.
- **Grown-ups** have to earn it. One quick game of rock-paper-scissors, played with a real hand in front of the camera.
- **Everybody** still wins. Lose the first round and Santa calls a rematch. By the second round, Christmas magic is on your side.

Then came the hard part. The box had no screen, no keyboard and no cloud to lean on. Everything, from spotting a face to reading a hand to finding the right words, had to happen inside the box, on one small board. That board became the RDK X5: its BPU watches faces and hands, its CPU gives Santa a voice, and two little servo arms do the heavy lifting while Jingle Bells plays along.

No picture ever leaves the box. The only thing that comes out is the present.

![Santa Gift Dispenser seen from the side](assets/SantaSide.jpg)

## Project overview

Santa Gift Dispenser is a Christmas gift box that watches, talks and plays. It runs on a [D-Robotics RDK X5](https://d-robotics.cc/rdkx5) with a USB webcam, a speaker and two MG90 servos, and it has no screen. When someone walks up, Santa wakes, looks them over and announces their age, always a few years younger than it looks. Anyone who seems under 16 gets a gift straight away. Grown-ups are challenged to rock-paper-scissors, played with a real hand gesture in front of the camera. Lose the first round and Santa calls a rematch; the second round is always yours, because everybody gets a present. When it's time, Santa announces the gift, fakes a delivery or two, then pushes the present out with two servo arms while Jingle Bells plays in time with the motion. Faces and hands are found by the RDK's own BPU models, age and voice run on the CPU, and no image ever leaves the board.

## Links

- Repository: https://github.com/shebinjosejacob2014/Santa-Gift-Dispenser
- Demo video: https://www.youtube.com/watch?v=sglIk4zmvb4
- Creator/team: Coders Cafe
- Project write-up: [docs/Project-SantaGiftDispenser.md](docs/Project-SantaGiftDispenser.md)

License: [CC BY-NC-SA 4.0](LICENSE)

## Demo

- Demo video: https://www.youtube.com/watch?v=sglIk4zmvb4
- Source code: this repository

## Features

- **Age-aware welcome:** Santa estimates age from the face on the CPU and announces a flattering number. Under 16 means an instant gift.
- **Rock-paper-scissors with real hands:** open hand = paper, victory sign = scissors, any other raised hand = rock. Santa always counts "Rock... paper... scissors... GO!" so players know exactly when to throw.
- **Everybody wins:** a loss means a quick rematch, and the player always wins by the second round. An unreadable hand is ruled a win by "Christmas magic".
- **Never the same line twice:** a mix-and-match grammar builds every sentence, with no repeats among the last 50 lines. There are no fixed announcements.
- **Fake-outs:** "The hatch is opening..." The arm starts to move, then stops. "Oops, wrong button! Now for real!"
- **In sync with the music:** the gift line is spoken first, then the arms move while Jingle Bells plays, with clock-driven servo timing so a busy CPU never drags the motion.
- **Private and offline:** no images are stored or sent anywhere. A LAN-only web preview shows what Santa is reading, for debugging.

## Bill of Materials

### Hardware components

| Part | Qty | What it does |
| --- | --- | --- |
| D-Robotics RDK X5 | 1 | Runs vision (BPU), game logic, age, voice and servo PWM |
| RDK X5 power supply | 1 | USB-C, 5 V / 5 A |
| microSD card | 1 | RDK OS (Ubuntu 22.04) with TROS Humble |
| USB webcam | 1 | Santa's eyes (any UVC camera, 640x480) |
| MG90 servo, 180° | 2 | Arm 1 pushes the gift out; arm 2 kicks it into place and does the fake-outs |
| External servo supply | 1 | 5–6 V, at least 2 A, for the servos only |
| Speaker | 1 | Santa's voice and Jingle Bells, on the board audio output |
| Jumper wires | ~6 | Servo signals and common ground |
| Dispenser box with two arms | 1 | The mechanism from the original Arduino sketch |
| Small gifts | lots | Sweets or small wrapped presents that fit the chute |

![MG90S micro servo](assets/Servo.jpg)

*One of the two MG90S servos.*

### Software and services

- [TROS](https://d-robotics.github.io/rdk_doc/) Humble packages: `hobot_usb_cam`, `mono2d_body_detection`, `hand_lmk_detection`, `hand_gesture_detection`, and the websocket preview.
- [Piper TTS](https://github.com/rhasspy/piper) 1.2.0 with the `en_US-joe-medium` voice.
- OpenCV 4.11 with YuNet face detection and a Caffe age-estimation net.
- Python 3.10, NumPy and PyYAML. Everything runs offline after a one-time model download.

### Tools

- Screwdriver, hot glue, and a small box or 3D-printed housing for the mechanism.
- A laptop on the same network to SSH in and watch the preview.

## System Architecture

![System architecture](assets/architecture.svg)

Two systemd services split the work. `santa-vision.service` is the RDK's TROS pipeline: the USB camera feeds the multitask body/head/face/hand model, hands go on to the landmark model, and landmarks go on to the gesture model, all on the BPU. It publishes `/hobot_hand_gesture_detection` and `/image`. `santa.service` is the Python app. It turns those messages into people and hands, sends face crops to a separate age-estimation process, and runs the game state machine. It speaks through Piper and moves the servos, and it republishes the labelled view as `/santa_view` for the web preview on port 8000.

## The Brain: D-Robotics RDK X5

We wanted a board that could see, think, talk and drive motors at once, without a cloud, a co-processor or a microcontroller. The RDK X5 does all four.

![D-Robotics RDK X5 board](assets/RDK-X5.jpg)

| Spec | RDK X5 | What Santa uses it for |
| --- | --- | --- |
| AI accelerator | 10 TOPS BPU | Face, hand, landmark and gesture models, every frame |
| CPU | 8x Cortex-A55 @ 1.5 GHz | Game loop, age worker, Piper voice, servo timing |
| Memory | 4 GB (3 GB to Linux) | Vision pipeline, voice model and age model side by side |
| 40-pin header | Hardware PWM | Both servos, with no Arduino or servo HAT |
| Audio | Onboard ES8326 codec | Santa's voice and the music |
| USB | USB 3.0 host | The webcam |
| OS | Ubuntu 22.04 + TROS Humble | systemd services, ROS 2, Python |
| Network | Gigabit Ethernet / Wi-Fi | SSH and the debug preview only |

### 1. The 10 TOPS BPU: hands at camera speed

The stock TROS multitask model finds bodies, heads, faces and hands in one pass on the BPU, and two more BPU models turn each hand into 21 keypoints and a named gesture. The whole chain keeps up with the camera at about 16 frames per second without touching the CPU, which is what makes a live rock-paper-scissors read possible.

### 2. Eight Cortex-A55 cores: talking while watching

With vision on the BPU, the CPU is free for everything else: the game loop runs every 50 ms, a separate process estimates ages so the game never stalls, and Piper renders Santa's voice sentence by sentence in the background.

### 3. The 40-pin header: servos without an Arduino

Pins 32 and 33 are hardware PWM channels. We drive them through the Linux sysfs PWM interface at 50 Hz, so the original Arduino isn't needed at all. A udev rule lets the app write to them without root.

### 4. Onboard audio: no extra hardware

The board's ES8326 codec drives the speaker directly. PulseAudio mixes Santa's voice with the sound effects.

### 5. USB 3.0: any webcam will do

Santa's eyes are an ordinary UVC webcam on a USB port, read by `hobot_usb_cam`.

### 6. Ubuntu 22.04 + TROS: a real robot OS

ROS 2 topics glue the vision nodes together, systemd starts everything on boot, and the TROS websocket server gives us a debug preview for free.

## How We Built It

Santa came together over three days, in five chapters, most of them about things that didn't work the first time.

### Chapter 1: Teaching it to see

The first version ran its own pose and object detectors. Then we found the RDK ships ready-made hand models in TROS: body/face/hand detection, 21-point hand landmarks and gesture recognition, all on the BPU. We switched to the RDK models and told Santa to look only at faces and hands.

![USB camera module](assets/WebCam.jpg)

*Santa's eyes: a small USB camera module.*

The first surprise: the person targets didn't include a face box, so the age estimate never ran. Faces and hands turned out to arrive as separate targets, and we rebuilt `santa/ros_bridge.py` around that.

The second surprise took longer. The preview clearly showed "ThumbUp", but the game saw no hand at all. When we dumped the raw messages, the reason was simple: a thumbs-up held next to your face *hides the face*, and our code only accepted hands attached to a face. Santa now remembers faces for 2 seconds and reads every hand in view, face or no face.

### Chapter 2: Rock, paper... rock?

In testing, rock kept coming out as paper, and the other way round. Rather than guess, we built `tools/record_gestures.py`: Santa calls out "Rock!", "Paper!", "Scissors!", and the board saves only the hand boxes and 21 keypoints with the label. No images are stored.

The recording showed that the RDK's gesture model names paper (Palm) and scissors (Victory) almost perfectly, but has no fist gesture. So the rule became: trust the RDK for paper and scissors, and treat any other raised hand as rock, unless it's clearly a thumbs-up or another sign.

![RDK detector view with two Victory hands](assets/GestureDetection.jpg)

*The raw RDK detector view: body, face and hand boxes, hand keypoints, and both hands named "Victory", which Santa reads as scissors.*

| Throw | Read correctly |
| --- | --- |
| Paper | 116 / 116 |
| Scissors | 10 / 10 |
| Rock | 102 / 111 |

Last of all, a hand-position probe (`tools/probe_hand_rois.py`) showed that the detector found a hand held next to the face in only about 22% of frames, but a hand held out and away from the face in every frame. Santa now asks players to hold their hand out, away from their face.

### Chapter 3: Finding Santa's voice

Santa had to sound like Santa: warm, old, jolly, never grumpy. We auditioned several Piper voices (`tools/voice_audition.py`), slowed them down, deepened them and fought an echo we had added ourselves. In the end the clearest was `en_US-joe-medium` at a slightly slower pace (length scale 1.12), with a compression filter (`santa/santa_fx.py`) to make it loud and clear across a room.

![Pair of small desktop speakers](assets/Speaker.jpg)

Then there was the script. We didn't want fixed announcements, so every line is built from a grammar (`santa/grammar.yaml`) of interchangeable parts: greetings, age guesses, countdowns, verdicts, rematches. Early versions were chatty; the final script keeps every line short and festive ("A grown-up! Rock, paper, scissors!"), and Santa never says the same line twice in a row.

That caused one last problem. Every line was new, so Piper had to render it before Santa could speak, and under load a 6-second line took 4–5 seconds to render. Santa now splits lines into sentences, caches each sentence, and starts speaking as soon as the first one is ready while the rest render.

```bash
python3 tools/test_voice.py "Ho ho ho! Merry Christmas!"   # speak one line
python3 tools/demo_voice.py                                  # a sample of generated lines
```

### Chapter 4: Dancing to Jingle Bells

We wanted the gift to arrive *with* the music: Santa says the gift line, then the arms move while a procedurally generated Jingle Bells plays (`tools/make_sfx.py`). At first the arms lagged badly behind the music whenever the CPU was busy, because each servo step was timed with `sleep()` and every delay added up.

The fix was to drive the arms by the clock: each step goes to where the arm *should* be right now. A busy CPU makes the motion slightly coarser, but never slower.

| Phase | Length | What happens |
| --- | --- | --- |
| Gift line | ~2 s | "Here comes the gift..." |
| Arm 2 out and back | ~3.7 s | Kicks the gift into position (0° → 160° → 0°) |
| Pause | 0.5 s | Gift settles |
| Arm 1 out, hold, back | ~6.2 s | Pushes the gift out (180° → 20°, hold 3 s, → 180°) |

Then came a scary one: after stopping the service, arm 1 stayed extended. A sudden jump back to rest could stall, and the signal was being cut too soon. Now every sequence can be aborted cleanly, arms always sweep back to rest gradually, and shutdown waits for them to settle before turning the PWM off.

### Chapter 5: The night it all came together

With no screen, debugging was hard. We couldn't see what Santa saw. So we republish the camera view labelled with Santa's *own* reading (`/santa_view`), not the raw detector output, and serve it on the RDK's websocket preview. That made it obvious when a hand was seen but ignored.

The final run: a face walks up, Santa wakes, guesses the age, challenges the grown-up to rock-paper-scissors, loses gracefully after a few rounds, fakes the delivery ("Oops, wrong button!"), and dispenses the gift to Jingle Bells. Then it waits for the frame to clear and starts beckoning the next visitor.

```bash
cd ~/Santa/Code
python3 -m santa.main            # run Santa in the foreground (santa-vision must be running)
journalctl -u santa -f           # or watch the service log: states, every line said, hand reads
```

## Wiring

| Device | Device pin | RDK X5 header pin | Notes |
| --- | --- | --- | --- |
| Arm 1 servo | Signal (orange) | 32 | Hardware PWM, `pwmchip0` channel 0 |
| Arm 1 servo | V+ (red) | External 5–6 V supply | Never the RDK 5 V pin |
| Arm 1 servo | GND (brown) | Supply GND | |
| Arm 2 servo | Signal (orange) | 33 | Hardware PWM, `pwmchip0` channel 1 |
| Arm 2 servo | V+ (red) | External 5–6 V supply | |
| Arm 2 servo | GND (brown) | Supply GND | |
| Servo supply | GND | 30 or 34 (GND) | Common ground is required |
| USB webcam | USB | Any USB-A port | Appears as `/dev/video0` |
| Speaker | 3.5 mm | Board audio output | ES8326 codec |

Servo rest positions are 180° for arm 1 and 0° for arm 2. More detail is in [docs/WIRING.md](docs/WIRING.md).

## Assembly

**1. Lay out the parts.** The printed parts are the red box, the white base and snow-topped lid, the purple rails and gift chute, two gears, two sliding pushers and the Santa figure.

![Printed parts laid out on a table](assets/Parts.jpg)

**2. Fit the first servo to the rails.** The servo sits in the side of the rail frame, with its gear underneath.

![Rail frame with one servo and gear](assets/Rails.jpg)

**3. Add the pushers.** The two "arms" are the red tray and the purple block. Each has a toothed edge, so a servo gear slides it along the rails.

![Red tray and purple block on the rails](assets/Pushers.jpg)

**4. Add the gift chute.** The square chute sits over the rails and drops a gift into the path of the pushers. Arm 2 nudges the gift into position, and arm 1 pushes it out through the opening. Mount both servos so that their rest positions (arm 1 at 180°, arm 2 at 0°) keep the chute closed.

![Finished mechanism with the gift chute](assets/Mechanism.jpg)

**5. Screw on the base.** The white base plate is fixed to the red box from below.

![Screwing the base plate to the box](assets/BasePlate.jpg)

**6. Fit the electronics.** The RDK X5 stands on its side against the box wall, next to the mechanism. Keep the servo and USB wiring away from the moving pushers.

![Inside the box: gift chute, servo wiring and RDK X5](assets/Inside.jpg)

**7. Mount the camera.** The camera looks out through the small round hole at the front, beside the gift emblem. Place the box so the camera faces the visitors at about chest height. Good front lighting helps the hand detector.

![Camera behind the hole in the front panel](assets/CameraHole.jpg)

**8. Close the lid and load a gift.** Gifts go in through the square opening in the lid, straight into the chute.

![Gift loaded through the lid](assets/GiftChute.jpg)

**9. Add Santa and the speakers.** The Santa figure stands on the lid, and the speakers sit outside the box.

![Finished dispenser with speakers](assets/SantaSpeakers.jpg)

## Setup and Run

1. Flash the RDK OS (Ubuntu 22.04) with TROS Humble onto the microSD card and boot the RDK X5.
2. Wire the servos, webcam and speaker as described in [Wiring](#wiring).
3. Copy this repository to `~/Santa` on the board. All commands below run from its `Code` folder.
4. Download the face, age and voice models, and install the Python packages.
5. Copy the TROS BPU models into `ros/config`.
6. Generate the sound effects and check the servos.
7. Install the PWM udev rule and the two services.

```bash
cd ~/Santa/Code
./tools/fetch_models.sh
pip3 install --user -r requirements.txt piper-tts==1.2.0
mkdir -p ros/config && cp /opt/tros/humble/lib/{mono2d_body_detection,hand_lmk_detection,hand_gesture_detection}/config/* ros/config/
python3 tools/make_sfx.py && python3 tools/test_servos.py --dispense
```

The udev rule `/etc/udev/rules.d/99-santa-pwm.rules` gives the `gpio` group write access to the PWM sysfs files (see [docs/WIRING.md](docs/WIRING.md)).

### Start on boot

```bash
cd ~/Santa/Code
sudo cp deploy/santa-vision.service deploy/santa.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now santa-vision santa
journalctl -u santa -f
```

Open `http://<rdk-ip>:8000` on a laptop on the same network to see the debug preview.

## Code

```text
Santa/
├── Code/                      # everything that runs on the board
│   ├── santa/
│   │   ├── main.py            # app: wires vision, game, voice and servos together
│   │   ├── game.py            # game state machine
│   │   ├── games.py           # rock-paper-scissors rules
│   │   ├── hands.py           # hand shape rules on the 21 keypoints
│   │   ├── ros_vision.py      # ROS 2 subscriber, face memory, /santa_view preview
│   │   ├── ros_bridge.py      # perception messages -> people and hands
│   │   ├── servos.py          # hardware PWM dispenser
│   │   ├── speech.py          # mix-and-match line generator
│   │   ├── grammar.yaml       # everything Santa can say
│   │   ├── voice.py           # Piper TTS, sentence cache and playback
│   │   ├── santa_fx.py        # voice clarity filter
│   │   ├── config.py          # defaults (config.yaml overrides)
│   │   └── vision/            # age worker and shared types
│   ├── ros/                   # TROS launch file for the vision pipeline
│   ├── deploy/                # systemd services
│   ├── tools/                 # servo, voice and hand test tools
│   ├── tests/                 # unit tests (pytest)
│   ├── dispenser/             # original Arduino sketch
│   ├── assets/sfx/            # sound effects
│   ├── config.yaml            # settings you can change
│   ├── requirements.txt       # Python packages
│   ├── pytest.ini             # test settings
│   └── run.sh                 # start Santa by hand
├── assets/                    # photos and architecture diagram
├── docs/                      # wiring notes and project write-up
├── LICENSE
└── README.md
```

File paths and commands in this README are relative to the `Code` folder.

| File | Part | Run it alone |
| --- | --- | --- |
| `santa/main.py` | The whole app | `python3 -m santa.main` |
| `santa/servos.py` | Dispenser arms | `python3 tools/test_servos.py --dispense` |
| `santa/voice.py` | Santa's voice | `python3 tools/test_voice.py "Ho ho ho"` |
| `santa/speech.py` | Line generator | `python3 tools/demo_voice.py` |
| `santa/hands.py` | Hand reading | `python3 tools/probe_hands.py 20` |
| `ros/run_vision.sh` | Vision pipeline | `./ros/run_vision.sh` |
| `tools/probe_hand_rois.py` | Detector check with live preview | `python3 tools/probe_hand_rois.py 30` |
| `tools/record_gestures.py` | Labelled hand recording | `python3 tools/record_gestures.py` |
| `tests/` | Unit tests | `python3 -m pytest` |

The heart of the game, reading a rock-paper-scissors throw:

```python
def rps_throw(k, rdk_gesture=None):
    if rdk_gesture == "Palm":
        return "paper"
    if rdk_gesture == "Victory":
        return "scissors"
    if rdk_gesture:  # ThumbUp, Okay, 666 ... : a sign, not a throw
        return None
    if k is None:
        return None
    judged = classify(k, None)
    if judged in ("thumbs_up", "thumbs_down"):
        return None
    return judged if judged in ("paper", "scissors") else "rock"
```

And the clock-driven arm move that keeps the dispense in time with the music:

```python
duration = len(steps) * step_s
t0 = self.clock()
while True:
    self._check()
    frac = min((self.clock() - t0) / duration, 1.0) if duration > 0 else 1.0
    self._set(ch, steps[min(int(frac * (len(steps) - 1) + 0.5), len(steps) - 1)])
    if frac >= 1.0:
        return
    self.sleep(step_s)
```

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| No sound from the service, log shows `audio open error` | PulseAudio owns the speaker and the service can't reach it | Keep `Environment=XDG_RUNTIME_DIR=/run/user/1000` in `santa.service` |
| "Santa's camera is napping..." | `santa-vision` isn't running or the camera is unplugged | `sudo systemctl restart santa-vision`; check `/dev/video0` |
| Preview page is blank | Wrong URL, or Santa isn't running (it publishes the preview) | Open `http://<rdk-ip>:8000` (the root, not `/santa_view`) |
| Hand is rarely detected | Hand held next to the face or against bright back-light | Hold the hand out, away from the face; light the player from the front |
| Rock read as something else | A sign (thumbs-up, OK) is not a throw | Make a clear fist; Santa counts any other plain hand as rock |
| Short gap before Santa speaks | A new sentence is rendering for the first time | It plays instantly from the cache next time |
| Arm doesn't move | Wrong PWM channel, or no permission | Swap `arm1_pwm`/`arm2_pwm` in `config.yaml`; check the udev rule |
| Arm stays extended | Power cut mid-move | `python3 tools/test_servos.py --rest` |
| Servos jitter or the board resets | Servos powered from the RDK | Use a separate 5–6 V supply with a common ground |
| Kids treated as grown-ups | Age estimate is rough | Raise `game.kid_age` in `config.yaml` |

## Known Limitations

- **Age is a guess:** a single face crop gives a rough age, so some adults pass as kids. For a gift box, that's a feature.
- **Hand position matters:** the detector is reliable only with the hand held out, away from the face, and in front light.
- **One player at a time:** the game follows the nearest face, so crowds can confuse it.
- **Voice warm-up:** the first time a new sentence is used, it can start up to about 1 s late.
- **No gift counter:** Santa doesn't know when the chute is empty.

## What's Next

Santa is good at his job, but there's more he could do:

- **Voice replies:** "Santa, I want a rematch!" using an onboard speech-recognition model.
- **A gift counter:** a sensor in the chute and a "Santa's sleigh is empty" mode.
- **More games:** "Santa says" with gesture sequences, or guess-the-number with fingers.

Do you want to build your own? Wire two servos to an RDK X5, point a webcam at the door, and let Santa decide who's been nice.

Built with ❤ for Christmas.

## License

Copyright (c) 2026 Coders Cafe. This project is licensed under the [Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International License](LICENSE) (CC BY-NC-SA 4.0). You may share and adapt it for non-commercial purposes if you credit Coders Cafe and share your version under the same license.

The TROS models, the Piper voice, and the YuNet and age-net models keep their own upstream licenses.
