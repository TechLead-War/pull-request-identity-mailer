# GitHub PR Notifier (Minimal)

## Backend
Location: `backend/`
Run:
```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
# edit backend/.env with your GitHub + SMTP values
uvicorn app:app --reload --port 8000
```
OAuth callback in GitHub: `http://localhost:8000/auth/callback`

## Frontend (React)
```bash
cd frontend
cp .env.example .env   # set VITE_API_URL=http://localhost:8000
npm install
npm run dev   # http://localhost:5173
```

## Env vars (backend)
File: `backend/.env` (pre-filled placeholders). Keys:
`GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`, `JWT_SECRET`, `APP_URL`, `API_URL`, `WEBHOOK_SECRET`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`, `EMAIL_FROM`

## Postman
A Postman collection is provided at `postman_collection.json` for quick testing of auth, profile, repos, subscriptions, and webhook endpoints.
