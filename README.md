# ⏱️ TimerMail — Email Countdown Timer SaaS

Animated GIF countdown timers that work inside Gmail, Outlook, Apple Mail, and every major email client.

## What It Does

1. User visits the landing page → clicks "Create Timer"
2. Picks a deadline, customizes colors/size, sets a label
3. Gets an embed URL like `https://yourdomain.com/timer/abc123.gif`
4. Pastes the `<img>` tag into Mailchimp, Klaviyo, or any ESP
5. Every time a recipient opens the email → they see a **live countdown**

Free tier shows a small "TimerMail.io" watermark. Paid removes it.

---

## Quick Start (Local)

### Requirements
- Python 3.9+
- pip

### Install & Run

```bash
cd /root/.openclaw/workspace/products/email-timer

# Install dependencies
pip install -r requirements.txt

# Run the server
python app.py
```

Server starts at: **http://localhost:5000**

### Pages
| URL | Description |
|-----|-------------|
| `http://localhost:5000/` | Landing page |
| `http://localhost:5000/create` | Timer builder |
| `http://localhost:5000/timer/<id>.gif` | Live countdown GIF |
| `http://localhost:5000/preview/<id>` | Preview + embed code |

---

## How GIF Generation Works

- **Per-request generation**: Every `GET /timer/<id>.gif` regenerates the GIF server-side
- **Multi-frame fallback**: Each GIF contains 30 frames (1 frame/second) so it animates even in Outlook, which doesn't re-fetch images
- **No caching**: Response headers force no-cache so email clients that do re-fetch always get fresh frames
- **Expired state**: After the deadline, the GIF shows "EXPIRED" instead of a countdown

## Email Client Compatibility

| Client | Method | Works? |
|--------|--------|--------|
| Gmail | Re-fetches on open | ✅ Live countdown |
| Apple Mail | Re-fetches on open | ✅ Live countdown |
| Outlook 2019+ | Plays embedded GIF frames | ✅ Shows ~30s animation |
| Outlook (older) | Shows first frame only | ✅ Shows correct time at send |
| iOS Mail | Re-fetches | ✅ Live countdown |
| Android Gmail | Re-fetches | ✅ Live countdown |

## Embed Code Examples

**Mailchimp** (paste into HTML block):
```html
<img src="https://yourdomain.com/timer/abc123.gif" alt="Sale ends in..." width="400" style="display:block;max-width:100%;border:0;" mc:edit="timer_image">
```

**Klaviyo** (drag HTML block, paste):
```html
<img src="https://yourdomain.com/timer/abc123.gif" alt="Sale ends in..." width="400" style="display:block;max-width:100%;">
```

## API

### Create a timer
```
POST /api/timer
Content-Type: application/json

{
  "deadline_utc": "2026-03-20T18:00:00Z",
  "label": "Sale Ends In",
  "bg_color": "#1a1a2e",
  "text_color": "#ffffff",
  "accent_color": "#e94560",
  "width": 400,
  "height": 120
}
```

Response:
```json
{
  "id": "abc123",
  "gif_url": "http://localhost:5000/timer/abc123.gif",
  "embed_html": "<img src=\"...\" ...>",
  "preview_url": "http://localhost:5000/preview/abc123"
}
```

---

## Stripe Integration (stub)

The `/webhook/stripe` endpoint is ready for Stripe webhooks:
- `checkout.session.completed` → upgrade user to Pro (remove watermark)
- `customer.subscription.deleted` → downgrade back to free

To activate:
1. Add your Stripe keys to `.env`
2. Implement the TODO sections in `app.py`
3. Configure the webhook URL in your Stripe dashboard

---

## Deploy to Production

### Fly.io (fast)
```bash
fly launch
fly deploy
```

### Railway / Render
Upload the folder, set `python app.py` as the start command.

### Environment Variables
| Variable | Description |
|----------|-------------|
| `PORT` | Port to listen on (default: 5000) |
| `STRIPE_SECRET_KEY` | Stripe secret key (optional) |
| `STRIPE_WEBHOOK_SECRET` | Stripe webhook signing secret |

---

## Roadmap

- [ ] User accounts / authentication
- [ ] Stripe billing (remove watermark on Pro)
- [ ] Timer analytics (open count)
- [ ] Custom domain support
- [ ] More themes (minimal, holiday, etc.)
- [ ] Team/agency plan

---

## Tech Stack

- **Backend**: Python + Flask
- **GIF generation**: Pillow (PIL)
- **Database**: SQLite (upgrade to PostgreSQL for production)
- **Frontend**: Vanilla HTML/CSS/JS (no build step needed)
