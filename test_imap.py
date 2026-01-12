import os, imaplib

IMAP_USER = os.getenv("AI_MAIL_USER")
IMAP_PASS = os.getenv("AI_MAIL_PASS")

try:
    mail = imaplib.IMAP4_SSL("imap.gmail.com")
    mail.login(IMAP_USER, IMAP_PASS)
    mail.select("inbox")
    print("✅ IMAP login successful.")
except Exception as e:
    print("❌ IMAP login failed:", e)
