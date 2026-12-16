"""Safe loading of an uploaded photo (kept in memory, never written to disk)."""
import io

import cv2
import numpy as np
from PIL import Image, ImageOps

import config

ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}


class ImageError(ValueError):
    """A problem with the image that can safely be shown to the user."""


def load_image(data: bytes, filename: str) -> np.ndarray:
    """Validate the uploaded bytes and return an OpenCV (BGR) image."""
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension not in config.ALLOWED_EXTENSIONS:
        raise ImageError("Please upload a JPG, PNG or WEBP image.")
    if not data:
        raise ImageError("The file is empty.")
    if len(data) > config.MAX_UPLOAD_MB * 1024 * 1024:
        raise ImageError(f"The image is larger than {config.MAX_UPLOAD_MB} MB.")

    try:
        # Pillow reads the real file type, so a renamed text file is rejected.
        with Image.open(io.BytesIO(data)) as picture:
            if picture.format not in ALLOWED_FORMATS:
                raise ImageError("The file content is not a JPG, PNG or WEBP image.")
            if picture.width * picture.height > config.MAX_IMAGE_PIXELS:
                raise ImageError("The image resolution is too large.")
            # Phones store rotation in EXIF data; apply it, then drop metadata.
            picture = ImageOps.exif_transpose(picture).convert("RGB")
            rgb = np.array(picture)
    except ImageError:
        raise
    except Exception as error:
        raise ImageError("The image could not be read. It may be damaged.") from error

    return resize_to_limit(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), config.MAX_IMAGE_SIDE)


def resize_to_limit(image: np.ndarray, max_side: int) -> np.ndarray:
    """Shrink large images while keeping the aspect ratio."""
    height, width = image.shape[:2]
    scale = max_side / max(height, width)
    if scale >= 1:
        return image
    size = (int(width * scale), int(height * scale))
    return cv2.resize(image, size, interpolation=cv2.INTER_AREA)
