import os
import time
from datetime import datetime
import pygame

# Initialize sound system
pygame.mixer.init()

def setup_directories(base_path):
    """Ensures all required project folders exist."""
    folders = ['data/train/open', 'data/train/closed', 'data/train/yawn', 
               'data/train/no_yawn', 'models', 'assets']
    for folder in folders:
        path = os.path.join(base_path, folder)
        if not os.path.exists(path):
            os.makedirs(path)
            print(f"Created: {path}")

def log_fatigue_event(event_type, duration=None, log_file="f:/ML/driver-alert-system/fatigue_logs.txt"):
    """Logs a drowsiness/yawn event with timestamp."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    entry = f"[{timestamp}] EVENT: {event_type}"
    if duration:
        entry += f" | DURATION: {duration:.2f}s"
    
    with open(log_file, "a") as f:
        f.write(entry + "\n")
    print(entry)

def play_alarm(sound_file="f:/ML/driver-alert-system/assets/alarm.mp3"):
    """Plays a continuous alarm sound."""
    if not os.path.exists(sound_file):
        print(f"Warning: Alarm sound not found at {sound_file}")
        return
    
    if not pygame.mixer.music.get_busy():
        pygame.mixer.music.load(sound_file)
        pygame.mixer.music.play(-1) # Loop indefinitely

def stop_alarm():
    """Stops the alarm sound."""
    if pygame.mixer.music.get_busy():
        pygame.mixer.music.stop()
