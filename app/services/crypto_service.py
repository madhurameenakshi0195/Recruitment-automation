"""Encrypt OAuth tokens at rest with Fernet."""

from cryptography.fernet import Fernet, InvalidToken


class CryptoError(Exception):
    pass


def _fernet(key):
    if not key:
        raise CryptoError(
            "TOKEN_ENCRYPTION_KEY is not set. Generate one with: "
            'python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"'
        )
    try:
        return Fernet(key.encode() if isinstance(key, str) else key)
    except ValueError:
        raise CryptoError("TOKEN_ENCRYPTION_KEY is not a valid Fernet key")


def encrypt(value, key):
    return _fernet(key).encrypt(value.encode()).decode()


def decrypt(token, key):
    try:
        return _fernet(key).decrypt(token.encode()).decode()
    except InvalidToken:
        raise CryptoError("Stored token could not be decrypted (wrong TOKEN_ENCRYPTION_KEY?)")
