# simulate_unauth.py
# SAFE TEST: simulate an unauthorized detection by calling engage_lockdown()
import numpy as np
import cv2
from face_recognize_protect import engage_lockdown

# create a dummy frame (black image) to pass to engage_lockdown for snapshot/storage
frame = np.zeros((480, 640, 3), dtype=np.uint8)

print("Simulating unauthorized event now...")
engage_lockdown(frame)
print("Simulation completed. Check unauthorized_captures/, ai_guardian_vault/, and test_protected/")
