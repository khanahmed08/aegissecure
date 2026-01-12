# aegis_server.py
from flask import Flask, request, jsonify
import subprocess, os

app = Flask(__name__)

@app.route("/action", methods=["GET"])
def handle_action():
    action = request.args.get("type", "").lower()
    print(f"Received action: {action}")

    if action == "allow_full":
        os.system("echo Full Access Granted > action.log")
        return "<h2>✅ Full Access Granted</h2>"

    elif action == "allow_fake":
        os.system("echo Fake Files Only Granted > action.log")
        return "<h2>⚠️ Fake Files Only Mode Enabled</h2>"

    elif action == "shutdown":
        os.system("echo System shutting down > action.log")
        # Uncomment below line only when you’re ready
        # subprocess.Popen(["shutdown", "/s", "/t", "5"])
        return "<h2>❌ System will shut down</h2>"

    return "<h2>Unknown action</h2>"

if __name__ == "__main__":
    print("🚀 AegisSecure Flask Server running at http://127.0.0.1:5000/")
    app.run(host="0.0.0.0", port=5000)
