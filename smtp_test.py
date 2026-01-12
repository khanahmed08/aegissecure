import smtplib, ssl
from email.message import EmailMessage

msg = EmailMessage()
msg["Subject"] = "SMTP Test"
msg["From"] = "ahmeedddkhan2004@gmail.com"
msg["To"] = "ahmeedddkhan2004@gmail.com"
msg.set_content("This is a test email from Python.")

context = ssl.create_default_context()

with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=context) as server:
    server.login("ahmeedddkhan2004@gmail.com", "qfqrwwtpeklzeuww")
    server.send_message(msg)

print("✅ Email sent successfully!")