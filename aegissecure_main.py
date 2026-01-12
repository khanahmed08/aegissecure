# aegissecure_main.py
"""
AegisSecure - FINAL FIXED VERSION
- Captures FACE ROI same way as recognition
- Consistent preprocessing
"""

import os, time, json, threading, secrets, mimetypes, smtplib, subprocess, sys, socket
from pathlib import Path
from datetime import datetime, timezone
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.image import MIMEImage
import cv2
import numpy as np
from http.server import HTTPServer, BaseHTTPRequestHandler

# ------------------ CONFIG ------------------
AUTHORIZED_DIR = Path("authorized_face")
AUTHORIZED_DIR.mkdir(exist_ok=True)

UNAUTHORIZED_DIR = Path("unauthorized_captures")
UNAUTHORIZED_DIR.mkdir(exist_ok=True)

VAULT_FOLDER = Path.cwd() / "ai_guardian_vault"
VAULT_FOLDER.mkdir(exist_ok=True)

REAL_FILE = r"C:\Users\mr\OneDrive\Desktop\AegisSecure_Real"
FAKE_FILE = r"C:\Users\mr\OneDrive\Desktop\AegisSecure_fake"

HAAR_PATH = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
IMG_SIZE = (200, 200)

# Recognition params
LBPH_BASE_THRESHOLD = None
AUTH_FRAMES_REQUIRED = 3
UNAUTH_FRAMES_REQUIRED = 2
MIN_FACE_AREA = 2000

LOCK_COOLDOWN = 45

# Email
SMTP_HOST = os.getenv("AI_MAIL_SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("AI_MAIL_SMTP_PORT", "587"))
SMTP_USER = os.getenv("AI_MAIL_USER", "")
SMTP_PASS = os.getenv("AI_MAIL_PASS", "")

# Web server
WEB_SERVER_PORT = 5000
action_received = None
action_event = threading.Event()

DEBUG_MODE = True

# ------------------ UTILITIES ------------------
def log(msg):
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}")

def write_event(ev_type, details):
    entry = {"time": datetime.now(timezone.utc).isoformat(), "event": ev_type, "details": details}
    try:
        with open("events.log", "a", encoding="utf8") as f:
            f.write(json.dumps(entry) + "\n")
    except Exception:
        pass

def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "localhost"

# ------------------ PREPROCESSING ------------------
def preprocess_face_roi(face_roi_gray):
    """Preprocess a face ROI - EXACTLY THE SAME for training and recognition"""
    # Resize to standard size
    resized = cv2.resize(face_roi_gray, IMG_SIZE, interpolation=cv2.INTER_AREA)
    # Histogram equalization
    eq = cv2.equalizeHist(resized)
    return eq.astype(np.uint8)

# ------------------ CAPTURE AUTH SAMPLES ------------------
def capture_auth_samples(n=30, delay=0.25):
    """Capture FACE ROIs - same as recognition will use"""
    os.makedirs(AUTHORIZED_DIR, exist_ok=True)
    log("=" * 60)
    log("CAPTURING AUTHORIZED FACE SAMPLES")
    log("Move your head slightly - different angles, expressions")
    log("=" * 60)
    
    face_cascade = cv2.CascadeClassifier(HAAR_PATH)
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
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(50, 50))
        
        face_detected = False
        for (x, y, w, h) in faces:
            if w*h >= MIN_FACE_AREA:
                cv2.rectangle(display, (x, y), (x+w, y+h), (0, 255, 0), 2)
                face_detected = True
                break
        
        cv2.putText(display, f"Samples: {captured}/{n}", 
                    (10,30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255,255,255), 2)
        
        if not face_detected:
            cv2.putText(display, "NO FACE DETECTED!", 
                        (10,60), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,0,255), 2)
        
        cv2.imshow("Capture Authorized Samples", display)
        
        k = cv2.waitKey(1) & 0xFF
        if k == ord('q'):
            break
        
        # Capture face ROI only
        if face_detected and (time.time()-last >= delay):
            for (x, y, w, h) in faces:
                if w*h >= MIN_FACE_AREA:
                    # Extract FACE ROI and preprocess it
                    face_roi = gray[y:y+h, x:x+w]
                    face_processed = preprocess_face_roi(face_roi)
                    
                    # Save the preprocessed face ROI
                    fname = AUTHORIZED_DIR / f"auth_{int(time.time()*1000)}_{captured}.jpg"
                    cv2.imwrite(str(fname), face_processed)
                    captured += 1
                    last = time.time()
                    log(f"✓ Captured sample {captured}/{n}")
                    break
    
    cap.release()
    cv2.destroyAllWindows()
    log(f"✅ Saved {captured} face samples to {AUTHORIZED_DIR}")

# ------------------ TRAIN ------------------
def load_authorized_images():
    images = []
    for ext in ("*.jpg","*.png","*.jpeg"):
        for p in sorted(AUTHORIZED_DIR.glob(ext)):
            img = cv2.imread(str(p), cv2.IMREAD_GRAYSCALE)
            if img is None:
                continue
            # Images are already preprocessed and correct size
            images.append(img)
    
    log(f"Loaded {len(images)} authorized images")
    return images

def train_lbph_recognizer(images):
    if not hasattr(cv2, "face"):
        raise RuntimeError("cv2.face not available. Install opencv-contrib-python.")
    if len(images) == 0:
        raise RuntimeError("No authorized images found. Run with --capture first.")
    
    labels = np.zeros(len(images), dtype=np.int32)
    recognizer = cv2.face.LBPHFaceRecognizer_create(radius=2, neighbors=8, grid_x=8, grid_y=8)
    recognizer.train(images, labels)
    
    log(f"Trained recognizer with {len(images)} images")
    return recognizer

def auto_calculate_threshold(recognizer, images):
    confs = []
    for img in images:
        try:
            lbl, conf = recognizer.predict(img)
            confs.append(conf)
        except Exception:
            pass
    
    if not confs:
        log("⚠️ Warning: Could not calculate threshold, using default 120")
        return 120
    
    avg = float(np.mean(confs))
    sd = float(np.std(confs))
    
    # VERY LENIENT threshold
    thr = int(max(100, avg + 3*sd + 20))
    
    log(f"Auto-calibrated LBPH threshold = {thr}")
    log(f"  Training confidence: avg={avg:.1f}, sd={sd:.1f}, min={min(confs):.1f}, max={max(confs):.1f}")
    
    return thr

def save_snapshot_validated(path, frame, min_bytes=1024):
    try:
        ok, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
        if not ok:
            return False
        data = buf.tobytes()
        if len(data) < min_bytes:
            with open(path, "wb") as f:
                f.write(data)
            return False
        tmp = str(path) + ".tmp"
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, str(path))
        return True
    except Exception:
        try:
            open(path, "wb").close()
        except Exception:
            pass
        return False

# ------------------ WEB SERVER ------------------
class ActionHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass
    
    def do_GET(self):
        global action_received
        if self.path.startswith('/action'):
            parts = self.path.split('/')
            if len(parts) >= 3:
                action = parts[2].upper()
                token = parts[3] if len(parts) >= 4 else ""
                
                if token == getattr(ActionHandler, 'current_token', ''):
                    action_received = action
                    action_event.set()
                    
                    self.send_response(200)
                    self.send_header('Content-type', 'text/html')
                    self.end_headers()
                    self.wfile.write(b"""
                    <html><body style='font-family: Arial; text-align: center; padding: 50px;'>
                    <h1 style='color: green;'>&#x2705; Action Executed!</h1>
                    <p style='font-size: 18px;'>Your action has been processed.</p>
                    <p>You can close this window now.</p>
                    </body></html>
                    """)
                    log(f"[WEB SERVER] Action received: {action}")
                else:
                    self.send_response(403)
                    self.send_header('Content-type', 'text/html')
                    self.end_headers()
                    self.wfile.write(b"<html><body><h1>Invalid Token</h1></body></html>")
        else:
            self.send_response(404)
            self.end_headers()

def start_web_server():
    server = HTTPServer(('0.0.0.0', WEB_SERVER_PORT), ActionHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    local_ip = get_local_ip()
    log(f"Web server started on http://{local_ip}:{WEB_SERVER_PORT}")
    log(f"Accessible from phone/other devices on same WiFi")
    return server, local_ip

# ------------------ EMAIL ------------------
def send_email_with_buttons(to_addr, subject, snapshot_path, token, server_ip):
    if not SMTP_USER or not SMTP_PASS:
        log("SMTP_USER / SMTP_PASS not set")
        return False
    
    try:
        msg = MIMEMultipart('related')
        msg["From"] = f"AegisSecure <{SMTP_USER}>"
        msg["To"] = to_addr
        msg["Subject"] = subject
        
        html_body = f"""
        <html>
        <body style='font-family: Arial, sans-serif; background-color: #f4f4f4; padding: 20px;'>
            <div style='max-width: 600px; margin: 0 auto; background-color: white; padding: 30px; border-radius: 10px;'>
                <h1 style='color: #d32f2f; text-align: center;'>⚠️ AegisSecure Alert</h1>
                <p style='font-size: 16px;'>Access detected at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
                <p style='font-weight: bold;'>Click a button:</p>
                <div style='text-align: center; margin: 30px 0;'>
                    <a href='http://{server_ip}:{WEB_SERVER_PORT}/action/ALLOW_FULL/{token}' 
                       style='display: inline-block; background-color: #4CAF50; color: white; padding: 15px 30px; 
                              text-decoration: none; border-radius: 5px; margin: 10px; font-weight: bold;'>
                        ✅ ALLOW FULL
                    </a><br/>
                    <a href='http://{server_ip}:{WEB_SERVER_PORT}/action/ALLOW_FAKE/{token}' 
                       style='display: inline-block; background-color: #FF9800; color: white; padding: 15px 30px; 
                              text-decoration: none; border-radius: 5px; margin: 10px; font-weight: bold;'>
                        🎭 ALLOW FAKE (3min shutdown)
                    </a><br/>
                    <a href='http://{server_ip}:{WEB_SERVER_PORT}/action/SHUTDOWN/{token}' 
                       style='display: inline-block; background-color: #f44336; color: white; padding: 15px 30px; 
                              text-decoration: none; border-radius: 5px; margin: 10px; font-weight: bold;'>
                        🔴 SHUTDOWN NOW
                    </a>
                </div>
            </div>
        </body>
        </html>
        """
        
        msg.attach(MIMEText(html_body, 'html'))
        
        if snapshot_path and os.path.exists(snapshot_path):
            with open(snapshot_path, 'rb') as f:
                img_data = f.read()
            image = MIMEImage(img_data, name=os.path.basename(snapshot_path))
            msg.attach(image)
        
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=30) as s:
            s.ehlo()
            if SMTP_PORT == 587:
                s.starttls()
            s.login(SMTP_USER, SMTP_PASS)
            s.send_message(msg)
        
        log(f"Email sent to {to_addr}")
        return True
    except Exception as e:
        log(f"Email failed: {e}")
        return False

# ------------------ ACTIONS ------------------
def open_real_file():
    log(f"Opening REAL: {REAL_FILE}")
    try:
        if os.path.exists(REAL_FILE):
            if sys.platform.startswith("win"):
                os.startfile(REAL_FILE)
            else:
                subprocess.Popen(["xdg-open", REAL_FILE])
            log("✅ Real file opened")
    except Exception as e:
        log(f"❌ {e}")

def open_fake_file_and_schedule_shutdown():
    log(f"Opening FAKE: {FAKE_FILE}")
    try:
        if os.path.exists(FAKE_FILE):
            if sys.platform.startswith("win"):
                os.startfile(FAKE_FILE)
            log("✅ Fake opened")
    except Exception as e:
        log(f"❌ {e}")
    
    log("⏰ Shutdown in 3 minutes...")
    
    def countdown():
        for r in range(180, 0, -10):
            log(f"⏰ {r}s...")
            time.sleep(10)
        shutdown_system_now()
    
    threading.Thread(target=countdown, daemon=False).start()

def shutdown_system_now():
    log("🔴 SHUTTING DOWN...")
    try:
        if sys.platform.startswith("win"):
            subprocess.Popen(["shutdown", "/s", "/t", "0"])
        log("✅ Shutdown executed")
    except Exception as e:
        log(f"❌ {e}")

def process_command(cmd):
    if cmd.startswith("ALLOW_FULL"):
        open_real_file()
    elif cmd.startswith("ALLOW_FAKE"):
        open_fake_file_and_schedule_shutdown()
    elif cmd.startswith("SHUTDOWN"):
        shutdown_system_now()

# ------------------ PROTECTOR ------------------
_last_protector = 0.0
server_ip_global = "localhost"

def engage_protector(frame_bgr):
    global _last_protector, action_received
    
    if time.time() - _last_protector < LOCK_COOLDOWN:
        return
    _last_protector = time.time()
    
    action_received = None
    action_event.clear()
    
    ts = int(time.time())
    snap = UNAUTHORIZED_DIR / f"unauth_{ts}.jpg"
    save_snapshot_validated(str(snap), frame_bgr)
    
    token = secrets.token_hex(8)
    ActionHandler.current_token = token
    
    log("Sending email...")
    sent = send_email_with_buttons(SMTP_USER, "[AegisSecure] Alert", str(snap), token, server_ip_global)
    
    if not sent:
        return
    
    log("=" * 60)
    log("📧 EMAIL SENT! Waiting for button click...")
    log("=" * 60)
    
    action_event.wait()
    
    log("=" * 60)
    log(f"✅ ACTION: {action_received}")
    log("=" * 60)
    
    if action_received:
        process_command(action_received)

# ------------------ RECOGNITION ------------------
def run_recognizer():
    images = load_authorized_images()
    if len(images) == 0:
        log("No images. Run with --capture")
        return
    
    try:
        recognizer = train_lbph_recognizer(images)
    except Exception as e:
        log(f"Training failed: {e}")
        return
    
    global LBPH_BASE_THRESHOLD
    if LBPH_BASE_THRESHOLD is None:
        LBPH_BASE_THRESHOLD = auto_calculate_threshold(recognizer, images)
    threshold = LBPH_BASE_THRESHOLD
    log(f"Threshold: {threshold}")
    
    face_cascade = cv2.CascadeClassifier(HAAR_PATH)
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        log("Cannot open webcam")
        return
    
    log("👁️ Running... Press 'q' to quit")
    auth_streak = 0
    unauth_streak = 0
    
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(50, 50))
        
        if len(faces) == 0:
            auth_streak = 0
            unauth_streak = 0
        else:
            for (x,y,w,h) in faces:
                if w*h < MIN_FACE_AREA:
                    continue
                
                # Extract and preprocess face ROI - SAME AS TRAINING
                face_roi = gray[y:y+h, x:x+w]
                face_pre = preprocess_face_roi(face_roi)
                
                try:
                    label, conf = recognizer.predict(face_pre)
                except Exception:
                    label, conf = -1, 999.0
                
                if DEBUG_MODE:
                    print(f"DEBUG: conf={conf:.1f}, threshold={threshold}")
                
                if conf < threshold:
                    auth_streak += 1
                    unauth_streak = 0
                    txt = f"Authorized ({int(conf)})"
                    col = (0,200,0)
                    
                    if auth_streak >= AUTH_FRAMES_REQUIRED:
                        log(f"✅ Authorized (conf: {conf:.1f})")
                        cap.release()
                        cv2.destroyAllWindows()
                        engage_protector(frame)
                        return
                        
                else:
                    unauth_streak += 1
                    auth_streak = 0
                    txt = f"Unauthorized ({int(conf)})"
                    col = (0,0,255)
                    
                    if unauth_streak >= UNAUTH_FRAMES_REQUIRED:
                        log(f"❌ Unauthorized (conf: {conf:.1f})")
                        cap.release()
                        cv2.destroyAllWindows()
                        engage_protector(frame)
                        return
                
                cv2.rectangle(frame, (x,y), (x+w,y+h), col, 2)
                cv2.putText(frame, txt, (x, y-10), cv2.FONT_HERSHEY_SIMPLEX, 0.8, col, 2)
        
        cv2.imshow("AegisSecure", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
    
    cap.release()
    cv2.destroyAllWindows()

# ------------------ MAIN ------------------
if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--capture", action="store_true")
    args = p.parse_args()
    
    if args.capture:
        capture_auth_samples(n=30)
        sys.exit(0)
    
    server, server_ip_global = start_web_server()
    
    log("=" * 60)
    log("🛡️ AegisSecure Starting")
    log("=" * 60)
    
    run_recognizer()
    
    log("✅ Ended")