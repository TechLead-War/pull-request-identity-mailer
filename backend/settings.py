from __future__ import annotations
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).with_name('.env'))

APP_URL = os.getenv('APP_URL', 'http://localhost:5173')
API_URL = os.getenv('API_URL', 'http://localhost:8000')
GITHUB_CLIENT_ID = os.getenv('GITHUB_CLIENT_ID', '')
GITHUB_CLIENT_SECRET = os.getenv('GITHUB_CLIENT_SECRET', '')
WEBHOOK_SECRET = os.getenv('WEBHOOK_SECRET', 'webhook-secret')
JWT_SECRET = os.getenv('JWT_SECRET', 'dev-secret')
SMTP_HOST = os.getenv('SMTP_HOST')
SMTP_PORT = int(os.getenv('SMTP_PORT', '587'))
SMTP_USER = os.getenv('SMTP_USER')
SMTP_PASS = os.getenv('SMTP_PASS')
EMAIL_FROM = os.getenv('EMAIL_FROM', 'GitHub Alerts <noreply@example.com>')
DB_PATH = Path(__file__).with_name('data.db')
