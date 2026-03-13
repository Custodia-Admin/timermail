"""
Standalone test: generate a single countdown GIF and save it to disk.
Run this to verify Pillow is working before starting the server.

Usage:
  python test_gif.py
  # Creates test_output.gif in the same directory
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from datetime import datetime, timezone, timedelta

# Inline the GIF generator so we don't need Flask running
from PIL import Image, ImageDraw, ImageFont
import io

def generate_test_gif():
    deadline = datetime.now(timezone.utc) + timedelta(hours=24)
    
    width, height = 400, 120
    bg_color = (26, 26, 46)
    text_color = (255, 255, 255)
    accent_color = (233, 69, 96)

    now = datetime.now(timezone.utc)
    delta = deadline - now
    total_seconds = max(0, int(delta.total_seconds()))

    frames = []
    for i in range(5):  # Just 5 frames for test
        secs = max(0, total_seconds - i)
        days = secs // 86400
        hours = (secs % 86400) // 3600
        minutes = (secs % 3600) // 60
        seconds = secs % 60

        img = Image.new('RGB', (width, height), color=bg_color)
        draw = ImageDraw.Draw(img)

        try:
            font_large = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 40)
            font_small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 12)
        except (IOError, OSError):
            font_large = ImageFont.load_default()
            font_small = font_large

        segments = [(days, "DAYS"), (hours, "HRS"), (minutes, "MIN"), (seconds, "SEC")]
        box_width = width // 4

        for idx, (val, unit) in enumerate(segments):
            bx = idx * box_width
            bcx = bx + box_width // 2

            num_str = f"{val:02d}"
            bbox = draw.textbbox((0,0), num_str, font=font_large)
            nw, nh = bbox[2]-bbox[0], bbox[3]-bbox[1]
            draw.text((bcx - nw//2, 25), num_str, fill=accent_color, font=font_large)

            ubbox = draw.textbbox((0,0), unit, font=font_small)
            uw = ubbox[2]-ubbox[0]
            draw.text((bcx - uw//2, 85), unit, fill=text_color, font=font_small)

        frames.append(img)

    output_path = os.path.join(os.path.dirname(__file__), "test_output.gif")
    frames[0].save(output_path, format='GIF', save_all=True,
                   append_images=frames[1:], loop=0, duration=1000)
    print(f"✅ Success! GIF saved to: {output_path}")
    print(f"   Size: {os.path.getsize(output_path)} bytes")
    return output_path

if __name__ == '__main__':
    generate_test_gif()
