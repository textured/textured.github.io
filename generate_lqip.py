#!/usr/bin/env python3
"""
generate_lqip.py

Scans assets/photos for images and generates low-quality blurred thumbnails
into assets/photos/lqip/ using Pillow.

Usage:
    python generate_lqip.py

Requirements:
    pip install pillow

The script will create files named <original>-lqip.jpg next to originals in
assets/photos/lqip/. These are small (width=64) blurred JPEGs suitable for
use as LQIP placeholders.
"""
from PIL import Image, ImageFilter
from pathlib import Path
import logging

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')

SRC_DIR = Path(__file__).parent / 'assets' / 'photos'
OUT_DIR = SRC_DIR / 'lqip'
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Normalize extensions to lower-case and compare using suffix.lower()
ALLOWED_EXT = {'.jpg', '.jpeg', '.png'}

def make_lqip(path: Path, out_path: Path, width: int = 64, quality: int = 40):
    try:
        with Image.open(path) as im:
            # preserve aspect ratio
            w, h = im.size
            if w <= width:
                resized = im.copy()
            else:
                new_h = int((width / w) * h)
                resized = im.resize((width, new_h), Image.LANCZOS)

            # convert to RGB for consistent JPEG output
            if resized.mode != 'RGB':
                resized = resized.convert('RGB')

            # apply small blur to smooth artifacts at tiny sizes
            blurred = resized.filter(ImageFilter.GaussianBlur(radius=1.5))

            # ensure output directory exists (defensive)
            out_path.parent.mkdir(parents=True, exist_ok=True)

            # save as JPEG
            blurred.save(out_path, format='JPEG', quality=quality, optimize=True)
            # log the written file path (use str() to avoid relative_to() errors)
            logging.info('Wrote %s', str(out_path))
    except Exception:
        logging.exception('ERROR processing %s', path)

def main():
    if not SRC_DIR.exists():
        logging.error('Source directory does not exist: %s', SRC_DIR)
        return

    files = [p for p in SRC_DIR.iterdir() if p.suffix.lower() in ALLOWED_EXT and p.is_file()]
    if not files:
        logging.info('No image files found in %s', SRC_DIR)
        return

    for f in files:
        out_name = f.stem + '-lqip.jpg'
        out_path = OUT_DIR / out_name
        make_lqip(f, out_path)

if __name__ == '__main__':
    main()
