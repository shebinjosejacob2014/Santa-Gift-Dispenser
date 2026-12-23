#!/usr/bin/env bash
# RDK vision pipeline for Santa: USB cam -> mono2d body/face/hand (BPU) -> hand landmarks (BPU) -> gestures (BPU).
# Publishes /hobot_hand_gesture_detection (people, hands, gestures) and /image (JPEG).
source /opt/tros/humble/setup.bash
export CAM_TYPE=usb
cd "$(dirname "$0")"
# web preview (port 8000) shows /santa_view: Santa's own reading, published by the santa app
exec ros2 launch ./santa_vision.launch.py
