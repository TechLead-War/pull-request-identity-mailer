from __future__ import annotations
import os, sys
import httpx
from fastapi import HTTPException
sys.path.append(os.path.dirname(__file__))
from settings import API_URL, GITHUB_CLIENT_ID, GITHUB_CLIENT_SECRET, WEBHOOK_SECRET

async def exchange_code(code: str) -> str:
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(
            'https://github.com/login/oauth/access_token',
            headers={'Accept': 'application/json'},
            json={
                'client_id': GITHUB_CLIENT_ID,
                'client_secret': GITHUB_CLIENT_SECRET,
                'code': code,
                'redirect_uri': f'{API_URL}/auth/callback'
            }
        )
        resp.raise_for_status()
        token = resp.json().get('access_token')
        if not token:
            raise HTTPException(status_code=400, detail='OAuth exchange failed')
        return token

class GitHubClient:
    def __init__(self, token: str):
        self.client = httpx.AsyncClient(
            base_url='https://api.github.com', timeout=10.0,
            headers={
                'Authorization': f'Bearer {token}',
                'Accept': 'application/vnd.github+json',
                'User-Agent': 'gh-integration-min'
            }
        )

    async def request(self, method: str, url: str, **kwargs):
        resp = await self.client.request(method, url, **kwargs)
        if resp.status_code >= 400:
            detail = resp.json() if 'application/json' in resp.headers.get('content-type','') else resp.text
            raise HTTPException(status_code=resp.status_code, detail={'message': 'GitHub API error', 'body': detail})
        return resp

    async def user(self):
        return (await self.request('GET', '/user')).json()

    async def repos(self):
        repos, page, per = [], 1, 50
        while True:
            chunk = (await self.request('GET', '/user/repos', params={'visibility': 'all', 'per_page': per, 'page': page})).json()
            repos.extend(chunk)
            if len(chunk) < per:
                break
            page += 1
        return repos

    async def list_hooks(self, owner: str, repo: str):
        return (await self.request('GET', f'/repos/{owner}/{repo}/hooks')).json()

    async def create_hook(self, owner: str, repo: str):
        return (await self.request('POST', f'/repos/{owner}/{repo}/hooks', json={
            'config': {
                'url': f'{API_URL}/webhooks/github',
                'content_type': 'json',
                'secret': WEBHOOK_SECRET,
                'insecure_ssl': '0'
            },
            'events': ['pull_request']
        })).json()

    async def close(self):
        await self.client.aclose()

async def ensure_webhook(repo_full_name: str, token: str) -> int:
    gh = GitHubClient(token)
    owner, repo = repo_full_name.split('/')
    try:
        hooks = await gh.list_hooks(owner, repo)
        existing = next((h for h in hooks if h.get('config', {}).get('url') == f'{API_URL}/webhooks/github'), None)
        if existing:
            return existing['id']
        created = await gh.create_hook(owner, repo)
        return created['id']
    finally:
        await gh.close()
