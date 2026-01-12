# capture_auth_samples.py
"""
Fixed version - Preprocesses images same way as recognition
"""
import cv2, os, time
from pathlib import Path
import numpy as np

OUT_DIR = Path("authorized_face")
OUT_DIR.mkdir(exist_ok=True)
COUNT_TARGET = 30
WAIT_BETWEEN = 0.25

# Face detection for better samples
HAAR_PATH = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
face_cascade = cv2.CascadeClassifier(HAAR_PATH)

def preprocess_face(img_bgr):
    """Same preprocessing as in main recognition"""
    if img_bgr.ndim == 3:
        gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    else:
        gray = img_bgr
    # Histogram equalization for better consistency
    gray = cv2.equalizeHist(gray)
    return gray

print("=" * 60)
print("AUTHORIZED FACE SAMPLE CAPTURE")
print("=" * 60)
print("Instructions:")
print("  - Look directly at camera")
print("  - Slowly turn head left/right")
print("  - Move slightly closer/farther")
print("  - Try different expressions")
print("  - Press 'q' to quit early")
print("=" * 60)

cap = cv2.VideoCapture(0)
if not cap.isOpened():
    print("ERROR: Cannot open webcam.")
    raise SystemExit(1)

captured = 0
start = time.time()
faces_detected = 0

while captured < COUNT_TARGET:
    ret, frame = cap.read()
    if not ret:
        print("Camera read failed.")
        break
    
    display = frame.copy()
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    
    # Detect faces to ensure quality samples
    faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(50, 50))
    
    if len(faces) > 0:
        faces_detected += 1
        for (x, y, w, h) in faces:
            cv2.rectangle(display, (x, y), (x+w, y+h), (0, 255, 0), 2)
    else:
        cv2.putText(display, "NO FACE DETECTED - Position yourself!", 
                    (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
    
    cv2.putText(display, f"Samples: {captured}/{COUNT_TARGET}", 
                (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
    cv2.imshow("Capture Authorized Samples", display)
    
    k = cv2.waitKey(1) & 0xFF
    if k == ord('q'):
        break
    
    # Only capture if face detected and enough time passed
    if len(faces) > 0 and time.time() - start >= WAIT_BETWEEN:
        # Save PREPROCESSED version
        processed = preprocess_face(frame)
        fname = OUT_DIR / f"auth_{int(time.time())}_{captured}.jpg"
        cv2.imwrite(str(fname), processed)
        captured += 1
        start = time.time()
        print(f"✓ Captured sample {captured}/{COUNT_TARGET}")

cap.release()
cv2.destroyAllWindows()

print("=" * 60)
print(f"✅ DONE! Saved {captured} preprocessed samples to {OUT_DIR}")
print(f"   Faces detected in {faces_detected} frames")
print("=" * 60)
