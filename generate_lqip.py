#!/usr/bin/env python3
"""
generate_lqip.py

Local, zero-CDN photo optimizer for GitHub Pages.
Scans assets/photos/ and generates three progressive tiers using Pillow:
  1. assets/photos/lqip/<stem>-lqip.jpg    — tiny blurred placeholder (~1 KB)
  2. assets/photos/thumbs/<stem>.webp      — crisp grid thumbnail (max 1000px, ~50–100 KB)
  3. assets/photos/display/<stem>.webp     — sharp lightbox photo (max 2200px, ~220–450 KB)
  4. assets/photos/manifest.json           — lightweight index with inline base64 LQIPs (0 extra requests!)

Usage:
    python generate_lqip.py          # Incremental (only processes new/updated photos)
    python generate_lqip.py --force  # Rebuild all outputs

Requirements:
    pip install pillow
"""
from PIL import Image, ImageFilter, ImageOps
from pathlib import Path
from typing import Optional
import argparse
import base64
import io
import json
import logging

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')

SRC_DIR = Path(__file__).parent / 'assets' / 'photos'
LQIP_DIR = SRC_DIR / 'lqip'
THUMBS_DIR = SRC_DIR / 'thumbs'
DISPLAY_DIR = SRC_DIR / 'display'
MANIFEST_PATH = SRC_DIR / 'manifest.json'

ALLOWED_EXT = {'.jpg', '.jpeg', '.png'}


def resize_max_edge(im: Image.Image, max_edge: int) -> Image.Image:
    w, h = im.size
    longest = max(w, h)
    if longest <= max_edge:
        return im.copy()
    scale = max_edge / longest
    return im.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.LANCZOS)


def to_rgb(im: Image.Image) -> Image.Image:
    return im if im.mode == 'RGB' else im.convert('RGB')


def is_up_to_date(src: Path, dest: Path, force: bool) -> bool:
    return (not force) and dest.exists() and dest.stat().st_mtime >= src.stat().st_mtime


def encode_lqip_data_uri(im: Image.Image, width: int = 40, quality: int = 38) -> str:
    tiny = resize_max_edge(im, width)
    blurred = to_rgb(tiny).filter(ImageFilter.GaussianBlur(radius=1.2))
    buf = io.BytesIO()
    blurred.save(buf, format='JPEG', quality=quality, optimize=True)
    b64 = base64.b64encode(buf.getvalue()).decode('ascii')
    return f'data:image/jpeg;base64,{b64}'


def process_photo(path: Path, force: bool = False) -> Optional[dict]:
    stem = path.stem
    lqip_path = LQIP_DIR / f'{stem}-lqip.jpg'
    thumb_path = THUMBS_DIR / f'{stem}.webp'
    display_path = DISPLAY_DIR / f'{stem}.webp'

    try:
        with Image.open(path) as raw:
            # Respect camera EXIF orientation so portrait photos never rotate sideways
            im = ImageOps.exif_transpose(raw)
            w, h = im.size

            # 1. Legacy LQIP file (kept for fallback compatibility)
            if not is_up_to_date(path, lqip_path, force):
                small = resize_max_edge(im, 64)
                blurred = to_rgb(small).filter(ImageFilter.GaussianBlur(radius=1.5))
                blurred.save(lqip_path, format='JPEG', quality=40, optimize=True)

            # 2. Grid WebP thumbnail (max 1000px — crisp on retina cards, ~100x smaller than raw camera JPG)
            if not is_up_to_date(path, thumb_path, force):
                thumb = to_rgb(resize_max_edge(im, 1000))
                thumb.save(thumb_path, format='WEBP', quality=80, method=5)
                logging.info('Thumb:   %s (%.0f KB)', thumb_path.name, thumb_path.stat().st_size / 1024)

            # 3. Lightbox WebP display copy (max 2200px — sharp full-screen viewing without 10MB camera files)
            if not is_up_to_date(path, display_path, force):
                display = to_rgb(resize_max_edge(im, 2200))
                display.save(display_path, format='WEBP', quality=86, method=5)
                logging.info('Display: %s (%.0f KB)', display_path.name, display_path.stat().st_size / 1024)

            # 4. Tiny inline base64 LQIP for zero-request instant blur-up via manifest.json
            lqip_uri = encode_lqip_data_uri(im)

            return {
                'thumb': f'thumbs/{stem}.webp',
                'display': f'display/{stem}.webp',
                'lqip': lqip_uri,
                'w': w,
                'h': h,
            }
    except Exception:
        logging.exception('ERROR processing %s', path)
        return None


def main():
    parser = argparse.ArgumentParser(description='Generate local WebP thumbnails, display images, and LQIP manifest.')
    parser.add_argument('--force', action='store_true', help='Regenerate all outputs even if up to date.')
    args = parser.parse_args()

    if not SRC_DIR.exists():
        logging.error('Source directory does not exist: %s', SRC_DIR)
        return

    for d in (LQIP_DIR, THUMBS_DIR, DISPLAY_DIR):
        d.mkdir(parents=True, exist_ok=True)

    files = sorted(p for p in SRC_DIR.iterdir() if p.suffix.lower() in ALLOWED_EXT and p.is_file())
    if not files:
        logging.info('No image files found in %s', SRC_DIR)
        return

    manifest = {}
    orig_bytes = 0
    thumb_bytes = 0

    for f in files:
        entry = process_photo(f, force=args.force)
        if entry:
            manifest[f.name] = entry
            orig_bytes += f.stat().st_size
            t_path = SRC_DIR / entry['thumb']
            if t_path.exists():
                thumb_bytes += t_path.stat().st_size

    MANIFEST_PATH.write_text(json.dumps(manifest, separators=(',', ':')), encoding='utf-8')
    logging.info(
        'Done! Wrote %s (%d photos). Grid payload: %.2f MB vs %.2f MB originals (%.1f%% smaller).',
        MANIFEST_PATH.name,
        len(manifest),
        thumb_bytes / (1024 * 1024),
        orig_bytes / (1024 * 1024),
        (1 - (thumb_bytes / orig_bytes)) * 100 if orig_bytes else 0,
    )


if __name__ == '__main__':
    main()
