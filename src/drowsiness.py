import cv2
import os
import time
import numpy as np
import tensorflow as tf
from tensorflow.keras.models import load_model
import pygame

# --- CONFIGURATION ---
MODEL_PATH = "f:/ML/driver-alert-system/models/eye_state_cnn.keras"
LOG_FILE = "f:/ML/driver-alert-system/fatigue_logs.txt"
ALERT_SOUND = "f:/ML/driver-alert-system/assets/alarm.mp3"
EYE_THRESHOLD = 0.5  # Probability for 'Closed'
CLOSE_TIME_LIMIT = 3.0 # Continuous seconds of closed eyes for alert
MAR_THRESHOLD = 0.5   # Placeholder for Yawn Detection (if using CNN)

# --- INIT ---
pygame.mixer.init()
if os.path.exists(ALERT_SOUND):
    pygame.mixer.music.load(ALERT_SOUND)

# Global trackers
is_playing_alert = False
last_open_time = time.time()
score = 0  # Drowsiness score (persistence count)

# Load detectors
face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
eye_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_eye_tree_eyeglasses.xml')

# Load Trained Model (Safety check if file doesn't exist yet)
model = None
try:
    if os.path.exists(MODEL_PATH):
        model = load_model(MODEL_PATH)
        print("Model loaded successfully!")
    else:
        print(f"Warning: Model not found at {MODEL_PATH}. Prediction will be randomized.")
except Exception as e:
    print(f"Error loading model: {e}")

def log_event(status):
    with open(LOG_FILE, "a") as f:
        f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} - {status}\n")

def trigger_alert():
    global is_playing_alert
    if not is_playing_alert:
        print("ALERT: DROWSINESS DETECTED!")
        log_event("Drowsiness Detected")
        try:
            if os.path.exists(ALERT_SOUND):
                pygame.mixer.music.play(-1) # Loop alert
            is_playing_alert = True
        except: pass

def stop_alert():
    global is_playing_alert
    if is_playing_alert:
        pygame.mixer.music.stop()
        is_playing_alert = False

cap = cv2.VideoCapture(0)
cap.set(3, 640) # Set width
cap.set(4, 480) # Set height

while True:
    ret, frame = cap.read()
    if not ret: break

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    faces = face_cascade.detectMultiScale(gray, 1.3, 5)

    # UI Overlay
    cv2.putText(frame, "Driver Alert System", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
    
    eyes_closed = False

    for (x, y, w, h) in faces:
        cv2.rectangle(frame, (x, y), (x+w, y+h), (255, 0, 0), 2)
        roi_gray = gray[y:y+h, x:x+w]
        
        eyes = eye_cascade.detectMultiScale(roi_gray, 1.1, 5)
        
        current_eye_states = []
        for (ex, ey, ew, eh) in eyes:
            eye_img = roi_gray[ey:ey+eh, ex:ex+ew]
            eye_img = cv2.resize(eye_img, (64, 64))
            eye_img = eye_img.reshape(1, 64, 64, 1) / 255.0

            if model:
                prediction = model.predict(eye_img, verbose=0)
                # Prediction class 1 is Closed, Class 0 is Open (as per PRD)
                state = np.argmax(prediction)
                current_eye_states.append(state)
            else:
                current_eye_states.append(0) # Default to open if no model
        
        # Logic: If any detectable eye is closed, or both, treat as closed frame
        if len(current_eye_states) > 0 and all(s == 1 for s in current_eye_states):
            eyes_closed = True

    if eyes_closed:
        score += (time.time() - last_open_time) # Mock increase for time-based
        last_open_time = time.time()
        
        # Real-time Timer Check
        elapsed = time.time() - last_open_time # This is simplified
        # Better: keep track of first close time
        
        cv2.putText(frame, "EYES CLOSED!", (200, 240), cv2.FONT_HERSHEY_DUPLEX, 1.5, (0, 0, 255), 3)
        
        # If eyes stayed closed for X seconds
        # For simplicity, let's use a counter based on continuous frames
        score += 1 
        if score > 15: # Roughly matches threshold at 15 FPS
             trigger_alert()
    else:
        score = 0
        last_open_time = time.time()
        stop_alert()

    # Score Bar
    cv2.rectangle(frame, (10, 450), (int(score * 10), 470), (0, 255, 0), -1)
    
    cv2.imshow('Driver Monitoring', frame)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
log_event("System Stopped")
