import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.application import MIMEApplication
from datetime import datetime

def send_alert_email(snapshot_path, event_time, subject="Unauthorized Access Detected"):
    sender_email = os.getenv("AI_MAIL_USER")
    sender_pass = os.getenv("AI_MAIL_PASS")
    recipient_email = sender_email  # send to yourself for now

    if not sender_email or not sender_pass:
        print("[ERROR] Missing AI_MAIL_USER or AI_MAIL_PASS environment variable.")
        return

    msg = MIMEMultipart()
    msg["From"] = sender_email
    msg["To"] = recipient_email
    msg["Subject"] = f"🚨 {subject}"

    body = f"""
    Unauthorized access detected!

    Time: {event_time}

    The snapshot of the unauthorized person is attached.
    """
    msg.attach(MIMEText(body, "plain"))

    try:
        with open(snapshot_path, "rb") as f:
            file_data = f.read()
            file_name = os.path.basename(snapshot_path)
        part = MIMEApplication(file_data, Name=file_name)
        part['Content-Disposition'] = f'attachment; filename="{file_name}"'
        msg.attach(part)
    except Exception as e:
        print(f"[WARN] Could not attach snapshot: {e}")

    try:
        with smtplib.SMTP("smtp.gmail.com", 587) as server:
            server.starttls()
            server.login(sender_email, sender_pass)
            server.send_message(msg)
        print(f"[INFO] Alert email sent successfully with snapshot: {snapshot_path}")
    except Exception as e:
        print(f"[ERROR] Failed to send alert email: {e}")
