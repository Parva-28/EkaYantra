"""Decode supported images and bound the size of saved model inputs."""
from base64 import b64decode
from binascii import Error as Base64Error
from io import BytesIO
from math import sqrt

from PIL import Image, ImageOps

MODEL_IMAGE_PIXELS = 4_194_304
MAX_UPLOAD_PIXELS = 32_000_000


def decode_image_png(encoded, *, max_input_pixels=MODEL_IMAGE_PIXELS):
    invalid = "Choose a readable PNG, JPEG or WebP image."
    if not isinstance(encoded, str) or not encoded or len(encoded) > 16_000_000:
        raise ValueError(invalid)
    try:
        image = Image.open(BytesIO(b64decode(encoded, validate=True)), formats=["JPEG", "PNG", "WEBP"])
    except Image.DecompressionBombError:
        raise ValueError(f"Image resolution exceeds {max_input_pixels:,} pixels.") from None
    except (Base64Error, OSError, ValueError):
        raise ValueError(invalid) from None

    with image:
        if image.width * image.height > max_input_pixels:
            raise ValueError(f"Image resolution exceeds {max_input_pixels:,} pixels.")
        try:
            with ImageOps.exif_transpose(image) as upright:
                pixels = upright.width * upright.height
                if pixels > MODEL_IMAGE_PIXELS:
                    scale = sqrt(MODEL_IMAGE_PIXELS / pixels)
                    size = tuple(min(MODEL_IMAGE_PIXELS, max(1, int(side * scale))) for side in upright.size)
                    upright.thumbnail(size, Image.Resampling.LANCZOS)
                output = BytesIO()
                upright.convert("RGB").save(output, format="PNG")
                return output.getvalue()
        except (OSError, ValueError):
            raise ValueError(invalid) from None
