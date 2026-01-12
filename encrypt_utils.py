# encrypt_utils.py
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import os

def encrypt_file(src_path, dest_path, key):
    with open(src_path, "rb") as f:
        data = f.read()
    aesgcm = AESGCM(key)
    nonce = os.urandom(12)
    ct = aesgcm.encrypt(nonce, data, None)
    os.makedirs(os.path.dirname(dest_path), exist_ok=True)
    with open(dest_path, "wb") as f:
        f.write(nonce + ct)
    os.remove(src_path)

def decrypt_file(enc_path, out_path, key):
    with open(enc_path, "rb") as f:
        nonce = f.read(12)
        ct = f.read()
    aesgcm = AESGCM(key)
    data = aesgcm.decrypt(nonce, ct, None)
    with open(out_path, "wb") as f:
        f.write(data)
