from collections.abc import Sequence

from discord import Attachment, HTTPException

from config import Config
from model import Image


_IMAGE_TYPES = {"image/png", "image/jpeg", "image/webp"}
_FORMAT_ERROR = "Attach screenshots in PNG, JPEG, or WebP format."


class AttachmentError(ValueError):
    pass


def image_mime(data: bytes) -> str:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "image/webp"
    raise AttachmentError(_FORMAT_ERROR)


async def download_images(attachments: Sequence[Attachment], config: Config) -> tuple[Image, ...]:
    if len(attachments) > config.max_images:
        raise AttachmentError(f"Attach at most {config.max_images} images per message.")

    size_error = f"Each screenshot must be at most {config.max_image_bytes:,} bytes."
    if any(attachment.size > config.max_image_bytes for attachment in attachments):
        raise AttachmentError(size_error)

    for attachment in attachments:
        content_type = getattr(attachment, "content_type", None)
        if content_type:
            mime = content_type.partition(";")[0].strip().lower()
            if mime not in _IMAGE_TYPES and mime != "application/octet-stream":
                raise AttachmentError(_FORMAT_ERROR)

    images = []
    for attachment in attachments:
        try:
            data = await attachment.read()
        except HTTPException:
            raise AttachmentError("Could not download a screenshot. Try attaching it again.") from None
        if len(data) > config.max_image_bytes:
            raise AttachmentError(size_error)
        images.append(Image(data, image_mime(data)))
    return tuple(images)
