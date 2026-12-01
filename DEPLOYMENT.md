# Deployment Guide — JobPilot

**Created by CareerPlus+**

Free deployment, no card needed anywhere. Python standard library only —
no pip packages, no API keys, no environment variables required
(except `$PORT`, which Render sets automatically; locally it defaults to 8002).

## 1. Run locally

```bash
cd job-automation-agent
python3 server.py
# Open http://localhost:8002
```

Login with the demo account (demo-only — change it after your first login
in Account Settings, or delete it):

- Email: the demo account
- Password: (login details not published)

The SQLite database `jobs.db` is created and seeded automatically on first
run: demo user + demo profile (Siddartha Jamandla) + 8 seeded jobs, plus an
admin user (`the admin account (login details not published), demo-only — change or
remove it before sharing a live link; the Admin tab only appears for admins).

Theme: Light / Dark / System toggle in the header (saved in localStorage,
default Light). Sub-pages: Dashboard, Jobs, Analytics, Skill Gap, Profile,
Admin (admin only) via the top nav.
Registering a new account creates that user their own empty profile —
they fill in their own real skills; nothing is invented for them.

## 2. Deploy free on PythonAnywhere (recommended — free tier, no card)

PythonAnywhere's free tier serves Python apps only through WSGI, and this
project ships a ready `wsgi.py` for exactly that.

1. Create a free account at pythonanywhere.com (no card).
2. Upload this folder (Files tab, or `git clone` your repo in a Bash console):
   `server.py`, `wsgi.py`, `requirements.txt`, `public/`, `README.md`.
   Do **not** upload `jobs.db` — it is created fresh on first run.
3. Web tab → **Add a new web app** → choose **Manual configuration** →
   Python 3.11 (or newer).
4. Set **Source code** to the folder path, e.g.
   `/home/<your-username>/job-automation-agent`
5. Set the **WSGI configuration file** to
   `/home/<your-username>/job-automation-agent/wsgi.py`
   (open it and replace the generated Flask stub with the line
   `from wsgi import application` — this project's `wsgi.py` already
   exposes `application`).
6. Set the **Working directory** to the same folder.
7. Click **Reload**. Open your site at
   `https://<your-username>.pythonanywhere.com`.
8. Log in as the demo user, then change the demo password in
   Account Settings (or register your own account and use that).

Notes:
- The free tier sleeps after inactivity; the first visit after a while
  takes a few seconds to wake up. That is normal.
- Your site stays live as long as you log in to PythonAnywhere at least
  once every 3 months (free-tier rule); the dashboard warns you before expiry.
- Sessions are stored in SQLite (`sessions` table), so login survives
  reloads. The `ja_session` cookie is HttpOnly and lasts 7 days.

## 3. Deploy free on Render (alternative — free tier, no card)

1. Push this folder to a GitHub repo.
2. In the Render Dashboard → **New → Web Service** → pick the repo.
   Render reads `render.yaml` in this folder automatically:
   - Build: `pip install -r requirements.txt` (installs nothing — stdlib only)
   - Start: `python3 server.py` (reads `$PORT` from Render automatically)
3. Choose the **Free** plan and deploy. Your URL will be
   `https://jobpilot.onrender.com` (or similar).
4. Log in as the demo user and change the demo password, or register
   your own account.

Notes:
- Render's free tier also sleeps after inactivity (first visit is slow).
- Render's free filesystem is ephemeral: `jobs.db` resets on each deploy
  or restart. That means accounts/jobs created on Render free are lost on
  redeploy — the demo account is re-seeded automatically, so the product
  always boots working. For permanent data, use PythonAnywhere (above),
  whose files persist.

## 4. What runs where

| Piece | Technology |
|---|---|
| Frontend | Vanilla HTML/CSS/JS in `public/` (no framework, no CDN) |
| API | Python stdlib `http.server` in `server.py` |
| Auth | `users` + `sessions` tables; PBKDF2-HMAC-SHA256 password hashes, HttpOnly `ja_session` cookie, 7-day expiry |
| Data | SQLite `jobs.db` — `profile` (per user), `jobs` (shared catalogue + own scraped jobs), `job_status` (per-user pipeline) |
| WSGI | `wsgi.py` replays requests through the same `Handler` — zero duplicated logic |

## 5. Security notes (for a student project)

- Passwords are never stored in plain text (PBKDF2-HMAC-SHA256, 100,000
  iterations, per-user random salt). Change the demo password before
  sharing the live link with anyone.
- All `/api/*` routes except `/api/health` and the login/register
  endpoints require a valid session (401 otherwise).
- A user can only see the shared job catalogue plus their own scraped
  jobs — never another user's scraped jobs or pipeline.
- Cover letters, resume tips and interview prep use only that user's
  profile + the job's own facts. Nothing is invented.
