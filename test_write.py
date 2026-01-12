import cv2, os, numpy as np

os.makedirs("unauthorized_captures", exist_ok=True)
img = np.zeros((480, 640, 3), dtype=np.uint8)
path = "unauthorized_captures/test_write.jpg"

ok = cv2.imwrite(path, img)
print("cv2.imwrite returned:", ok, "; path:", path)
print("exists:", os.path.exists(path))
