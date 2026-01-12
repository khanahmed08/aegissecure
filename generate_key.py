# generate_key.py  (run once)
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from pathlib import Path
import os

key_path = Path("vault_key.bin")
if key_path.exists():
    print(f"Key already exists at {key_path.resolve()}")
else:
    key = AESGCM.generate_key(bit_length=256)
    with open(key_path, "wb") as f:
        f.write(key)
    # Optional: set restrictive permissions (Windows may ignore chmod)
    try:
        os.chmod(key_path, 0o600)
    except Exception:
        pass
    print(f"Generated key and saved to {key_path.resolve()}")