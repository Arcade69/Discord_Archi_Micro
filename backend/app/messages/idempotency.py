import hashlib


def request_fingerprint(channel_id: str, content: str) -> str:
    return hashlib.sha256(f"{channel_id}\n{content}".encode()).hexdigest()
