"""Validate raster photographs and persist the original bytes, not a file path."""
from io import BytesIO
from PIL import Image, UnidentifiedImageError

MAX_PHOTO_BYTES = 5 * 1024 * 1024
MAX_PHOTO_PIXELS = 25_000_000
PHOTO_TYPES = {'JPEG': 'image/jpeg', 'PNG': 'image/png', 'WEBP': 'image/webp',
               'GIF': 'image/gif', 'AVIF': 'image/avif'}


def read_photo(upload):
    """Return (bytes, MIME) for a supported, validated image."""
    upload.seek(0)
    try:
        data = upload.read(MAX_PHOTO_BYTES + 1)
    finally:
        upload.seek(0)
    if not data or len(data) > MAX_PHOTO_BYTES:
        raise ValueError('Choose a non-empty image of 5 MB or less.')
    try:
        with Image.open(BytesIO(data)) as image:
            mime = PHOTO_TYPES.get(image.format)
            if not mime:
                raise ValueError('Choose a JPEG, PNG, WebP, GIF or AVIF image.')
            if image.width * image.height > MAX_PHOTO_PIXELS:
                raise ValueError('Image resolution is too large (maximum 25 megapixels).')
            image.verify()
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValueError('The selected file is not a valid image.') from exc
    return data, mime
