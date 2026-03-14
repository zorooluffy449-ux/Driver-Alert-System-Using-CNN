# Driver Alert System Using CNN 🚗💤

This is a real-time deep learning application that detects driver drowsiness and triggers an alarm to prevent accidents.

## � Getting Started

### 1. Prerequisites
- Python 3.10+
- A working webcam 📷
- Install dependencies:
```bash
pip install -r requirements.txt
```

### 2. Dataset Collection (Phase 1)
Run the data capture script to build your own training set. 
- Press 'o' to save images with **Open Eyes**.
- Press 'c' to save images with **Closed Eyes**.
- Aim for at least **1000 images** per class for high accuracy.
```bash
python src/data_capture.py
```

### 3. Training the CNN (Phase 2)
Once you have enough images inside `data/train/`, train your model:
```python
# Open src/train_model.py and uncomment the last line
# Then run:
python src/train_model.py
```
This will save your model as `models/eye_state_cnn.keras`.

### 4. Running the Monitor (Phase 3)
Ensure you have an alarm sound file at `assets/alarm.mp3`, then launch:
```bash
python src/drowsiness.py
```

## 🛠 Features
- **CNN Eye Classification**: Real-time detection of open vs closed eyes.
- **Drowsiness Logic**: Alerts trigger after 3 seconds of continuous eye closure.
- **Event Logging**: All fatigue events are saved to `fatigue_logs.txt`.
- **Audio Alerts**: Integrated alarm system using `pygame`.

## 📜 Technology Stack
- **OpenCV**: Face and Eye detection.
- **Keras/TensorFlow**: Deep Learning model.
- **Pygame**: Audio management.
- **NumPy & Matplotlib**: Data handling and visualization.
