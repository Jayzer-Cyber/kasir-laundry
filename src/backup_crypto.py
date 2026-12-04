import os
import hmac
import hashlib

MAGIC = b"LPENCv1\x00"
SECRET_KEY = b"LaundryPro_MasterBackupKey_2026!@#Jayzer"

def _keystream(salt: bytes, length: int) -> bytes:
    out = bytearray()
    counter = 0
    while len(out) < length:
        block = hashlib.sha256(SECRET_KEY + salt + counter.to_bytes(4, "big")).digest()
        out.extend(block)
        counter += 1
    return bytes(out[:length])

def encrypt_bytes(raw_data: bytes) -> bytes:
    salt = os.urandom(16)
    ks = _keystream(salt, len(raw_data))
    cipher = bytes(a ^ b for a, b in zip(raw_data, ks))
    mac = hmac.new(SECRET_KEY, MAGIC + salt + cipher, hashlib.sha256).digest()
    return MAGIC + salt + mac + cipher

def decrypt_bytes(blob: bytes) -> bytes:
    if not blob.startswith(MAGIC):
        # Tetap dukung file .db lama yang belum terenkripsi
        return blob
    salt = blob[8:24]
    mac = blob[24:56]
    cipher = blob[56:]
    expected_mac = hmac.new(SECRET_KEY, MAGIC + salt + cipher, hashlib.sha256).digest()
    if not hmac.compare_digest(mac, expected_mac):
        raise ValueError("File backup rusak atau bukan dari aplikasi Laundry Pro resmi!")
    ks = _keystream(salt, len(cipher))
    return bytes(a ^ b for a, b in zip(cipher, ks))
