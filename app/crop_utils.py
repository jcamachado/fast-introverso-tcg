import os
from typing import Optional


def card_name_from_filename(filename: str) -> str:
    basename = os.path.basename(filename.replace("\\", "/"))
    name = os.path.splitext(basename)[0]
    name = "".join(character for character in name if character.isprintable()).strip()
    if not name:
        raise ValueError("An image filename is required to name the card.")
    return name[:100]


def is_jpeg_upload(content_type: Optional[str], content: bytes) -> bool:
    return content_type == "image/jpeg" and content.startswith(b"\xff\xd8\xff")


def card_image_extension(content_type: Optional[str], content: bytes) -> str:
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
