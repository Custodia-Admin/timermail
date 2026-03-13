"""
TimerMail - Email Countdown Timer SaaS
Generates animated GIF countdown timers for embedding in marketing emails.
"""

from flask import Flask, request, jsonify, render_template, send_file, redirect, url_for
import sqlite3
import os
import io
import uuid
import json
from datetime import datetime, timezone
from PIL import Image, ImageDraw, ImageFont
import pytz

app = Flask(__name__)
DB_PATH = os.environ.get('DB_PATH', os.path.join(os.path.dirname(__file__), "timers.db"))
FONT_PATH = None  # Will use default PIL font


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS timers (
            id TEXT PRIMARY KEY,
            deadline_utc TEXT NOT NULL,
            label TEXT DEFAULT 'Time Remaining',
            bg_color TEXT DEFAULT '#1a1a2e',
            text_color TEXT DEFAULT '#ffffff',
            accent_color TEXT DEFAULT '#e94560',
            width INTEGER DEFAULT 400,
            height INTEGER DEFAULT 120,
            watermark INTEGER DEFAULT 1,
            created_at TEXT DEFAULT (datetime('now')),
            user_id TEXT DEFAULT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            email TEXT UNIQUE,
            stripe_customer_id TEXT,
            plan TEXT DEFAULT 'free',
            created_at TEXT DEFAULT (datetime('now'))
        )
    """)
    conn.commit()
    conn.close()


def hex_to_rgb(hex_color):
    hex_color = hex_color.lstrip('#')
    return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))


def generate_countdown_gif(timer_config):
    """Generate an animated GIF showing the current countdown state.
    
    For email compatibility, we generate a multi-frame GIF showing the
    countdown for the next ~30 seconds so it animates even in Outlook.
    For live clients (Gmail, Apple Mail), the server re-generates each request.
    """
    deadline_str = timer_config['deadline_utc']
    label = timer_config.get('label', 'Time Remaining')
    bg_color = hex_to_rgb(timer_config.get('bg_color', '#1a1a2e'))
    text_color = hex_to_rgb(timer_config.get('text_color', '#ffffff'))
    accent_color = hex_to_rgb(timer_config.get('accent_color', '#e94560'))
    width = int(timer_config.get('width', 400))
    height = int(timer_config.get('height', 120))
    show_watermark = bool(timer_config.get('watermark', True))

    # Clamp dimensions
    width = max(200, min(width, 600))
    height = max(80, min(height, 200))

    # Parse deadline
    deadline = datetime.fromisoformat(deadline_str.replace('Z', '+00:00'))
    if deadline.tzinfo is None:
        deadline = deadline.replace(tzinfo=timezone.utc)

    now = datetime.now(timezone.utc)
    delta = deadline - now
    total_seconds = max(0, int(delta.total_seconds()))

    # Generate frames: current moment + 29 more seconds (30 frames, 1fps)
    # This ensures basic animation even in email clients that don't re-fetch
    num_frames = min(30, total_seconds + 1) if total_seconds > 0 else 1

    frames = []
    durations = []

    for i in range(num_frames):
        secs = max(0, total_seconds - i)
        days = secs // 86400
        hours = (secs % 86400) // 3600
        minutes = (secs % 3600) // 60
        seconds = secs % 60

        img = Image.new('RGB', (width, height), color=bg_color)
        draw = ImageDraw.Draw(img)

        # Try to load a nicer font, fall back to default
        try:
            font_large = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 
                                            int(height * 0.35))
            font_small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                                            int(height * 0.12))
            font_label = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                                            int(height * 0.10))
        except (IOError, OSError):
            font_large = ImageFont.load_default()
            font_small = font_large
            font_label = font_large

        if secs <= 0:
            # Expired state
            expired_text = "EXPIRED"
            bbox = draw.textbbox((0, 0), expired_text, font=font_large)
            tw = bbox[2] - bbox[0]
            th = bbox[3] - bbox[1]
            draw.text(((width - tw) // 2, (height - th) // 2), expired_text, 
                      fill=accent_color, font=font_large)
        else:
            # Draw label
            label_bbox = draw.textbbox((0, 0), label, font=font_label)
            lw = label_bbox[2] - label_bbox[0]
            label_y = int(height * 0.06)
            draw.text(((width - lw) // 2, label_y), label, fill=text_color, font=font_label)

            # Draw separator line
            sep_y = int(height * 0.22)
            draw.line([(width // 4, sep_y), (3 * width // 4, sep_y)], fill=accent_color, width=1)

            # Draw countdown boxes
            # Show: DD  HH  MM  SS
            segments = [
                (days, "DAYS"),
                (hours, "HRS"),
                (minutes, "MIN"),
                (seconds, "SEC"),
            ]

            box_margin = int(width * 0.04)
            usable_width = width - 2 * box_margin
            box_width = usable_width // 4
            box_top = int(height * 0.26)
            box_height = int(height * 0.6)

            for idx, (val, unit) in enumerate(segments):
                bx = box_margin + idx * box_width
                bcx = bx + box_width // 2

                # Box background
                pad = int(box_width * 0.08)
                draw.rectangle([bx + pad, box_top, bx + box_width - pad, box_top + box_height],
                                fill=tuple(max(0, c - 20) for c in bg_color))

                # Number
                num_str = f"{val:02d}"
                num_bbox = draw.textbbox((0, 0), num_str, font=font_large)
                nw = num_bbox[2] - num_bbox[0]
                nh = num_bbox[3] - num_bbox[1]
                num_y = box_top + int(box_height * 0.12)
                draw.text((bcx - nw // 2, num_y), num_str, fill=accent_color, font=font_large)

                # Unit label
                unit_bbox = draw.textbbox((0, 0), unit, font=font_small)
                uw = unit_bbox[2] - unit_bbox[0]
                unit_y = box_top + box_height - int(height * 0.18)
                draw.text((bcx - uw // 2, unit_y), unit, fill=text_color, font=font_small)

        # Watermark
        if show_watermark:
            wm_text = "TimerMail.io"
            try:
                wm_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                                             max(8, int(height * 0.08)))
            except (IOError, OSError):
                wm_font = ImageFont.load_default()
            wm_bbox = draw.textbbox((0, 0), wm_text, font=wm_font)
            wm_w = wm_bbox[2] - wm_bbox[0]
            wm_color = tuple(min(255, c + 60) for c in bg_color)
            draw.text((width - wm_w - 4, height - wm_bbox[3] - 2), wm_text, 
                      fill=wm_color, font=wm_font)

        frames.append(img)
        durations.append(1000)  # 1 second per frame

    # Save as animated GIF
    output = io.BytesIO()
    if len(frames) == 1:
        frames[0].save(output, format='GIF', optimize=False)
    else:
        frames[0].save(
            output,
            format='GIF',
            save_all=True,
            append_images=frames[1:],
            loop=0,
            duration=durations,
            optimize=False
        )
    output.seek(0)
    return output


# ── Routes ──────────────────────────────────────────────────────────────────

@app.route('/')
def landing():
    return render_template('landing.html')


@app.route('/create')
def create():
    return render_template('builder.html')


@app.route('/api/timer', methods=['POST'])
def create_timer():
    data = request.get_json()
    if not data or not data.get('deadline_utc'):
        return jsonify({'error': 'deadline_utc is required'}), 400

    timer_id = str(uuid.uuid4()).replace('-', '')[:16]

    # Validate deadline
    try:
        deadline = datetime.fromisoformat(data['deadline_utc'].replace('Z', '+00:00'))
    except ValueError:
        return jsonify({'error': 'Invalid deadline format. Use ISO 8601.'}), 400

    conn = get_db()
    conn.execute("""
        INSERT INTO timers (id, deadline_utc, label, bg_color, text_color, accent_color,
                            width, height, watermark)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        timer_id,
        deadline.isoformat(),
        data.get('label', 'Time Remaining')[:50],
        data.get('bg_color', '#1a1a2e'),
        data.get('text_color', '#ffffff'),
        data.get('accent_color', '#e94560'),
        int(data.get('width', 400)),
        int(data.get('height', 120)),
        1  # Always watermark on free tier
    ))
    conn.commit()
    conn.close()

    base_url = request.host_url.rstrip('/')
    gif_url = f"{base_url}/timer/{timer_id}.gif"
    return jsonify({
        'id': timer_id,
        'gif_url': gif_url,
        'embed_html': f'<img src="{gif_url}" alt="Countdown Timer" width="{data.get("width", 400)}" style="display:block;max-width:100%;">',
        'preview_url': f"{base_url}/preview/{timer_id}"
    })


@app.route('/timer/<timer_id>.gif')
def serve_gif(timer_id):
    conn = get_db()
    row = conn.execute("SELECT * FROM timers WHERE id = ?", (timer_id,)).fetchone()
    conn.close()

    if not row:
        return 'Timer not found', 404

    config = dict(row)
    gif_bytes = generate_countdown_gif(config)

    response = send_file(gif_bytes, mimetype='image/gif')
    # No caching — always fresh
    response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate, max-age=0'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'
    return response


@app.route('/preview/<timer_id>')
def preview(timer_id):
    conn = get_db()
    row = conn.execute("SELECT * FROM timers WHERE id = ?", (timer_id,)).fetchone()
    conn.close()
    if not row:
        return 'Timer not found', 404
    
    base_url = request.host_url.rstrip('/')
    gif_url = f"{base_url}/timer/{timer_id}.gif"
    width = row['width']
    embed_html = f'&lt;img src="{gif_url}" alt="Countdown Timer" width="{width}" style="display:block;max-width:100%;"&gt;'
    
    return render_template('preview.html', timer=dict(row), gif_url=gif_url, 
                           embed_html=embed_html, raw_embed=f'<img src="{gif_url}" alt="Countdown Timer" width="{width}" style="display:block;max-width:100%;">')


# ── Stripe webhook stub ──────────────────────────────────────────────────────

@app.route('/webhook/stripe', methods=['POST'])
def stripe_webhook():
    """Stub for Stripe webhook. Wire up with real keys when ready."""
    payload = request.get_json()
    event_type = payload.get('type', '')
    
    if event_type == 'checkout.session.completed':
        # TODO: Upgrade user to paid plan, set watermark=0 on their timers
        pass
    elif event_type == 'customer.subscription.deleted':
        # TODO: Downgrade user back to free
        pass
    
    return jsonify({'received': True})


if __name__ == '__main__':
    init_db()
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=True)
