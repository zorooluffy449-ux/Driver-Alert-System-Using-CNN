import os
import cv2
import time
import numpy as np
# TensorFlow moved inside load_models for faster startup
from flask import Flask, render_template, Response, jsonify, send_from_directory, request
import threading
import pygame
import pyttsx3
import csv
import smtplib
import ssl
from email.message import EmailMessage
from datetime import datetime
from typing import Optional, List, Any
import json
import urllib.request

app = Flask(__name__)

# --- CONFIG & PATHS ---
BASE_DIR = "f:/ML/driver-alert-system"
EYE_MODEL_PATH = os.path.join(BASE_DIR, "models/eye_state_cnn.keras")
YAWN_MODEL_PATH = os.path.join(BASE_DIR, "models/yawn_cnn.keras")
ALERT_SOUND = os.path.join(BASE_DIR, "assets/alarm.mp3")
SNAPSHOT_DIR = os.path.join(BASE_DIR, "static/snapshots")
LOG_FILE = os.path.join(BASE_DIR, "logs/fatigue_analytics.csv")

# 📧 EMERGENCY CONFIG (USER SHOULD UPDATE THESE)
SENDER_NAME = "CAR SAFETY" # Nickname or Real Name
SENDER_EMAIL = "luffyzoroo449@gmail.com"
SENDER_PASSWORD = "lditbsethbqrksud"  # 🗝️ Verified App Password
EMERGENCY_CONTACT = "nishumps449@gmail.com"

# 🔊 Optimized TTS Engine (Thread-Safe)
tts_queue = []
tts_lock = threading.Lock()

def tts_worker():
    engine = pyttsx3.init()
    engine.setProperty('rate', 160)
    while True:
        text = None
        with tts_lock:
            if tts_queue:
                text = tts_queue.pop() # latest
                tts_queue.clear()
        
        if text:
            try:
                engine.say(text)
                engine.runAndWait()
            except: 
                try: engine = pyttsx3.init()
                except: pass
        time.sleep(0.01)

threading.Thread(target=tts_worker, daemon=True).start()

def speak_local(text):
    """ Adds a message to the vocal queue with cross-thread locking """
    with tts_lock:
        tts_queue.append(text)

def get_live_location():
    """ Tries to get live location via IP if internet is available """
    try:
        # 🛰️ Added 5s timeout to prevent hanging the alert thread
        with urllib.request.urlopen("http://ip-api.com/json/", timeout=5) as response:
            data = json.load(response)
            if data['status'] == 'success':
                return f"{data['lat']}, {data['lon']} ({data['city']}, {data['country']})"
    except: pass
    return "12.9716° N, 77.5946° E (Default Mock)"

def send_emergency_email(reason="Unresponsive", snapshot_path=None):
    """ Sends an HTML emergency email with embedded live location and snapshot """
    if SENDER_EMAIL == "your-app-email@gmail.com" or SENDER_PASSWORD == "your-app-password": 
        print("⚠️ [SKIP] EMERGENCY EMAIL: NOT CONFIGURED. Please set SENDER_EMAIL and SENDER_PASSWORD in app.py.")
        return "NOT_CONFIGURED"
    
    msg = EmailMessage()
    subject = f"🚨 {reason.upper()} ALERT: {SENDER_NAME} needs help!"
    msg['Subject'] = subject
    msg['From'] = SENDER_EMAIL
    msg['To'] = EMERGENCY_CONTACT
    
    live_loc = get_live_location()
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    # ✅ FIX: Use a clean, unique CID without file-extension splitting bugs
    cid = f"snapshot_{datetime.now().strftime('%H%M%S')}"

    # Save to state for Dashboard
    state.last_email_time = datetime.now().strftime("%I:%M %p")
    state.last_email_reason = reason

    # HTML Body with Embedded Image
    html_body = f"""
    <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333; background-color: #f9f9f9; padding: 20px;">
            <div style="max-width: 600px; margin: auto; border: 1px solid #ddd; padding: 25px; border-radius: 12px; background-color: #ffffff;">
                <h2 style="color: #d93025; text-align: center; border-bottom: 2px solid #fecaca; padding-bottom: 15px;">🚨 EMERGENCY DRIVER ALERT</h2>
                <p>Hello <b>{state.emergency_name}</b>,</p>
                <div style="background: #fff5f5; border-left: 5px solid #d93025; padding: 15px; margin: 20px 0; border-radius: 4px;">
                    <p style="margin: 8px 0;"><b>Alert Reason:</b> <span style="color: #d93025; font-weight: bold;">{reason}</span></p>
                    <p style="margin: 8px 0;"><b>Driver Name:</b> {SENDER_NAME}</p>
                    <p style="margin: 8px 0;"><b>Live Location:</b> {live_loc}</p>
                    <p style="margin: 8px 0;"><b>Google Maps:</b> <a href="https://www.google.com/maps/search/?api=1&query={live_loc.split(' (')[0]}" style="color: #1a73e8; font-weight: bold;">View Driver's Position</a></p>
                    <p style="margin: 8px 0;"><b>Time of Incident:</b> {timestamp}</p>
                </div>
                {f'<p><b>Snapshot of Incident:</b></p><img src="cid:{cid}" style="width:100%; border-radius:10px; border:2px solid #eee;">' if snapshot_path else "<p style='color:#888;font-size:0.9rem;'>No snapshot available.</p>"}
                <div style="margin-top: 30px; padding: 15px; background: #f8fafc; border-radius: 8px; text-align: center; font-size: 0.9rem; color: #475569;">
                    <b>ACTION REQUIRED:</b> Please check on the driver immediately.
                </div>
            </div>
        </body>
    </html>
    """
    msg.set_content(html_body, subtype='html')

    # ✅ FIX: Attach snapshot as a proper MIME related part with matching CID
    if snapshot_path:
        full_path = os.path.join(SNAPSHOT_DIR, snapshot_path)
        if os.path.exists(full_path):
            try:
                with open(full_path, 'rb') as img:
                    img_data = img.read()
                    # cid must be wrapped in <> inside add_related for correct embedding
                    msg.add_related(img_data, maintype='image', subtype='jpeg', cid=f'<{cid}>')
                print(f"📎 Snapshot attached: {snapshot_path}")
            except Exception as e:
                print(f"❌ Snapshot Error: {e}")
        else:
            print(f"⚠️ Snapshot file not found: {full_path}")

    try:
        # 🧪 DIAGNOSTIC LOG: 1. Start Attempt
        with state.lock:
            state.last_email_status = "CONNECTING..."
            state.history.insert(0, {"time": datetime.now().strftime("%H:%M:%S"), "event": f"📡 EMAIL: Connecting to Server...", "snap": None})

        print(f"📧 Sending {reason} email from {SENDER_EMAIL} for {SENDER_NAME}...")
        
        sent = False
        last_err = None
        
        # 🔄 Try SSL on port 465 first, then STARTTLS on 587 as fallback
        for attempt, (use_ssl, port) in enumerate([(True, 465), (False, 587)], 1):
            try:
                context = ssl.create_default_context()
                if use_ssl:
                    server_ctx = smtplib.SMTP_SSL("smtp.gmail.com", port, context=context, timeout=10)
                else:
                    server_ctx = smtplib.SMTP("smtp.gmail.com", port, timeout=10)
                
                with server_ctx as server:
                    with state.lock:
                        state.history.insert(0, {"time": datetime.now().strftime("%H:%M:%S"), "event": f"🔑 EMAIL: Auth attempt {attempt} (port {port})...", "snap": None})
                    
                    if not use_ssl:
                        server.starttls(context=context)
                    
                    server.login(SENDER_EMAIL, SENDER_PASSWORD)
                    
                    with state.lock:
                        state.history.insert(0, {"time": datetime.now().strftime("%H:%M:%S"), "event": f"📤 EMAIL: Sending via port {port}...", "snap": None})
                    
                    server.send_message(msg)
                    sent = True
                    break  # ✅ Success — stop trying
            except smtplib.SMTPAuthenticationError:
                raise  # Re-raise auth errors (wrong password)
            except (TimeoutError, ConnectionRefusedError, OSError) as ce:
                last_err = ce
                with state.lock:
                    state.history.insert(0, {"time": datetime.now().strftime("%H:%M:%S"), "event": f"⚠️ Port {port} blocked, trying next...", "snap": None})
                continue  # try the next port
        
        if not sent:
            raise last_err or Exception("All SMTP ports are unreachable. Check your network firewall.")

        print(f"✅ Emergency Email Sent SUCCESSFULLY!")
        
        with state.lock:
            state.last_email_status = "SENT"
            state.last_email_time = datetime.now().strftime("%I:%M %p")
            state.last_email_reason = reason
            state.history.insert(0, {"time": datetime.now().strftime("%H:%M:%S"), "event": f"✅ EMAIL: Sent Successfully! Reason: {reason}", "snap": snapshot_path})
        return True
    
    except smtplib.SMTPAuthenticationError:
        error_msg = "Auth Failed: Check Gmail App Password"
        print(f"❌ AUTH ERROR: Wrong App Password for {SENDER_EMAIL}")
        with state.lock:
            state.last_email_status = "FAIL: AUTH"
            state.history.insert(0, {"time": datetime.now().strftime("%H:%M:%S"), "event": "❌ EMAIL FAIL: Wrong App Password. Check gmail App Password.", "snap": None})
        return error_msg
    except (TimeoutError, ConnectionRefusedError, OSError) as e:
        error_msg = str(e)
        print(f"❌ NETWORK ERROR: SMTP ports blocked by your network/firewall. {error_msg}")
        with state.lock:
            state.last_email_status = "FAIL: NETWORK"
            state.history.insert(0, {"time": datetime.now().strftime("%H:%M:%S"), "event": "❌ EMAIL FAIL: Network blocked SMTP. Try mobile hotspot!", "snap": None})
        # 📝 Save failed alert to local file as fallback
        try:
            with open(os.path.join(BASE_DIR, "logs/pending_alerts.txt"), "a") as fa:
                fa.write(f"[{datetime.now()}] UNSENT EMERGENCY: {reason} | Contact: {EMERGENCY_CONTACT}\n")
        except: pass
        return f"NETWORK_BLOCKED: {error_msg}"
    except Exception as e:
        error_msg = str(e)
        print(f"❌ DETAILED EMAIL ERROR: {type(e).__name__}: {error_msg}")
        with state.lock:
            state.last_email_status = "FAILED"
            state.last_email_reason = error_msg[:30]
            state.history.insert(0, {"time": datetime.now().strftime("%H:%M:%S"), "event": f"❌ EMAIL FAIL: {error_msg[:40]}", "snap": None})
        return f"ERROR: {error_msg}"

# Initialize Analytics & Snapshots
if not os.path.exists(SNAPSHOT_DIR):
    os.makedirs(SNAPSHOT_DIR, exist_ok=True)
if not os.path.exists(LOG_FILE):
    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
    with open(LOG_FILE, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(["Timestamp", "FatigueLevel", "Event", "FocusStatus"])

# Load Models
eye_model = None
yawn_model = None
model_status = {"eye": "Not Found", "yawn": "Not Found"}

def load_models():
    global eye_model, yawn_model
    if os.path.exists(EYE_MODEL_PATH) or os.path.exists(YAWN_MODEL_PATH):
        print("⏳ Loading AI Models (TensorFlow)... This may take a few seconds.")
        try:
            import tensorflow as tf
            from tensorflow.keras.models import load_model
            
            if os.path.exists(EYE_MODEL_PATH):
                eye_model = load_model(EYE_MODEL_PATH)
                model_status["eye"] = "Active"
            if os.path.exists(YAWN_MODEL_PATH):
                yawn_model = load_model(YAWN_MODEL_PATH)
                model_status["yawn"] = "Active"
            print("✅ Models Loaded Successfully.")
        except Exception as e:
            print(f"⚠️ Model Load Warning: {e}")

load_models()

# Global State
class GlobalState:
    def __init__(self):
        self.score: int = 0
        self.closed_start_time: Optional[float] = None
        self.closed_seconds: float = 0.0
        self.level: int = 0 
        self.status: str = "ACTIVE"
        self.focus_status: str = "FOCUSED"
        self.is_drowsy: bool = False
        self.seven_sec_active: bool = False 
        self.three_five_active: bool = False 
        self.distracted_alert_active: bool = False
        self.emergency_sleep_sent: bool = False # Separate flag
        self.emergency_distract_sent: bool = False # Separate flag
        self.emergency_name: str = "Family Member"
        self.distracted_start_time: Optional[float] = None
        self.distracted_seconds: float = 0.0
        self.alert_count: int = 0
        self.driver_score: int = 100
        self.history: List[dict] = []
        self.lock = threading.RLock() # 🔒 Re-entrant lock to prevent deadlocks
        self.last_email_time: Optional[str] = None 
        self.last_email_reason: Optional[str] = None 
        self.last_email_status: str = "READY" # NEW: Status (READY, SENT, FAILED)
        self.night_mode: bool = True  # 🌙 Night mode toggle (server-side)
        self.last_vocal_time: float = 0.0 # Timer to space out voice alerts
        
        # 🤖 System Status Monitor
        print("\n🛡️ DRIVER SAFETY SYSTEM: ARMED & ACTIVE")
        print("📧 AUTO-MAIL: READY (Sleep 10s | Distract 8s)")
        print("🔊 VOCAL ALERTS: ENABLED\n")

state = GlobalState()

# Detectors
face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
eye_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_eye.xml')

pygame.mixer.init()
pygame.mixer.music.set_volume(1.0) # Max Volume

def log_event(level, event, focus, snap=None):
    """ Centralized logging for CSV, Console and Dashboard History """
    timestamp_full = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    timestamp_short = datetime.now().strftime("%H:%M:%S")
    
    # 1. Update CSV Log
    try:
        with open(LOG_FILE, 'a', newline='') as f:
            csv.writer(f).writerow([timestamp_full, level, event, focus, "12.97, 77.59"])
    except: pass

    # 2. Update UI History
    with state.lock:
        state.history.insert(0, {
            "time": timestamp_short,
            "event": event,
            "snap": snap
        })
        # Keep history manageable
        if len(state.history) > 30:
            state.history.pop()

def play_alert(is_critical=False):
    """ Continuous alarm loop with fallback buzzer if MP3 is missing """
    with state.lock:
        nm_active = state.is_drowsy or state.distracted_alert_active
    
    if os.path.exists(ALERT_SOUND):
        if not pygame.mixer.music.get_busy():
            try:
                pygame.mixer.music.load(ALERT_SOUND)
                pygame.mixer.music.set_volume(1.0 if is_critical else 0.7)
                pygame.mixer.music.play(-1)
            except: pass
    else:
        # 🔊 FALLBACK: High-pitch buzzer if file is missing
        if not pygame.mixer.get_busy():
            try:
                sample_rate = 44100
                duration = 1.0 # 1 second beep
                freq = 800 if is_critical else 600
                t = np.linspace(0, duration, int(sample_rate * duration), False)
                wave = (np.sin(2 * np.pi * freq * t) * 32767).astype(np.int16)
                stereo_wave = np.column_stack((wave, wave))
                sound = pygame.sndarray.make_sound(stereo_wave)
                sound.play(-1) # Loop buzzer
            except: pass

def stop_alert():
    if pygame.mixer.music.get_busy():
        pygame.mixer.music.stop()
    pygame.mixer.stop() # Stops all generated sound loops

def capture_snapshot(frame, label):
    timestamp = datetime.now().strftime("%H-%M-%S")
    filename = f"{label}_{timestamp}.jpg"
    cv2.imwrite(os.path.join(SNAPSHOT_DIR, filename), frame)
    return filename

def gen_frames():
    # 📸 HIGH-SPEED WINDOWS CAMERA SCAN (Using DirectShow)
    cap = None
    for i in range(5): # Try first 5 indices
        print(f"🔍 Testing Camera Index {i}...")
        # cv2.CAP_DSHOW is much faster on Windows
        test_cap = cv2.VideoCapture(i, cv2.CAP_DSHOW)
        if test_cap.isOpened():
            success, _ = test_cap.read()
            if success:
                print(f"✅ CAMERA FOUND: Index {i} is Active!")
                cap = test_cap
                break
            else:
                print(f"⚠️ Index {i} Found but BUSY (locked by another app).")
                test_cap.release()
        else:
            test_cap.release()
        
    if cap is None:
        print("❌ FATAL: CAMERA NOT FOUND. Please ensure it's plugged in and NOT being used by Chrome/Zoom/Discord.")
        return # Exit generator

    focus_lost_frames = 0
    eyes_missing_frames = 0
    safe_persistence = 0 # Buffer to prevent flicker-reset of sleep timer
    _last_timer_print = -1 # Track last printed timer value

    while True:
        try:
            drowsy_frame = False # ✅ Pre-set to False to avoid scope errors
            success, frame = cap.read()
            if not success:
                print("⚠️ Camera read failed.")
                break
            
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

            # 🌙 Night mode: read from server-side state (togglable via UI)
            with state.lock:
                nm = state.night_mode

            if nm:
                # Apply CLAHE for much better contrast in low light
                clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
                gray = clahe.apply(gray)
                frame_enhanced = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
            else:
                frame_enhanced = frame.copy()

            # ✅ FIX: Looser scaleFactor (1.1) & lower minNeighbors (4) for better face detection
            faces = face_cascade.detectMultiScale(
                gray,
                scaleFactor=1.1,
                minNeighbors=4,
                minSize=(60, 60),
                flags=cv2.CASCADE_SCALE_IMAGE
            )
            drowsy_frame = False
            head_tilt = False

            if len(faces) == 0:
                focus_lost_frames += 1
            else:
                focus_lost_frames = 0
                # Pick the largest face (most likely the driver)
                faces = sorted(list(faces), key=lambda f: int(f[2])*int(f[3]), reverse=True)[:1]
                for (x, y, w, h) in faces:
                    cv2.rectangle(frame_enhanced, (x, y), (x+w, y+h), (88, 166, 255), 2)
                    roi_gray = gray[y:y+h, x:x+w]
                    if w > h * 1.3 or h > w * 1.3: head_tilt = True

                    # Look in the upper half of face for eyes
                    roi_top = roi_gray[int(h*0.08):int(h*0.55), :]
                    eyes = eye_cascade.detectMultiScale(
                        roi_top,
                        scaleFactor=1.1,
                        minNeighbors=5,  # Back to 5: avoids false eye detections
                        minSize=(22, 22)
                    )
                    
                    if len(eyes) > 0:
                        eyes_missing_frames = 0 # Reset missing counter
                        closed_eyes = 0
                        valid_eyes = 0
                        for (ex, ey, ew, eh) in eyes[:2]:  # Focus on top 2 detected regions
                            cv2.rectangle(frame_enhanced, (x+ex, y+ey+int(h*0.1)), (x+ex+ew, y+ey+eh+int(h*0.1)), (255, 123, 114), 2)
                            eye_img = roi_top[ey:ey+eh, ex:ex+ew]
                            if eye_img.size == 0: continue
                            valid_eyes += 1
                            
                            if eye_model:
                                try:
                                    img = cv2.resize(eye_img, (64, 64)).reshape(1, 64, 64, 1) / 255.0
                                    prediction = np.argmax(eye_model.predict(img, verbose=0))
                                    if prediction == 1: closed_eyes += 1
                                except: pass
                            else:
                                # Brightness 60: open eyes are brighter, closed are darker
                                # 60 is a safe middle ground to avoid false positives
                                if np.mean(eye_img) < 60:
                                    closed_eyes += 1

                        # Need BOTH eyes closed (or 1 if only 1 found) - reduces false positives
                        if valid_eyes >= 2 and closed_eyes >= 2:
                            drowsy_frame = True
                        elif valid_eyes == 1 and closed_eyes == 1:
                            drowsy_frame = True  # Only 1 eye found and it's closed
                    else:
                        eyes_missing_frames += 1
                        # Only flag as drowsy if eyes are missing for 12+ frames (~0.6s)
                        # This avoids false positives from face angle changes
                        if eyes_missing_frames > 12:
                            drowsy_frame = True

                    # Print live timer every 2s for debugging
                    _cur_t = int(state.closed_seconds)
                    if _cur_t > 0 and _cur_t % 2 == 0 and _cur_t != _last_timer_print:
                        _last_timer_print = _cur_t
                        print(f"📌 SLEEP TIMER: {state.closed_seconds:.1f}s | drowsy={drowsy_frame} | email_sent={state.emergency_sleep_sent}")



            with state.lock:
                # 7-SECOND EYE CLOSURE TIMER
                # 7-SECOND EYE CLOSURE TIMER (with persistence buffer)
                if drowsy_frame:
                    safe_persistence = 0 # Active danger
                    if state.closed_start_time is None:
                        state.closed_start_time = time.time()
                    state.closed_seconds = time.time() - (state.closed_start_time or 0.0)
                else:
                    safe_persistence += 1
                    # Only reset the timer if we are safe for ~0.5s (10 frames)
                    if safe_persistence > 10:
                        state.closed_start_time = None
                        state.closed_seconds = 0.0
                        state.seven_sec_active = False
                        state.three_five_active = False 

                # FOCUS MONITORING
                if focus_lost_frames > 20: 
                    state.focus_status = "DISTRACTED"
                    if state.distracted_start_time is None:
                        state.distracted_start_time = time.time()
                    state.distracted_seconds = time.time() - (state.distracted_start_time or 0.0)
                else: 
                    state.focus_status = "FOCUSED"
                    state.distracted_start_time = None
                    state.distracted_seconds = 0.0
                    state.distracted_alert_active = False

                # SMART SCORING
                if drowsy_frame:
                    state.score += 4
                else:
                    state.score = max(0, state.score - 2)

                if state.score > 25: state.level = 3
                elif state.score > 15: state.level = 2
                elif state.score > 8: state.level = 1
                else: state.level = 0

                level_map = {0: "Fully Alert", 1: "Slightly Tired", 2: "Drowsy", 3: "CRITICAL"}
                state.status = level_map[state.level]

                # --- TRIGGER ALERTS (Priority Ordered) ---
                
                # 🆘 EMERGENCY ALERT: 7+ SECONDS SLEEP -> SENDS EMAIL
                if state.closed_seconds >= 7:
                    if (time.time() - state.last_vocal_time) > 2.0:
                        speak_local("EMERGENCY! DRIVER UNRESPONSIVE!")
                        state.last_vocal_time = time.time()
                    play_alert(is_critical=True)
                    if not state.emergency_sleep_sent:
                        snap = capture_snapshot(frame_enhanced, "emergency_sleep")
                        print(f"\n🚨 SLEEP EMAIL TRIGGER | Timer={state.closed_seconds:.1f}s | Snap={snap} | To={EMERGENCY_CONTACT}")
                        threading.Thread(target=send_emergency_email, args=("Driver Sleep Emergency", snap), daemon=True).start()
                        state.emergency_sleep_sent = True
                        log_event(3, "EMERGENCY NOTIFIED (SLEEP)", state.focus_status, snap=snap)
                    state.is_drowsy = True

                # ⚠️ 3.5-SECOND WARNING ALERT
                elif state.closed_seconds >= 3.5:
                    if (time.time() - state.last_vocal_time) > 2.5:
                        speak_local("EYES CLOSED! WAKE UP!")
                        state.last_vocal_time = time.time()
                    play_alert(is_critical=False)
                    if not getattr(state, 'three_five_active', False):
                        state.three_five_active = True
                        snap = capture_snapshot(frame_enhanced, "warning_sleep")
                        print(f"⚠️ WARNING: Eyes closed {state.closed_seconds:.1f}s | Snap={snap}")
                        log_event(2, "3.5-SEC WARNING", state.focus_status, snap=snap)
                    state.is_drowsy = True

                # 🆘 DISTRACTION EMERGENCY: 8 SECONDS -> SENDS EMAIL
                if state.distracted_seconds >= 8:
                    if (time.time() - state.last_vocal_time) > 2.0:
                        speak_local("EMERGENCY! FOCUS ON ROAD!")
                        state.last_vocal_time = time.time()
                    play_alert(is_critical=True)
                    if not state.emergency_distract_sent:
                        snap = capture_snapshot(frame_enhanced, "emergency_distraction")
                        print(f"\n🚨 DISTRACT EMAIL TRIGGER | Timer={state.distracted_seconds:.1f}s | Snap={snap} | To={EMERGENCY_CONTACT}")
                        threading.Thread(target=send_emergency_email, args=("Driver Distraction Emergency", snap), daemon=True).start()
                        state.emergency_distract_sent = True
                        log_event(3, "EMERGENCY NOTIFIED (DISTRACTION)", state.focus_status, snap=snap)

                # 👁️ DISTRACTION WARNING: 3 SECONDS
                elif state.distracted_seconds >= 3:
                    if (time.time() - state.last_vocal_time) > 2.5:
                        speak_local("EYES ON THE ROAD NOW!")
                        state.last_vocal_time = time.time()
                    play_alert(is_critical=False)
                    if not state.distracted_alert_active:
                        state.distracted_alert_active = True
                        state.alert_count += 1
                        snap = capture_snapshot(frame_enhanced, "distracted")
                        log_event(1, "DISTRACTED", state.focus_status, snap=snap)

                # ✅ RESET: safe_persistence > 10 means eyes genuinely open for ~0.5s
                if safe_persistence > 10 and state.distracted_seconds < 0.5:
                    if state.is_drowsy or state.distracted_alert_active or state.emergency_sleep_sent or state.emergency_distract_sent:
                        state.is_drowsy = False
                        state.distracted_alert_active = False
                        state.seven_sec_active = False
                        state.three_five_active = False
                        state.emergency_sleep_sent = False
                        state.emergency_distract_sent = False
                        state.last_vocal_time = 0
                        stop_alert()
                        print("✅ Alert cleared - driver is safe again")

                # UI OVERLAY
                color = (0, 0, 255) if (state.level == 3 or state.closed_seconds >= 7) else (0, 255, 255) if state.level >= 1 else (0, 255, 0)
                cv2.putText(frame_enhanced, f"SAFETY: {state.status}", (10, 30), cv2.FONT_HERSHEY_DUPLEX, 0.7, color, 2)
                cv2.putText(frame_enhanced, f"Timer: {int(state.closed_seconds)}/7s", (10, 60), cv2.FONT_HERSHEY_DUPLEX, 0.7, (255, 255, 255), 1)

            ret, buffer = cv2.imencode('.jpg', frame_enhanced)
            yield (b'--frame\r\nContent-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')
                   
        except Exception as e:
            print(f"Gen Frame Error: {e}")
            break
    cap.release()

@app.route('/favicon.ico')
def favicon():
    return send_from_directory(os.path.join(app.root_path, 'static'),
                               'favicon.ico', mimetype='image/vnd.microsoft.icon')

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/video_feed')
def video_feed():
    return Response(gen_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/status')
def get_status():
    with state.lock:
        return jsonify({
            "score": state.score,
            "level": state.level,
            "status": state.status,
            "focus": state.focus_status,
            "alert_count": state.alert_count,
            "driver_score": state.driver_score,
            "is_drowsy": state.is_drowsy,
            "history": state.history,
            "emergency_contact": EMERGENCY_CONTACT,
            "emergency_name": state.emergency_name,
            "last_email_time": state.last_email_time,
            "last_email_reason": state.last_email_reason,
            "last_email_status": state.last_email_status,
            "models": model_status,
        "night_mode": state.night_mode
        })

@app.route('/update_contact', methods=['POST'])
def update_contact():
    data = request.json
    with state.lock:
        global EMERGENCY_CONTACT
        EMERGENCY_CONTACT = data.get('email', EMERGENCY_CONTACT)
        state.emergency_name = data.get('name', state.emergency_name)
    return jsonify({"status": "success"})

@app.route('/toggle_night_mode', methods=['POST'])
def toggle_night_mode():
    """ Toggle night mode on/off from the UI """
    with state.lock:
        state.night_mode = not state.night_mode
        current = state.night_mode
    print(f"🌙 Night Mode: {'ON' if current else 'OFF'}")
    return jsonify({"night_mode": current})

@app.route('/reset_alerts')
def reset_alerts():
    """Manually reset all stuck alert flags - use between tests"""
    with state.lock:
        state.is_drowsy = False
        state.distracted_alert_active = False
        state.seven_sec_active = False
        state.three_five_active = False
        state.emergency_sleep_sent = False
        state.emergency_distract_sent = False
        state.closed_start_time = None
        state.closed_seconds = 0.0
        state.distracted_start_time = None
        state.distracted_seconds = 0.0
        state.last_vocal_time = 0
        state.history.insert(0, {"time": datetime.now().strftime("%H:%M:%S"), "event": "🔄 ALERTS RESET MANUALLY", "snap": None})
    stop_alert()
    print("🔄 All alert flags manually reset.")
    return jsonify({"status": "reset", "message": "All alert flags cleared. Ready for next test."})

@app.route('/test_email')
def test_email():
    """ 🧪 Manually triggers a diagnostic email to verify SMTP settings """
    with state.lock:
        name = state.emergency_name
        dest = EMERGENCY_CONTACT
        
    print(f"🧪 DIAGNOSTIC: Initiating test email to {dest}...")
    # Attempt to capture the live frame if available, else use None
    snap = "test_connection.jpg"
    try:
        # We don't have the live frame here easily, so we just send a placeholder or no snap
        pass
    except: pass
    
    threading.Thread(target=send_emergency_email, args=("System Configuration Test", None), daemon=True).start()
    return jsonify({
        "status": "success",
        "message": f"Test email queued for {name} ({dest}). Check the Diagnostic Log!"
    })

@app.route('/debug_email')
def debug_email():
    """Synchronous email debugger - visits each step and returns results in browser"""
    import socket
    steps = []
    snap_name = None
    snap_path = None

    def S(msg, ok=True):
        tag = "OK" if ok else "FAIL"
        entry = f"[{tag}] {msg}"
        steps.append(entry)
        print(f"{'✅' if ok else '❌'} [EMAIL_DEBUG] {msg}")

    # STEP 1: Find latest incident snapshot
    try:
        all_snaps = sorted(os.listdir(SNAPSHOT_DIR))
        emergency_snaps = [s for s in all_snaps if "emergency" in s]
        snap_name = (emergency_snaps[-1] if emergency_snaps else all_snaps[-1]) if all_snaps else None
        if snap_name:
            snap_path = os.path.join(SNAPSHOT_DIR, snap_name)
            S(f"Latest snapshot: {snap_name} | Size: {os.path.getsize(snap_path)} bytes | Path: {snap_path}")
        else:
            S("No snapshots found in " + SNAPSHOT_DIR, ok=False)
    except Exception as e:
        S(f"Snapshot error: {e}", ok=False)

    # STEP 2: Network connectivity to Gmail SMTP
    port_open = False
    for port in [465, 587]:
        try:
            s = socket.create_connection(("smtp.gmail.com", port), timeout=5)
            s.close()
            S(f"Network OK: smtp.gmail.com port {port} is reachable")
            port_open = True
            break
        except Exception as e:
            S(f"Port {port} BLOCKED: {type(e).__name__}: {e}", ok=False)

    if not port_open:
        return jsonify({
            "status": "NETWORK_BLOCKED",
            "fix": "Your Wi-Fi is blocking email ports 465 and 587. SWITCH TO MOBILE HOTSPOT.",
            "sender": SENDER_EMAIL,
            "recipient": EMERGENCY_CONTACT,
            "latest_snapshot": snap_name,
            "snapshot_path": snap_path,
            "steps": steps
        })

    # STEP 3: Build email with snapshot
    from email.message import EmailMessage
    msg = EmailMessage()
    msg['Subject'] = f"🚨 DEBUG EMAIL: Driver Alert System | Incident Evidence"
    msg['From'] = SENDER_EMAIL
    msg['To'] = EMERGENCY_CONTACT
    cid_tag = "incident_snap"
    html = f"""<html><body style='font-family:Arial,sans-serif;padding:20px;background:#f5f5f5'>
    <div style='background:#fff;border-radius:12px;padding:24px;max-width:600px;margin:auto;border:2px solid #d93025'>
    <h2 style='color:#d93025'>🚨 Driver Alert System — Email Debug Test</h2>
    <table style='width:100%;border-collapse:collapse'>
      <tr><td style='padding:8px;font-weight:bold'>Sender</td><td>{SENDER_EMAIL}</td></tr>
      <tr><td style='padding:8px;font-weight:bold'>Recipient</td><td>{EMERGENCY_CONTACT}</td></tr>
      <tr><td style='padding:8px;font-weight:bold'>Time</td><td>{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</td></tr>
      <tr><td style='padding:8px;font-weight:bold'>Snapshot</td><td>{snap_name or 'None captured yet'}</td></tr>
      <tr><td style='padding:8px;font-weight:bold'>Snapshot Path</td><td>{snap_path or 'N/A'}</td></tr>
    </table>
    <p style='color:#555;margin-top:16px'>This is a diagnostic test to verify email delivery.</p>
    {f'<img src="cid:{cid_tag}" style="width:100%;border-radius:8px;margin-top:12px;border:1px solid #ddd">' if snap_path else '<p style="color:#888">No snapshot attached (none captured yet).</p>'}
    </div></body></html>"""
    msg.set_content(html, subtype='html')

    if snap_path and os.path.exists(snap_path):
        with open(snap_path, 'rb') as img:
            img_data = img.read()
        msg.add_related(img_data, maintype='image', subtype='jpeg', cid=f'<{cid_tag}>')
        S(f"Snapshot attached: {snap_name} ({len(img_data)} bytes)")
    else:
        S("No snapshot to attach", ok=False)

    # STEP 4: Send
    try:
        context = ssl.create_default_context()
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=context, timeout=10) as server:
            S("Connected to smtp.gmail.com:465 via SSL")
            server.login(SENDER_EMAIL, SENDER_PASSWORD)
            S(f"Authenticated as: {SENDER_EMAIL}")
            server.send_message(msg)
            S(f"EMAIL SENT to {EMERGENCY_CONTACT} ✅")
        with state.lock:
            state.last_email_status = "SENT"
            state.last_email_time = datetime.now().strftime("%I:%M %p")
            state.last_email_reason = "Debug Test"
            state.history.insert(0, {"time": datetime.now().strftime("%H:%M:%S"), "event": "✅ DEBUG EMAIL SENT SUCCESSFULLY", "snap": snap_name})
        return jsonify({
            "status": "SUCCESS",
            "message": f"Email sent to {EMERGENCY_CONTACT}. Check inbox!",
            "snapshot_attached": snap_name,
            "snapshot_path": snap_path,
            "steps": steps
        })
    except smtplib.SMTPAuthenticationError as e:
        S(f"AUTH FAILED: {e}", ok=False)
        return jsonify({
            "status": "AUTH_FAILED",
            "fix": "Generate a new App Password at myaccount.google.com > Security > App Passwords",
            "sender_email": SENDER_EMAIL,
            "steps": steps
        })
    except Exception as e:
        S(f"Send failed: {type(e).__name__}: {e}", ok=False)
        return jsonify({"status": "ERROR", "error": str(e), "type": type(e).__name__, "steps": steps})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, threaded=True)
