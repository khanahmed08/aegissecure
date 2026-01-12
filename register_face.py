# register_face.py
import cv2
import os

def capture_authorized_face():
    folder = "authorized_face"
    os.makedirs(folder, exist_ok=True)

    cam = cv2.VideoCapture(0)
    if not cam.isOpened():
        print("Cannot open webcam")
        return

    print("📸 Look straight at the camera. Capturing your face in 3 seconds...")
    cv2.waitKey(1000)
    print("3...")
    cv2.waitKey(1000)
    print("2...")
    cv2.waitKey(1000)
    print("1...")

    ret, frame = cam.read()
    if not ret:
        print("Failed to capture image.")
        return

    img_path = os.path.join(folder, "authorized_user.jpg")
    cv2.imwrite(img_path, frame)
    print(f"✅ Authorized face captured and saved at: {img_path}")

    cam.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    capture_authorized_face()
