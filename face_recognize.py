# aegissecure_flask.py
"""
AegisSecure - Flask Version with Improvements
- Works from phone (uses local IP)
- Process waits until button clicked
- Allow Full = Open real file only
- Allow Fake = Open fake file + 3 minute shutdown
- Shutdown = Immediate shutdown
- Better face recognition
"""

import cv2
import numpy as np
import os
import time
import smtplib
import subprocess
import socket
import threading
from flask import Flask, request
from threading import Thread
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from pathlib import Path
from datetime import datetime, timezone

# ======== CONFIG ========
AUTHORIZED_DIR = Path("authorized_face")
AUTHORIZED_IMAGE = "authorized_user.jpg"
UNAUTHORIZED_DIR = Path("unauthorized_captures")
HAAR_PATH = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"

# File paths
REAL_FILE = r"C:\Users\mr\OneDrive\Desktop\AegisSecure_Real"
FAKE_FILE = r"C:\Users\mr\OneDrive\Desktop\AegisSecure_fake"

LBPH_THRESHOLD = 80  # Increased for better recognition
MIN_FACE_AREA = 2000
AUTH_FRAMES_REQUIRED = 3
UNAUTH_FRAMES_REQUIRED = 2
LOCK_COOLDOWN = 30

AI_MAIL_USER = os.getenv("AI_MAIL_USER")
AI_MAIL_PASS = os.getenv("AI_MAIL_PASS")
SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587

UNAUTHORIZED_DIR.mkdir(exist_ok=True)
AUTHORIZED_DIR.mkdir(exist_ok=True)

_last_lock_ts = 0.0
action_event = threading.Event()
latest_action = None

# ======== UTILITIES ========
def log(msg):
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}")

def get_local_ip():
    """Get local IP for phone access"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"

# ======== FLASK SERVER ========
app = Flask(__name__)

@app.route("/action", methods=["GET"])
def action_route():
    global latest_action
    cmd = request.args.get("cmd")
    if cmd:
        latest_action = cmd
        action_event.set()  # Signal that action received
        log(f"[FLASK] Action received: {cmd}")
        return """
        <html><body style='font-family: Arial; text-align: center; padding: 50px;'>
        <h1 style='color: green;'>✅ Action Executed Successfully!</h1>
        <p style='font-size: 18px;'>Your action has been processed.</p>
        <p>You can close this window now.</p>
        </body></html>
        """
    return "<h3>Invalid command.</h3>"

def run_flask():
    # Disable Flask default logging
    import logging
    log_flask = logging.getLogger('werkzeug')
    log_flask.setLevel(logging.ERROR)
    
    app.run(host='0.0.0.0', port=5000, debug=False, use_reloader=False)

# ======== EMAIL ALERT ========
def send_alert_email(snapshot_path, server_ip):
    """Send alert email with clickable buttons using local IP"""
    try:
        link_full = f"http://{server_ip}:5000/action?cmd=allow_full"
        link_fake = f"http://{server_ip}:5000/action?cmd=allow_fake"
        link_shutdown = f"http://{server_ip}:5000/action?cmd=shutdown"

        msg = MIMEMultipart()
        msg["From"] = f"AegisSecure <{AI_MAIL_USER}>"
        msg["To"] = AI_MAIL_USER
        msg["Subject"] = "⚠️ AegisSecure Alert: Face Detected – Choose Action"

        body = f"""
        <html>
        <body style='font-family: Arial, sans-serif; background-color: #f4f4f4; padding: 20px;'>
            <div style='max-width: 600px; margin: 0 auto; background-color: white; padding: 30px; border-radius: 10px; box-shadow: 0 0 10px rgba(0,0,0,0.1);'>
                <h1 style='color: #d32f2f; text-align: center;'>⚠️ AegisSecure Alert</h1>
                <p style='font-size: 16px; color: #333;'>Face detected at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
                <p style='font-size: 14px; color: #666; font-weight: bold;'>⚡ System is WAITING for your action. Click a button below:</p>
                
                <div style='text-align: center; margin: 30px 0;'>
                    <a href="{link_full}" 
                       style='display: inline-block; background-color: #4CAF50; color: white; padding: 15px 30px; 
                              text-decoration: none; border-radius: 5px; margin: 10px; font-weight: bold; font-size: 16px;'>
                        ✅ ALLOW FULL ACCESS
                    </a>
                    <br/>
                    <a href="{link_fake}" 
                       style='display: inline-block; background-color: #FF9800; color: white; padding: 15px 30px; 
                              text-decoration: none; border-radius: 5px; margin: 10px; font-weight: bold; font-size: 16px;'>
                        🎭 ALLOW FAKE (3 min shutdown)
                    </a>
                    <br/>
                    <a href="{link_shutdown}" 
                       style='display: inline-block; background-color: #f44336; color: white; padding: 15px 30px; 
                              text-decoration: none; border-radius: 5px; margin: 10px; font-weight: bold; font-size: 16px;'>
                        🔴 SHUTDOWN NOW
                    </a>
                </div>
                
                <p style='font-size: 12px; color: #999; text-align: center; margin-top: 30px;'>
                    ⏳ AegisSecure is running and waiting for your decision...<br/>
                    Works from phone if on same WiFi network.
                </p>
            </div>
        </body>
        </html>
        """

        msg.attach(MIMEText(body, "html"))

        # Attach snapshot
        if os.path.exists(snapshot_path):
            with open(snapshot_path, "rb") as f:
                part = MIMEBase("application", "octet-stream")
                part.set_payload(f.read())
            encoders.encode_base64(part)
            part.add_header("Content-Disposition", f"attachment; filename={os.path.basename(snapshot_path)}")
            msg.attach(part)

        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
            server.starttls()
            server.login(AI_MAIL_USER, AI_MAIL_PASS)
            server.send_message(msg)

        log("📧 Email with action buttons sent successfully")
        return True
    except Exception as e:
        log(f"❌ Failed to send email: {e}")
        return False

# ======== REAL ACTIONS ========
def open_real_file():
    """Open ONLY real file"""
    log(f"Opening REAL file: {REAL_FILE}")
    try:
        if os.path.exists(REAL_FILE):
            if os.name == 'nt':  # Windows
                os.startfile(REAL_FILE)
            elif os.uname().sysname == 'Darwin':  # macOS
                subprocess.Popen(["open", REAL_FILE])
            else:  # Linux
                subprocess.Popen(["xdg-open", REAL_FILE])
            log("✅ Real file opened successfully")
        else:
            log(f"❌ Real file not found: {REAL_FILE}")
    except Exception as e:
        log(f"❌ Open real failed: {e}")

def open_fake_file_and_schedule_shutdown():
    """Open fake file AND start 3-minute countdown to shutdown"""
    log(f"Opening FAKE file: {FAKE_FILE}")
    
    # Open fake file first
    try:
        if os.path.exists(FAKE_FILE):
            if os.name == 'nt':
                os.startfile(FAKE_FILE)
            elif os.uname().sysname == 'Darwin':
                subprocess.Popen(["open", FAKE_FILE])
            else:
                subprocess.Popen(["xdg-open", FAKE_FILE])
            log("✅ Fake file opened")
        else:
            log(f"❌ Fake file not found: {FAKE_FILE}")
    except Exception as e:
        log(f"❌ Open fake failed: {e}")
    
    # Schedule shutdown in 3 minutes
    log("⏰ SHUTDOWN scheduled in 3 minutes (180 seconds)...")
    
    def countdown_shutdown():
        for remaining in range(180, 0, -10):
            log(f"⏰ Shutdown in {remaining} seconds...")
            time.sleep(10)
        log("⚠️ 3 MINUTES ELAPSED - SHUTTING DOWN NOW...")
        shutdown_system_now()
    
    threading.Thread(target=countdown_shutdown, daemon=False).start()

def shutdown_system_now():
    """Immediate shutdown"""
    log("🔴 SHUTTING DOWN SYSTEM IMMEDIATELY...")
    try:
        if os.name == 'nt':
            subprocess.Popen(["shutdown", "/s", "/t", "0"])
        elif os.uname().sysname == 'Darwin':
            subprocess.Popen(["sudo", "shutdown", "-h", "now"])
        else:
            subprocess.Popen(["shutdown", "-h", "now"])
        log("✅ Shutdown command executed")
    except Exception as e:
        log(f"❌ Shutdown failed: {e}")

# ======== ACTION HANDLER ========
def handle_action(action):
    log(f"Processing action: {action}")
    
    if action == "allow_full":
        open_real_file()
    elif action == "allow_fake":
        open_fake_file_and_schedule_shutdown()
    elif action == "shutdown":
        shutdown_system_now()
    else:
        log(f"Unknown action: {action}")

# ======== FACE DETECTION ========
def handle_unauthorized(frame, server_ip):
    """Handle unauthorized detection - BLOCKS until action received"""
    global _last_lock_ts, latest_action
    
    if time.time() - _last_lock_ts < LOCK_COOLDOWN:
        log("[INFO] Cooldown active")
        return
    _last_lock_ts = time.time()
    
    # Save snapshot
    ts = int(time.time())
    path = UNAUTHORIZED_DIR / f"unauth_{ts}.jpg"
    cv2.imwrite(str(path), frame)
    log(f"[ALERT] Unauthorized snapshot saved: {path}")
    
    # Reset action state
    latest_action = None
    action_event.clear()
    
    # Send email
    sent = send_alert_email(str(path), server_ip)
    if not sent:
        log("Failed to send email")
        return
    
    log("=" * 60)
    log("📧 EMAIL SENT! Check your inbox (phone or laptop)")
    log("⏳ WAITING FOR YOUR BUTTON CLICK...")
    log("   (Process will stay alive until you click)")
    log("=" * 60)
    
    # BLOCK HERE - Wait for button click
    action_event.wait()
    
    # Action received!
    log("=" * 60)
    log(f"✅ ACTION RECEIVED: {latest_action}")
    log("=" * 60)
    
    # Process the action
    if latest_action:
        handle_action(latest_action)
        log("Action processing completed")

def capture_auth_samples(n=30):
    """Capture authorized face samples"""
    os.makedirs(AUTHORIZED_DIR, exist_ok=True)
    log("Starting capture of authorized samples. Move head slightly during capture.")
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        log("Cannot open webcam.")
        return
    
    captured = 0
    last = time.time()
    while captured < n:
        ret, frame = cap.read()
        if not ret:
            break
        display = frame.copy()
        cv2.putText(display, f"Samples: {captured}/{n}. SPACE to save, Q to quit",
                    (10,30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255,255,255), 2)
        cv2.imshow("Capture Authorized Samples", display)
        k = cv2.waitKey(1) & 0xFF
        if k == ord('q'):
            break
        if k == 32 or (time.time()-last >= 0.25):
            fname = AUTHORIZED_DIR / f"auth_{int(time.time())}_{captured}.jpg"
            cv2.imwrite(str(fname), frame)
            captured += 1
            last = time.time()
    cap.release()
    cv2.destroyAllWindows()
    log(f"Saved {captured} samples to {AUTHORIZED_DIR}")

def train_recognizer():
    """Train recognizer with all authorized images"""
    images = []
    for ext in ("*.jpg","*.png","*.jpeg"):
        for p in sorted(AUTHORIZED_DIR.glob(ext)):
            img = cv2.imread(str(p))
            if img is None:
                continue
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            resized = cv2.resize(gray, (200, 200))
            eq = cv2.equalizeHist(resized)
            images.append(eq)
    
    if not images:
        log("No authorized images found")
        return None
    
    recognizer = cv2.face.LBPHFaceRecognizer_create(radius=2, neighbors=8, grid_x=8, grid_y=8)
    labels = np.zeros(len(images), dtype=np.int32)
    recognizer.train(images, labels)
    
    log(f"Trained recognizer with {len(images)} samples")
    return recognizer

# ======== MAIN ========
def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--capture", action="store_true", help="Capture authorized samples")
    args = parser.parse_args()
    
    if args.capture:
        capture_auth_samples(n=30)
        return
    
    # Get local IP
    server_ip = get_local_ip()
    
    # Start Flask server in background
    Thread(target=run_flask, daemon=True).start()
    log(f"🌐 Flask server running on http://{server_ip}:5000")
    log("   Accessible from phone/other devices on same WiFi")
    time.sleep(1)  # Give Flask time to start
    
    # Train recognizer
    recognizer = train_recognizer()
    if recognizer is None:
        log("ERROR: No authorized images. Run with --capture first")
        return
    
    face_cascade = cv2.CascadeClassifier(HAAR_PATH)
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        log("ERROR: Webcam not accessible")
        return

    log("=" * 60)
    log("🛡️ AegisSecure running... Press 'q' to quit")
    log("=" * 60)
    
    auth_streak = unauth_streak = 0

    while True:
        ret, frame = cap.read()
        if not ret:
            break
        
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(50, 50))

        if len(faces) == 0:
            auth_streak = unauth_streak = 0
        else:
            for (x, y, w, h) in faces:
                if w * h < MIN_FACE_AREA:
                    continue
                
                roi = cv2.resize(gray[y:y+h, x:x+w], (200, 200))
                roi = cv2.equalizeHist(roi)
                label, conf = recognizer.predict(roi)
                
                # Better recognition logic
                if conf < LBPH_THRESHOLD:
                    auth_streak += 1
                    unauth_streak = 0
                    color, text = (0, 255, 0), f"Authorized ({int(conf)})"
                    
                    if auth_streak >= AUTH_FRAMES_REQUIRED:
                        log("✅ Authorized access detected")
                        cap.release()
                        cv2.destroyAllWindows()
                        log("📷 Camera closed")
                        handle_unauthorized(frame, server_ip)
                        log("Exiting recognizer")
                        return
                else:
                    unauth_streak += 1
                    auth_streak = 0
                    color, text = (0, 0, 255), f"Unauthorized ({int(conf)})"
                    
                    if unauth_streak >= UNAUTH_FRAMES_REQUIRED:
                        log("❌ Unauthorized access detected")
                        cap.release()
                        cv2.destroyAllWindows()
                        log("📷 Camera closed")
                        handle_unauthorized(frame, server_ip)
                        log("Exiting recognizer")
                        return
                
                cv2.rectangle(frame, (x, y), (x+w, y+h), color, 2)
                cv2.putText(frame, text, (x, y-10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)

        cv2.imshow("AegisSecure - Face Recognition", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()
    log("=" * 60)
    log("✅ AegisSecure ended")
    log("=" * 60)

if __name__ == "__main__":
    main()
