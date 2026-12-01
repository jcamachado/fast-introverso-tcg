import re
from typing import Optional


_SOCIAL_HANDLE_PATTERNS = {
    "instagram": re.compile(r"[A-Za-z0-9._]{1,30}"),
    "x": re.compile(r"[A-Za-z0-9_]{1,15}"),
}


def normalize_social_handle(platform: str, value: str) -> Optional[str]:
    handle = value.strip()
    if not handle:
        return None

    pattern = _SOCIAL_HANDLE_PATTERNS.get(platform)
    if pattern is None:
        raise ValueError("Unsupported social media platform.")

    handle = handle.removeprefix("@")
    if not pattern.fullmatch(handle):
        raise ValueError(f"Enter a valid {platform} handle.")
    return handle


def profile_image_extension(content_type: Optional[str], content: bytes) -> str:
    if content_type == "image/jpeg" and content.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if content_type == "image/png" and content.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if (
        content_type == "image/webp"
        and len(content) >= 12
        and content[:4] == b"RIFF"
        and content[8:12] == b"WEBP"
    ):
        return ".webp"
    raise ValueError("Choose a valid JPEG, PNG, or WebP image.")
