import os
import smtplib
import imaplib
import email
import time
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import requests
import json
import threading

# CONFIG: where the Flask server runs (local)
BUTTON_SERVER = "http://127.0.0.1:5000"
BUTTON_ACTION_FILE = Path.cwd() / "button_action.json"
AUTO_ALLOW_SECONDS = 300  # when granting access, how long temp-allow stays (5 minutes). change as needed.

# 1) register token with the local button server (call BEFORE sending email)
def register_token_with_button_server(token: str):
    try:
        url = f"{BUTTON_SERVER}/register"
        resp = requests.get(url, params={"token": token}, timeout=2)
        return resp.status_code == 200
    except Exception:
        return False

# 2) safe local confirmation UI for shutdown (non-blocking)
def confirm_and_shutdown(delay_seconds=5):
    import threading, tkinter as _tk, subprocess, sys, time
    from datetime import datetime
    def _ui_worker():
        try:
            root = _tk.Tk()
            root.title("AegisSecure — Confirm Shutdown")
            root.geometry("420x180")
            root.resizable(False, False)
            from tkinter import ttk
            ttk.Label(root, text="Shutdown requested via AegisSecure", font=("Segoe UI", 12)).pack(pady=(10,6))
            ttk.Label(root, text=f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}").pack()
            ttk.Label(root, text="Press CONFIRM to shut down this machine. Cancel to abort.", wraplength=380).pack(pady=(8,6))
            result = {"confirmed": False}
            def on_confirm():
                result["confirmed"] = True
                root.destroy()
            def on_cancel():
                root.destroy()
            btn_frame = ttk.Frame(root)
            btn_frame.pack(pady=(8,10))
            ttk.Button(btn_frame, text="CONFIRM SHUTDOWN", command=on_confirm).pack(side="left", padx=6)
            ttk.Button(btn_frame, text="CANCEL", command=on_cancel).pack(side="left", padx=6)
            # auto close after 10 minutes safety
            def auto_close():
                time.sleep(600)
                try:
                    root.quit()
                except Exception:
                    pass
            threading.Thread(target=auto_close, daemon=True).start()
            root.mainloop()
            if result["confirmed"]:
                # actual shutdown (UNCOMMENT to enable real shutdown)
                if sys.platform.startswith("win"):
                    # subprocess.Popen(["shutdown", "/s", "/t", str(int(delay_seconds))])
                    pass
                else:
                    # subprocess.Popen(["shutdown", "-h", "now"])
                    pass
                # log for demo
                try:
                    with open("events.log", "a", encoding="utf8") as f:
                        f.write(f"{datetime.now().isoformat()}Z | shutdown_confirmed | origin: button\n")
                except Exception:
                    pass
            else:
                try:
                    with open("events.log", "a", encoding="utf8") as f:
                        f.write(f"{datetime.now().isoformat()}Z | shutdown_cancelled | origin: button\n")
                except Exception:
                    pass
        except Exception as ui_e:
            print("Confirm UI failed:", ui_e)
    threading.Thread(target=_ui_worker, daemon=True).start()

# 3) helper: create temp_allow.json so face_recognize.py detects allowed window
def create_temp_allow(duration_seconds=AUTO_ALLOW_SECONDS):
    try:
        data = {"granted": True, "expires_at": time.time() + duration_seconds}
        with open(Path.cwd() / "temp_allow.json", "w", encoding="utf8") as f:
            json.dump(data, f)
        return True
    except Exception:
        return False

# 4) watcher thread: poll button_action.json and execute actions
def watch_button_action(poll_interval=2):
    def _worker():
        while True:
            try:
                if BUTTON_ACTION_FILE.exists():
                    try:
                        with open(BUTTON_ACTION_FILE, "r", encoding="utf8") as f:
                            data = json.load(f)
                    except Exception:
                        data = None
                    if data and "action" in data:
                        act = (data.get("action") or "").upper()
                        print("[BUTTON] action received:", act)
                        if act == "ALLOW_FULL":
                            # restore real (if vaulted), then open it, create temp_allow
                            try:
                                restore_real_file(REAL_FILE)
                            except Exception:
                                pass
                            try:
                                open_target(REAL_FILE)
                            except Exception:
                                pass
                            create_temp_allow(duration_seconds=AUTO_ALLOW_SECONDS)
                            # optionally stop camera by creating stop_camera.flag (your face_recognize.py can check this)
                            try:
                                with open(Path.cwd() / "stop_camera.flag", "w") as f:
                                    f.write("stop")
                            except Exception:
                                pass
                        elif act == "ALLOW_FAKE":
                            # secure real, deploy fake, open fake in place, create temp allow
                            try:
                                secure_real_file(REAL_FILE)
                            except Exception:
                                pass
                            try:
                                deploy_fake_file(REAL_FILE, FAKE_FILE)
                            except Exception:
                                pass
                            try:
                                open_target(REAL_FILE)  # now points to fake
                            except Exception:
                                pass
                            create_temp_allow(duration_seconds=AUTO_ALLOW_SECONDS)
                            try:
                                with open(Path.cwd() / "stop_camera.flag", "w") as f:
                                    f.write("stop")
                            except Exception:
                                pass
                        elif act == "SHUTDOWN":
                            # show local confirm + shutdown (if confirmed)
                            confirm_and_shutdown(delay_seconds=5)
                        # remove action file to avoid repeat
                        try:
                            BUTTON_ACTION_FILE.unlink()
                        except Exception:
                            pass
                time.sleep(poll_interval)
            except Exception:
                time.sleep(poll_interval)
    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    return t

# Start the watcher automatically when protector module is imported/run:
try:
    watch_button_action()
except Exception:
    pass
# ---------- end protector additions ----------


SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587
IMAP_SERVER = "imap.gmail.com"

FROM_EMAIL = os.getenv("AI_MAIL_USER")
FROM_PASS = os.getenv("AI_MAIL_PASS")
TO_EMAIL = FROM_EMAIL

REAL_FILES_PATH = r"C:\Users\mr\OneDrive\Desktop\AegisSecure_Real"
FAKE_FILES_PATH = r"C:\Users\mr\OneDrive\Desktop\AegisSecure_fake"

def send_alert_email(snapshot_path):
    try:
        msg = MIMEMultipart("alternative")
        msg["From"] = "AegisSecure <{}>".format(FROM_EMAIL)
        msg["To"] = TO_EMAIL
        msg["Subject"] = "⚠️ Unauthorized Access Detected - AegisSecure"

        html_content = f"""
        <html>
        <body>
        <p><b>Unauthorized face detected by AegisSecure.</b></p>
        <p>You have the following options:</p>
        <ul>
            <li><b>ALLOW_FULL</b> — Grant full access to real files.</li>
            <li><b>ALLOW_FAKE</b> — Show fake files for 5 minutes, then shut down.</li>
            <li><b>SHUTDOWN</b> — Immediately shut down the system.</li>
        </ul>
        <p>Reply to this email with one of the above options in the subject or body.</p>
        <p>Snapshot path: {snapshot_path}</p>
        </body>
        </html>
        """

        msg.attach(MIMEText(html_content, "html"))
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
            server.starttls()
            server.login(FROM_EMAIL, FROM_PASS)
            server.send_message(msg)
        print("✅ AegisSecure alert email sent successfully.")
        return True
    except Exception as e:
        print("❌ Failed to send email:", e)
        return False


def check_for_reply():
    try:
        with imaplib.IMAP4_SSL(IMAP_SERVER) as mail:
            mail.login(FROM_EMAIL, FROM_PASS)
            mail.select("inbox")

            result, data = mail.search(None, "UNSEEN")
            if result != "OK":
                return None

            for num in data[0].split():
                result, msg_data = mail.fetch(num, "(RFC822)")
                raw_email = msg_data[0][1]
                msg = email.message_from_bytes(raw_email)
                subject = (msg["Subject"] or "").lower()
                body = ""

                if msg.is_multipart():
                    for part in msg.walk():
                        if part.get_content_type() == "text/plain":
                            body += part.get_payload(decode=True).decode()
                else:
                    body = msg.get_payload(decode=True).decode()

                text = (subject + " " + body).lower()
                if "allow_full" in text:
                    return "allow_full"
                elif "allow_fake" in text:
                    return "allow_fake"
                elif "shutdown" in text:
                    return "shutdown"
        return None
    except Exception as e:
        print("⚠️ Error checking reply:", e)
        return None


def engage_lockdown(frame):
    """Triggered when unauthorized face detected."""
    print("[INFO] Waiting for reply with action (ALLOW_FULL / ALLOW_FAKE / SHUTDOWN)...")
    deadline = time.time() + 180  # wait 3 minutes max for a reply

    while time.time() < deadline:
        action = check_for_reply()
        if action:
            print(f"[ACTION RECEIVED] {action}")
            if action == "allow_full":
                print(f"✅ Full access granted. Opening: {REAL_FILES_PATH}")
                os.startfile(REAL_FILES_PATH)  # 👈 opens the real folder
                return
            elif action == "allow_fake":
                print(f"⚠️ Showing fake files. Opening: {FAKE_FILES_PATH}")
                os.startfile(FAKE_FILES_PATH)  # 👈 opens fake folder
                print("⏰ You have 5 minutes before automatic shutdown.")
                time.sleep(300)  # 5 minutes
                print("🚨 Time up — shutting down system.")
                os.system("shutdown /s /t 5")
                return
            elif action == "shutdown":
                print("🚨 Immediate shutdown initiated!")
                os.system("shutdown /s /t 5")
                return
        time.sleep(10)

    print("⏳ No reply received — defaulting to shutdown for security.")
    os.system("shutdown /s /t 5")
