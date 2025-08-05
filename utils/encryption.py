from cryptography.fernet import Fernet

def encrypt_data(data: str, cipher: Fernet) -> str:
    """Szyfrowanie danych wrażliwych."""
    if not data:
        return None
    return cipher.encrypt(data.encode()).decode()

def decrypt_data(data: str, cipher: Fernet) -> str:
    """Odszyfrowywanie danych wrażliwych."""
    if not data:
        return None
    return cipher.decrypt(data.encode()).decode()
