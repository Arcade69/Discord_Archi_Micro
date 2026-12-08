import base64
import binascii

from app.errors import AppError


def encode_cursor(message_id: int) -> str:
    return base64.urlsafe_b64encode(str(message_id).encode()).decode()


def decode_cursor(cursor: str) -> int:
    try:
        value = int(base64.urlsafe_b64decode(cursor.encode()).decode())
    except (ValueError, binascii.Error):
        raise AppError(400, "invalid_cursor", "Curseur invalide")
    if value <= 0:
        raise AppError(400, "invalid_cursor", "Curseur invalide")
    return value
