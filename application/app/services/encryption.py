# app/services/encryption.py
import os
from cryptography.fernet import Fernet
from dotenv import load_dotenv

load_dotenv()

# Load the encryption key from environment variables
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY")
if not ENCRYPTION_KEY:
    raise ValueError("No ENCRYPTION_KEY set for Flask application")

# Initialize Fernet cipher suite
cipher_suite = Fernet(ENCRYPTION_KEY.encode())

def encrypt_token(token: str) -> str:
    """Encrypts a token using Fernet."""
    encrypted_token = cipher_suite.encrypt(token.encode('utf-8'))
    return encrypted_token.decode('utf-8')

def decrypt_token(encrypted_token: str) -> str:
    """Decrypts a token using Fernet."""
    decrypted_token = cipher_suite.decrypt(encrypted_token.encode('utf-8'))
    return decrypted_token.decode('utf-8')
