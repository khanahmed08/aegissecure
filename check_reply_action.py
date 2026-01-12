import email

def check_reply_action():
    import imaplib, os, re
    user = os.getenv("AI_MAIL_USER")
    pwd = os.getenv("AI_MAIL_PASS")

    try:
        mail = imaplib.IMAP4_SSL("imap.gmail.com")
        mail.login(user, pwd)
        mail.select("inbox")

        # Search all emails from yourself (AegisSecure)
        status, data = mail.search(None, '(FROM "{}")'.format(user))
        if status != "OK":
            return None

        for num in data[0].split()[::-1]:  # newest first
            status, msg_data = mail.fetch(num, "(RFC822)")
            if status != "OK":
                continue

            msg = email.message_from_bytes(msg_data[0][1])

            # Get plain text part
            body = ""
            if msg.is_multipart():
                for part in msg.walk():
                    if part.get_content_type() == "text/plain":
                        body = part.get_payload(decode=True).decode(errors="ignore")
                        break
            else:
                body = msg.get_payload(decode=True).decode(errors="ignore")

            # Clean the body — remove quoted text and signatures
            # Keeps only your latest line before 'On ... wrote:' or '--' etc.
            clean = re.split(r"(?i)on .*wrote:|--|from:", body)[0]
            clean = clean.strip().lower()

            # Check for valid command anywhere in the clean part
            if "shutdown" in clean:
                return "shutdown"
            elif "allow_fake" in clean:
                return "allow_fake"
            elif "allow_full" in clean:
                return "allow_full"

        return None

    except Exception as e:
        print(f"⚠️ Error checking reply: {e}")
        return None
