# reset_authorized_face.py
import cv2, os
from pathlib import Path

AUTHORIZED_DIR = "authorized_face"
AUTHORIZED_IMAGE = "authorized_user.jpg"
os.makedirs(AUTHORIZED_DIR, exist_ok=True)
save_path = os.path.join(AUTHORIZED_DIR, AUTHORIZED_IMAGE)

print("📸 Reset Authorized Face")
print("Instructions: position yourself looking at the camera. Press SPACE to capture the new authorized photo, or press Q to quit without saving.")

cap = cv2.VideoCapture(0)
if not cap.isOpened():
    print("❌ Cannot open webcam. Make sure camera is not used by another app and retry.")
    raise SystemExit(1)

while True:
    ret, frame = cap.read()
    if not ret:
        print("❌ Camera read failed.")
        break

    # show a small on-screen hint
    overlay = frame.copy()
    cv2.putText(overlay, "Press SPACE to capture, Q to quit", (10,30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255,255,255), 2)
    cv2.imshow("Reset Authorized Face", overlay)

    key = cv2.waitKey(1) & 0xFF
    if key == 32:  # SPACE
        # optional resize / crop could be done here
        cv2.imwrite(save_path, frame)
        print(f"✅ New authorized face saved at: {save_path}")
        break
    elif key == ord('q'):
        print("Aborted by user. No changes made.")
        break

cap.release()
cv2.destroyAllWindows()
