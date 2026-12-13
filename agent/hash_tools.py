import hashlib


def sha512_text(text: str) -> str:
    """Return the SHA-512 hex digest of the UTF-8 encoded text."""
    data = text.encode("utf-8")
    return hashlib.sha512(data).hexdigest()


def md5_text(text: str) -> str:
    """Return the MD5 hex digest of the UTF-8 encoded text."""
    data = text.encode("utf-8")
    return hashlib.md5(data).hexdigest()


def apply_hashes(text: str, operations: list[str]) -> str:
    """Hash the text in order, passing each hex digest to the next step."""
    result = text
    for operation in operations:
        if operation == "sha512":
            result = sha512_text(result)
        elif operation == "md5":
            result = md5_text(result)
        else:
            raise ValueError(f"Unknown hash operation: {operation}")
    return result
