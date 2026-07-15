# 🎮 Gesture Racer

Control browser racing games using hand gestures instead of a keyboard — built with Python, OpenCV, and MediaPipe hand tracking.

![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12-blue)
![License](https://img.shields.io/badge/License-MIT-green)

## ✨ Features

- **Steering** — tilt both hands like gripping a real steering wheel
- **Accelerate / Brake** — bring hands close together to accelerate, spread apart to brake
- **Live HUD** — on-screen steering wheel graphic and speedometer gauge
- **Smooth controls** — exponential smoothing + hysteresis to eliminate jittery input
- **Resilient tracking** — a short grace period means brief hand-tracking loss doesn't disrupt gameplay
- Works with any browser game that uses arrow keys (tested with Racing Limits on CrazyGames)

## 📋 Requirements

- Python 3.11 or 3.12 (MediaPipe does not yet support 3.13)
- A webcam

## 🚀 Setup

```bash
git clone https://github.com/YOUR_USERNAME/gesture-racer.git
cd gesture-racer
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

## ▶️ Usage

```bash
python steering_wheel.py
```

1. During the 5-second countdown, click on your browser racing game window.
2. Hold both hands up in frame like gripping a steering wheel.
3. Tilt hands left/right to steer.
4. Bring hands close together to accelerate, spread them apart to brake.
5. Press **ESC** anytime to quit.

## 📦 Download

Don't want to set up Python? Grab the ready-to-run Windows `.exe` from the [Releases page](../../releases).

## 🛠️ Building the .exe yourself

```bash
pip install pyinstaller
pyinstaller --onefile --name GestureRacer --collect-all mediapipe steering_wheel.py
```
The finished exe will be in the `dist/` folder.

## 🧰 Tech Stack

- **Python** — core logic
- **OpenCV** — webcam capture and HUD rendering
- **MediaPipe** — hand landmark detection
- **pynput** — simulating keyboard input

## ⚠️ Known Limitations

- Keyboard-simulated input is digital (fully on/off), not truly analog — steering feel is limited by this.
- Windows SmartScreen/Smart App Control may flag the unsigned `.exe`;do
