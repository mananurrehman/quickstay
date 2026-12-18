"""Validate room photographs and save only normalized JPEGs."""
import re
from pathlib import Path
from uuid import uuid4

from flask import current_app
from PIL import Image, ImageOps


def root():
    return Path(current_app.config.get('ROOM_IMAGE_ROOT') or Path(current_app.static_folder) / 'images/rooms')


def save_photo(upload):
    if not upload or not upload.filename:
        return None
    upload.stream.seek(0, 2)
    if upload.stream.tell() > 5 * 1024 * 1024:
        raise ValueError('Choose a photo no larger than 5 MB.')
    upload.stream.seek(0)
    try:
        with Image.open(upload.stream, formats=('PNG', 'JPEG', 'WEBP')) as source:
            if source.width * source.height > 16000000 or getattr(source, 'is_animated', False):
                raise ValueError('Use a still photo up to 16 megapixels.')
            source.thumbnail((1800, 1800))
            photo = ImageOps.exif_transpose(source).convert('RGB')
            photo.info.clear()
    except (OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValueError('Choose a valid JPEG, PNG or WebP photo.') from exc

    filename = f'uploads/{uuid4().hex}.jpg'
    path = root() / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        photo.save(path, 'JPEG', quality=87, optimize=True)
    except OSError:
        path.unlink(missing_ok=True)
        raise
    return filename


def discard_photo(filename):
    if filename and re.fullmatch(r'uploads/[a-f0-9]{32}\.jpg', filename):
        try:
            (root() / filename).unlink(missing_ok=True)
        except OSError:
            current_app.logger.warning('Could not remove unused photo %s', filename)
