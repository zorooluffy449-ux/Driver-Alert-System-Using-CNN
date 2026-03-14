import cv2
import os
import time

# Create directories if they don't exist
DIRS = ["f:/ML/driver-alert-system/data/train/open", "f:/ML/driver-alert-system/data/train/closed"]
for d in DIRS:
    if not os.path.exists(d):
        os.makedirs(d)

# Load OpenCV's pre-trained face and eye detectors
face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
eye_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_eye.xml')

cap = cv2.VideoCapture(0)
print("Capturing Training Data...")
print("Press 'o' to save image as OPEN")
print("Press 'c' to save image as CLOSED")
print("Press 'q' to quit")

count_open = 0
count_closed = 0

while True:
    ret, frame = cap.read()
    if not ret:
        break

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    faces = face_cascade.detectMultiScale(gray, 1.3, 5)

    for (x, y, w, h) in faces:
        cv2.rectangle(frame, (x, y), (x+w, y+h), (255, 0, 0), 2)
        roi_gray = gray[y:y+h, x:x+w]
        roi_color = frame[y:y+h, x:x+w]
        
        # Eyes are usually in the upper half of the face
        eyes = eye_cascade.detectMultiScale(roi_gray, 1.1, 5)
        
        for (ex, ey, ew, eh) in eyes:
            cv2.rectangle(roi_color, (ex, ey), (ex+ew, ey+eh), (0, 255, 0), 2)
            eye_img = roi_gray[ey:ey+eh, ex:ex+ew]
            eye_img = cv2.resize(eye_img, (64, 64))

            key = cv2.waitKey(1) & 0xFF
            if key == ord('o'):
                cv2.imwrite(f"{DIRS[0]}/open_{int(time.time()*1000)}.jpg", eye_img)
                count_open += 1
                print(f"Captured OPEN: {count_open}")
            elif key == ord('c'):
                cv2.imwrite(f"{DIRS[1]}/closed_{int(time.time()*1000)}.jpg", eye_img)
                count_closed += 1
                print(f"Captured CLOSED: {count_closed}")
            elif key == ord('q'):
                cap.release()
                cv2.destroyAllWindows()
                exit()

    cv2.putText(frame, f"Open: {count_open} | Closed: {count_closed}", (10, 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
    cv2.imshow('Data Capture - Eyes', frame)
    
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
print(f"Final Counts - Open: {count_open}, Closed: {count_closed}")
