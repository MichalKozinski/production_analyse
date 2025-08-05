from cryptography.fernet import Fernet

# Generate the key
key = Fernet.generate_key()
print(f"Save this key securely: {key.decode()}")