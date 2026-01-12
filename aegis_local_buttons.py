# aegis_local_buttons.py
# Run this on the same laptop as AegisSecure:
#    python aegis_local_buttons.py
#
# Provides /register (to register a token) and /action endpoints used by the email buttons.

from flask import Flask, request, jsonify
import threading, time, json, os
from pathlib import Path

app = Flask(__name__)

# tokens valid for 10 minutes by default
_VALID_TOKENS = {}
TOKEN_LIFETIME = 600  # seconds
BUTTON_ACTION_FILE = Path("button_action.json")

def _expire_worker():
    while True:
        now = time.time()
        to_remove = []
        for tok, ts in list(_VALID_TOKENS.items()):
            if now - ts > TOKEN_LIFETIME:
                to_remove.append(tok)
        for tok in to_remove:
            try:
                del _VALID_TOKENS[tok]
            except Exception:
                pass
        time.sleep(10)

@app.route("/register", methods=["GET"])
def register():
    """
    Register a token: /register?token=THETOKEN
    Returns 200 on success.
    """
    tok = request.args.get("token", "")
    if not tok:
        return "missing token", 400
    _VALID_TOKENS[tok] = time.time()
    return "ok", 200

@app.route("/action", methods=["GET"])
def action():
    """
    Called by email buttons: /action?cmd=ALLOW_FULL&token=THETOKEN
    Accepted cmds: ALLOW_FULL, ALLOW_FAKE, SHUTDOWN
    Writes button_action.json for protector to pick up.
    """
    cmd = (request.args.get("cmd") or "").upper()
    tok = request.args.get("token") or ""
    if not tok or tok not in _VALID_TOKENS:
        return "Invalid or expired token.", 403

    if cmd not in ("ALLOW_FULL", "ALLOW_FAKE", "SHUTDOWN"):
        return "Unknown command", 400

    action = {"action": cmd, "token": tok, "ts": int(time.time())}
    try:
        with open(BUTTON_ACTION_FILE, "w", encoding="utf8") as f:
            json.dump(action, f)
    except Exception as e:
        return f"Write failed: {e}", 500

    return f"{cmd} accepted", 200

if __name__ == "__main__":
    # start expiry thread
    t = threading.Thread(target=_expire_worker, daemon=True)
    t.start()
    print("Aegis local button server running at http://127.0.0.1:5000")
    app.run(host="127.0.0.1", port=5000)
