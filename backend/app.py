from __future__ import annotations
import hmac, hashlib, jwt
import os, sys
from typing import Dict, Any
from fastapi import FastAPI, Depends, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse, JSONResponse

# ensure imports work when run as a script
sys.path.append(os.path.dirname(__file__))

from settings import APP_URL, API_URL, JWT_SECRET, WEBHOOK_SECRET, GITHUB_CLIENT_ID
from db import init_db, get_db
from github_client import GitHubClient, exchange_code, ensure_webhook
from notify import pubsub

app = FastAPI(title="GitHub PR Notifier")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[APP_URL],
    allow_credentials=True,
    allow_methods=['*'],
    allow_headers=['*']
)
init_db()

# Dependencies
async def get_user(request: Request, conn=Depends(get_db)):
    """Resolve the authenticated user from session cookie or bearer token."""
    token = request.cookies.get('session') or (request.headers.get('Authorization') or '').replace('Bearer ', '')
    if not token:
        raise HTTPException(status_code=401, detail='Unauthorized')
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=['HS256'])
    except Exception:
        raise HTTPException(status_code=401, detail='Invalid token')
    row = conn.execute(
        'SELECT id, github_id, login, access_token FROM users WHERE id = ?',
        (payload['user_id'],)
    ).fetchone()
    if not row:
        raise HTTPException(status_code=401, detail='User not found')
    return row


@app.get('/auth/login')
async def auth_login():
    url = (
        'https://github.com/login/oauth/authorize'
        f'?client_id={GITHUB_CLIENT_ID}'
        f'&redirect_uri={API_URL}/auth/callback'
        '&scope=repo read:user user:email admin:repo_hook'
    )
    return RedirectResponse(url)

@app.get('/auth/callback')
async def auth_callback(code: str, response: Response, conn=Depends(get_db)):
    token = await exchange_code(code)
    gh = GitHubClient(token)
    profile = await gh.user()
    existing = conn.execute('SELECT id FROM users WHERE github_id = ?', (str(profile['id']),)).fetchone()
    if existing:
        conn.execute('UPDATE users SET access_token = ?, login = ?, avatar_url = ?, email = ? WHERE id = ?',
                     (token, profile['login'], profile.get('avatar_url'), profile.get('email'), existing['id']))
        user_id = existing['id']
    else:
        cur = conn.execute('INSERT INTO users (github_id, login, access_token, avatar_url, email) VALUES (?, ?, ?, ?, ?)',
                           (str(profile['id']), profile['login'], token, profile.get('avatar_url'), profile.get('email')))
        user_id = cur.lastrowid
    conn.commit()
    await gh.close()
    session = jwt.encode({'user_id': user_id}, JWT_SECRET, algorithm='HS256')
    resp = RedirectResponse(url=f'{APP_URL}/app')
    resp.set_cookie('session', session, httponly=True, samesite='lax')
    return resp

@app.post('/auth/logout')
async def auth_logout(response: Response):
    response.delete_cookie('session')
    return {'ok': True}

@app.get('/api/me')
async def api_me(user=Depends(get_user)):
    gh = GitHubClient(user['access_token'])
    data = await gh.user()
    await gh.close()
    return data

@app.get('/api/repos')
async def api_repos(user=Depends(get_user)):
    gh = GitHubClient(user['access_token'])
    repos = await gh.repos()
    await gh.close()
    return [{
        'id': r['id'], 'name': r['name'], 'full_name': r['full_name'], 'description': r.get('description'), 'private': r.get('private', False)
    } for r in repos]

@app.get('/api/subscriptions')
async def api_subscriptions(user=Depends(get_user), conn=Depends(get_db)):
    rows = conn.execute('SELECT repo_full_name FROM subscriptions WHERE user_id = ?', (user['id'],)).fetchall()
    return [r['repo_full_name'] for r in rows]

@app.post('/api/subscribe')
async def api_subscribe(payload: Dict[str, str], user=Depends(get_user), conn=Depends(get_db)):
    repo = payload.get('repoFullName')
    if not repo:
        raise HTTPException(status_code=400, detail='repoFullName required')
    await ensure_webhook(repo, user['access_token'])
    conn.execute('INSERT OR IGNORE INTO subscriptions (user_id, repo_full_name) VALUES (?, ?)', (user['id'], repo))
    conn.commit()
    return {'ok': True}

@app.post('/api/unsubscribe')
async def api_unsubscribe(payload: Dict[str, str], user=Depends(get_user), conn=Depends(get_db)):
    repo = payload.get('repoFullName')
    if not repo:
        raise HTTPException(status_code=400, detail='repoFullName required')
    cur = conn.execute('DELETE FROM subscriptions WHERE user_id = ? AND repo_full_name = ?', (user['id'], repo))
    conn.commit()
    if cur.rowcount == 0:
        raise HTTPException(status_code=404, detail='Not subscribed')
    return {'ok': True}

@app.post('/webhooks/github')
async def github_webhook(request: Request):
    raw = await request.body()
    signature = request.headers.get('X-Hub-Signature-256')
    expected = 'sha256=' + hmac.new(WEBHOOK_SECRET.encode(), raw, hashlib.sha256).hexdigest()
    if not signature or not hmac.compare_digest(signature, expected):
        raise HTTPException(status_code=401, detail='Invalid signature')
    payload = await request.json()
    if payload.get('pull_request'):
        pr = payload['pull_request']
        repo = payload['repository']['full_name']
        await pubsub.publish('pull_request', {
            'repo': repo,
            'title': pr.get('title'),
            'number': pr.get('number'),
            'url': pr.get('html_url'),
            'sender': payload.get('sender', {}).get('login', '')
        })
    return {'ok': True}

@app.exception_handler(Exception)
async def on_error(request: Request, exc: Exception):
    print(f"[error] {request.method} {request.url.path}: {exc}")
    return JSONResponse(status_code=500, content={'detail': 'Server error'})



if __name__ == '__main__':
    import uvicorn
    uvicorn.run('app:app', host='0.0.0.0', port=8000, reload=True)
