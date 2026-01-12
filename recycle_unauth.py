# recycle_unauth.py
import os
from send2trash import send2trash

folder = "unauthorized_captures"
if not os.path.isdir(folder):
    print("Folder not found:", folder)
else:
    files = [f for f in os.listdir(folder) if f.lower().endswith(".jpg")]
    if not files:
        print("No jpg files to move.")
    else:
        for fn in files:
            path = os.path.join(folder, fn)
            send2trash(path)
            print("Moved to Recycle Bin:", path)
