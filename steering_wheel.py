"""
FULL Gesture-Controlled Racing Game - WITH HUD
------------------------------------------------------------
STEERING: tilt both hands like a wheel (left/right).
SPEED:    distance between hands - CLOSE = accelerate, FAR = brake.

NEW: a rotating steering wheel graphic + a speedometer-style gauge
overlaid on the video, so you get real visual feedback of what the
game is "seeing" from your hands.

QUIT: press ESC at any time (works globally, even if the game
window is focused).
"""

import cv2
import mediapipe as mp
import math
import time
from pynput.keyboard import Controller, Key, Listener

keyboard = Controller()

mp_hands = mp.solutions.hands
mp_draw = mp.solutions.drawing_utils

hands = mp_hands.Hands(
    max_num_hands=2,
    model_complexity=0,
    min_detection_confidence=0.5,
    min_tracking_confidence=0.5
)

cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 360)
cap.set(cv2.CAP_PROP_FPS, 30)

DISPLAY_SCALE = 1.8

# ---- Steering settings ----
ENTER_TURN_DEGREES = 15
EXIT_TURN_DEGREES = 7
EMA_ALPHA = 0.35
WHEEL_VISUAL_CLAMP = 60   # clamp the wheel graphic's rotation for readability

# ---- Pedal settings (distance between wrists, fraction of frame width) ----
ACCEL_ENTER = 0.18
ACCEL_EXIT = 0.24
BRAKE_ENTER = 0.32
BRAKE_EXIT = 0.26

MAX_MISSING_FRAMES = 12

held_keys = {"steer": None, "pedal": None}
steer_state = "STRAIGHT"
pedal_state = "COAST"
smoothed_angle = 0.0
smoothed_distance = 0.25
missing_frames = 0
running = True


def press(category, new_key):
    if held_keys[category] == new_key:
        return
    if held_keys[category] is not None:
        keyboard.release(held_keys[category])
    if new_key is not None:
        keyboard.press(new_key)
    held_keys[category] = new_key


def get_wrist_point(hand_landmarks, frame_shape):
    h, w, _ = frame_shape
    wrist = hand_landmarks.landmark[mp_hands.HandLandmark.WRIST]
    return int(wrist.x * w), int(wrist.y * h)


def polar_point(center, radius, degrees):
    """Convert an angle (0=east, 90=north) into an (x,y) pixel point."""
    rad = math.radians(degrees)
    x = int(center[0] + radius * math.cos(rad))
    y = int(center[1] - radius * math.sin(rad))
    return (x, y)


def draw_steering_wheel(frame, center, radius, angle_degrees, state):
    """Draws a circular wheel graphic that rotates with your steering angle."""
    ring_color = (0, 255, 255) if state == "STRAIGHT" else (0, 165, 255)
    cv2.circle(frame, center, radius, ring_color, 4)
    cv2.circle(frame, center, 6, ring_color, -1)

    visual_angle = max(-WHEEL_VISUAL_CLAMP, min(WHEEL_VISUAL_CLAMP, angle_degrees))
    # top marker rotates opposite to screen-y convention, so negate for natural feel
    p1 = polar_point(center, radius, 90 + visual_angle)
    p2 = polar_point(center, radius, 270 + visual_angle)
    cv2.line(frame, p1, p2, ring_color, 4)

    p3 = polar_point(center, radius, visual_angle)
    p4 = polar_point(center, radius, 180 + visual_angle)
    cv2.line(frame, p3, p4, ring_color, 2)

    cv2.putText(frame, state, (center[0] - radius, center[1] + radius + 22),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, ring_color, 2)


def draw_speedometer(frame, center, radius, value, state):
    """
    Draws a semi-circle gauge from 150deg (full brake) to 30deg (full accel),
    with a needle at position 'value' (-1 = full brake, +1 = full accel).
    """
    # Background zones
    for start_deg, end_deg, color in [(150, 110, (0, 0, 200)),    # brake zone (red)
                                       (110, 70, (120, 120, 120)),  # coast zone (gray)
                                       (70, 30, (0, 200, 0))]:      # accel zone (green)
        pts = [polar_point(center, radius, d) for d in range(start_deg, end_deg - 1, -2)]
        for i in range(len(pts) - 1):
            cv2.line(frame, pts[i], pts[i + 1], color, 6)

    # Needle: value -1..1 maps to angle 150..30
    needle_angle = 90 - (value * 60)
    needle_tip = polar_point(center, radius - 8, needle_angle)
    needle_color = (0, 0, 255) if state == "BRAKE" else (0, 255, 0) if state == "ACCELERATE" else (200, 200, 200)
    cv2.line(frame, center, needle_tip, needle_color, 3)
    cv2.circle(frame, center, 6, needle_color, -1)

    cv2.putText(frame, state, (center[0] - 40, center[1] + 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, needle_color, 2)


def on_key_press(key):
    global running
    if key == Key.esc:
        running = False
        return False


listener = Listener(on_press=on_key_press)
listener.start()

print("Camera starting in 5 seconds...")
print("Quickly click on your BROWSER GAME WINDOW now, so it's active/focused!")
for i in range(5, 0, -1):
    print(i, "...")
    time.sleep(1)

print("Go! Tilt hands to steer. Bring hands close to accelerate, spread to brake.")
print("Press ESC anytime to quit.")

try:
    while running:
        ok, frame = cap.read()
        if not ok:
            break

        frame = cv2.flip(frame, 1)
        h, w, _ = frame.shape

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        rgb.flags.writeable = False
        results = hands.process(rgb)

        speed_value = 0.0  # -1 (full brake) to +1 (full accel), for the gauge needle

        if results.multi_hand_landmarks and len(results.multi_hand_landmarks) == 2:
            missing_frames = 0

            points = []
            for hand_landmarks in results.multi_hand_landmarks:
                mp_draw.draw_landmarks(frame, hand_landmarks, mp_hands.HAND_CONNECTIONS)
                points.append(get_wrist_point(hand_landmarks, frame.shape))

            (x1, y1), (x2, y2) = points
            if x1 > x2:
                (x1, y1), (x2, y2) = (x2, y2), (x1, y1)

            # --- Steering ---
            dx, dy = x2 - x1, y2 - y1
            raw_angle = math.degrees(math.atan2(dy, dx))
            smoothed_angle = EMA_ALPHA * raw_angle + (1 - EMA_ALPHA) * smoothed_angle

            if steer_state == "STRAIGHT":
                if smoothed_angle > ENTER_TURN_DEGREES:
                    steer_state = "RIGHT"
                elif smoothed_angle < -ENTER_TURN_DEGREES:
                    steer_state = "LEFT"
            elif steer_state == "RIGHT" and smoothed_angle < EXIT_TURN_DEGREES:
                steer_state = "STRAIGHT"
            elif steer_state == "LEFT" and smoothed_angle > -EXIT_TURN_DEGREES:
                steer_state = "STRAIGHT"

            press("steer", Key.right if steer_state == "RIGHT"
                  else Key.left if steer_state == "LEFT" else None)

            # --- Pedal (close = accelerate, far = brake) ---
            pixel_distance = math.hypot(dx, dy)
            raw_distance = pixel_distance / w
            smoothed_distance = EMA_ALPHA * raw_distance + (1 - EMA_ALPHA) * smoothed_distance

            if pedal_state == "COAST":
                if smoothed_distance < ACCEL_ENTER:
                    pedal_state = "ACCELERATE"
                elif smoothed_distance > BRAKE_ENTER:
                    pedal_state = "BRAKE"
            elif pedal_state == "ACCELERATE" and smoothed_distance > ACCEL_EXIT:
                pedal_state = "COAST"
            elif pedal_state == "BRAKE" and smoothed_distance < BRAKE_EXIT:
                pedal_state = "COAST"

            press("pedal", Key.up if pedal_state == "ACCELERATE"
                  else Key.down if pedal_state == "BRAKE" else None)

            # Continuous value for the gauge needle (smooth, not just 3 snapped states)
            mid = (ACCEL_ENTER + BRAKE_ENTER) / 2
            span = (BRAKE_ENTER - ACCEL_ENTER) / 2
            speed_value = max(-1.0, min(1.0, (mid - smoothed_distance) / span))

            cv2.line(frame, (x1, y1), (x2, y2), (0, 255, 0), 4)
            cv2.circle(frame, (x1, y1), 10, (255, 0, 0), -1)
            cv2.circle(frame, (x2, y2), 10, (255, 0, 0), -1)

        else:
            missing_frames += 1
            if missing_frames > MAX_MISSING_FRAMES:
                steer_state = "STRAIGHT"
                pedal_state = "COAST"
                press("steer", None)
                press("pedal", None)

        # ---- HUD ----
        draw_steering_wheel(frame, center=(70, 80), radius=55,
                             angle_degrees=smoothed_angle, state=steer_state)
        draw_speedometer(frame, center=(w - 80, 90), radius=55,
                          value=speed_value, state=pedal_state)
        cv2.putText(frame, "Press ESC to quit", (20, h - 15),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (200, 200, 200), 1)

        display_frame = cv2.resize(frame, None, fx=DISPLAY_SCALE, fy=DISPLAY_SCALE)
        cv2.imshow("Gesture Racing Control", display_frame)
        cv2.waitKey(1)

finally:
    listener.stop()
    press("steer", None)
    press("pedal", None)
    cap.release()
    cv2.destroyAllWindows()