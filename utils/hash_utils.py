import hashlib


def generate_hash(text: str) -> str:
    """
    Generate SHA256 hash for document content.
    """

    return hashlib.sha256(
        text.strip().encode("utf-8")
    ).hexdigest()