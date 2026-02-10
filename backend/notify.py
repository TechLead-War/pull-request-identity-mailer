from __future__ import annotations
from typing import Dict, Any
import sqlite3, os, sys
import aiosmtplib
sys.path.append(os.path.dirname(__file__))
from settings import SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS, EMAIL_FROM, DB_PATH

class PubSub:
    def __init__(self):
        self._subs = {}
    def subscribe(self, event: str, fn):
        self._subs.setdefault(event, []).append(fn)
    async def publish(self, event: str, payload: Any):
        for fn in self._subs.get(event, []):
            await fn(payload)

pubsub = PubSub()

async def send_email(to: str, subject: str, text: str, html: str | None = None):
    if not SMTP_HOST:
        print('[mailer] SMTP not configured; skipping send')
        return
    message = f"From: {EMAIL_FROM}\nTo: {to}\nSubject: {subject}\n\n{text}"
    await aiosmtplib.send(message, hostname=SMTP_HOST, port=SMTP_PORT, username=SMTP_USER, password=SMTP_PASS, start_tls=True)

async def pr_email(event: Dict[str, Any]):
    repo = event['repo']
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        emails = [
            r['email']
            for r in conn.execute(
                'SELECT DISTINCT u.email FROM subscriptions s JOIN users u ON u.id = s.user_id WHERE repo_full_name = ?',
                (repo,),
            )
            if r['email']
        ]
    for email in emails:
        html = f"<p><strong>{event['sender']}</strong> opened PR <a href='{event['url']}'>#{event['number']}</a> on <strong>{repo}</strong></p><p>{event['title']}</p>"
        await send_email(email, f"[PR] {repo} #{event['number']}: {event['title']}", f"{event['sender']} opened PR #{event['number']} on {repo}: {event['title']}\n{event['url']}", html)

pubsub.subscribe('pull_request', pr_email)
