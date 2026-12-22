#!/usr/bin/env bash
# One-time download of offline models. Nothing is uploaded; runtime is fully offline.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p models voices
get() { [ -s "$2" ] || { echo "fetch $2"; curl -fL --retry 3 -o "$2.part" "$1" && mv "$2.part" "$2"; }; }
get https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx models/face_detection_yunet_2023mar.onnx
get https://raw.githubusercontent.com/smahesh29/Gender-and-Age-Detection/master/age_deploy.prototxt models/age_deploy.prototxt
get https://github.com/smahesh29/Gender-and-Age-Detection/raw/master/age_net.caffemodel models/age_net.caffemodel
V=https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/en/en_US/joe/medium
get "$V/en_US-joe-medium.onnx" voices/en_US-joe-medium.onnx
get "$V/en_US-joe-medium.onnx.json" voices/en_US-joe-medium.onnx.json
ls -l models voices
