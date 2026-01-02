"""
Encryption utilities for sensitive data
"""

from cryptography.fernet import Fernet
from app.config import settings
import base64


def get_cipher():
    """Get Fernet cipher instance"""
    # Ensure the key is properly formatted
    key = settings.ENCRYPTION_KEY
    if isinstance(key, str):
        key = key.encode()
    return Fernet(key)


def encrypt_string(plaintext: str) -> str:
    """
    Encrypt a string

    Args:
        plaintext: String to encrypt

    Returns:
        Encrypted string (base64 encoded)
    """
    cipher = get_cipher()
    encrypted = cipher.encrypt(plaintext.encode())
    return encrypted.decode()


def decrypt_string(encrypted: str) -> str:
    """
    Decrypt a string

    Args:
        encrypted: Encrypted string (base64 encoded)

    Returns:
        Decrypted plaintext string
    """
    cipher = get_cipher()
    decrypted = cipher.decrypt(encrypted.encode())
    return decrypted.decode()
