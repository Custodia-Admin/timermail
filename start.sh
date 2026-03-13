#!/bin/bash
# TimerMail startup script

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "📦 Installing dependencies..."
pip install -r requirements.txt -q

echo "🚀 Starting TimerMail on http://localhost:5000"
python app.py
