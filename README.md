# JobPilot — a full-stack product

**Created by CareerPlus+**

> **Live:** https://careerplusjobpilot.pythonanywhere.com/
> **GitHub:** https://github.com/Siddartha-Jamandla/CareerPlus-JobPilot
> **User manual:** see the *JobPilot User Manual* PDF delivered with this
> project — a complete step-by-step guide anyone can follow on their own
> (profile setup, finding jobs, Smart Score, cover letters, resume tips,
> interview prep, pipeline, skill gap, profile, admin, troubleshooting).

A complete full-stack product: users register and log in, each with their
own profile and job pipeline. It fetches real remote jobs, matches them to
your skills, generates cover letters from your real profile only, and tracks
your application pipeline — with zero pip dependencies and no API keys.

## Product overview

- **Auth (full-stack):** register / login / logout with PBKDF2-HMAC-SHA256
  password hashes and HttpOnly session cookies (7-day sessions).
  Seeded demo/admin accounts are locked unless JOBPILOT_DEMO_PASSWORD / JOBPILOT_ADMIN_PASSWORD env vars are set (30 Dec 2026 security fix); register your own account. Guests can browse jobs and use Check a Job without login.
- **Per-user data:** every user has their own profile (name, skills,
  experience, location, min salary, project) and their own pipeline
  (Saved → Applied → Interview → Offer / Rejected + notes). The job
  catalogue is shared, so live fetches benefit everyone; a user's own
  scraped jobs are private to them.
- **Landing page:** logged-out visitors see what the product does and a
  Get started button; logged-in users see the dashboard.
- **Sub-pages (hash routing, no reload):** Dashboard, Jobs, Check a Job,
  Analytics, Skill Gap, Profile, Admin — via the top nav (`#/dashboard`,
  `#/jobs`, `#/check-job`, `#/analytics`, `#/skill-gap`, `#/profile`,
  `#/admin`). Dashboard shows stats + top 5 Smart Score jobs + today's
  digest. Jobs adds sort by Smart Score / Trust Score / newest / salary /
  match %.
- **Profile page:** account details (name, email, member since), profile
  skills, min salary, location, key project, pipeline stats, edit profile,
  change display name/password, and delete-my-account (danger zone).
- **Admin panel (admin only):** platform stats, user list, make/remove
  admin, delete users (never self, never the demo user). The Admin tab is
  hidden from non-admins and every admin endpoint returns 403 for them.
  A seeded admin account exists; its login details are not published here.
- **Theme control:** Light / Dark / System in the header on every page.
  Saved in localStorage, System follows `prefers-color-scheme`, applied
  before first paint. Default: Light.
- **Mobile responsive:** nav scrolls horizontally on small screens, header
  stacks, stats 2 then 1 column, job cards single column, filters and
  forms stack, buttons go full-width, modal fits mobile, no horizontal
  overflow (breakpoints 900px / 560px).
- **Account settings:** change display name, change password.
- **Trust Score (Scam Shield):** every job gets a 0–100 genuineness
  score beside its Smart Score, with red flags explained in simple words
  (fee/deposit asked, WhatsApp-only contact, personal-email contact,
  pay far above market for the role, vague company, pressure language,
  guaranteed-job claims, documents asked upfront, unrealistic openings).
  Rule-based, no API keys. Jobs can be sorted by Trust Score, the
  dashboard/digest and CSV export include it, and Analytics shows the
  average Trust Score plus how many jobs look risky (under 50).
- **Check a Job (public, no login):** anyone can paste a job post — for
  example a WhatsApp or Instagram forward — plus an optional company
  name/link, and get a Trust Score with red flags, good signs and plain
  advice. Shown on the landing page for visitors and as a nav page when
  logged in. Pasted text is checked in memory only: never stored, never
  sent anywhere.
- **Features:** 4 job sources, Smart Score, Trust Score, Check a Job,
  Skill Gap panel, resume tips, interview prep, 3 cover-letter styles,
  CSV export, daily digest.

## How to use it (the short version)

1. Sign in (or create an account). The demo account already has a profile:
   Siddartha Jamandla, 2nd-year B.Tech AI & ML student, skills Python, C,
   C++, Java, JavaScript, SQL, HTML5, CSS3, DSA, OOP, Git, GitHub.
2. **Set up your profile first** (Profile page) — your real skills,
   experience level, preferred location, minimum salary and key project.
   Only use real facts; never claim a skill you do not have.
3. On the Jobs page press **Fetch live jobs** — jobs arrive from Remotive,
   Arbeitnow, RemoteOK and Jobicy. Or paste any job URL in **Scrape job**.
4. Read the jobs top-down by **Smart Score** (60% skill match + 20%
   salary fit + 10% recency + 10% location fit) and check the **Trust
   Score** beside it — under 50 means scam red flags were found, so read
   them before applying. Open a job to see matched and missing skills.
   Got a job forward on WhatsApp? Paste it into **Check a Job** first —
   no login needed.
5. For a job you like: **Cover letter** (Short / Detailed / Email),
   **Resume Tips** (including what NOT to claim), **Interview Prep**
   (5 likely questions + a tip each).
6. Move it through your pipeline: Saved → Applied → Interview → Offer /
   Rejected, with notes. Check **Skill Gap** weekly and **Analytics** to
   see where you stand. **Export CSV** any time; **Today's Digest** on the
   Dashboard shows new jobs and your top 5 each morning.

A full step-by-step guide is in the JobPilot User Manual PDF.

## Architecture

```
Vanilla JS frontend (public/index.html + app.js + styles.css)
        │  fetch() with session cookie
        ▼
Python stdlib REST API (server.py, http.server + sqlite3 + urllib)
        │  SQL
        ▼
SQLite (jobs.db): users, sessions, profile (per user),
                  jobs (shared catalogue + own scraped jobs),
                  job_status (per-user pipeline)
```

Auth flow: `POST /api/auth/register` or `/api/auth/login` → server creates
a session row and sets an HttpOnly `ja_session` cookie (7 days) → every
other `/api/*` call checks the cookie and returns 401 without it →
`DELETE /api/auth/delete-account` removes the user, their profile and
their pipeline. Admin: `GET /api/admin/stats`, `GET /api/admin/users`,
`POST /api/admin/users/{id}/make-admin|remove-admin|delete` — 403 unless
the caller is admin. `GET /api/profile/summary` powers the Profile page. →
`POST /api/auth/logout` deletes the session and clears the cookie.
`/api/health` stays public.

## Deployment

See [DEPLOYMENT.md](DEPLOYMENT.md) — step-by-step free deployment (no card)
on **PythonAnywhere** (recommended, data persists) and **Render** (free tier,
`render.yaml` included). `wsgi.py` is the PythonAnywhere WSGI entry point.
Local run: `python3 server.py` → http://localhost:8002.

## What is new

- **Trust Score (Scam Shield) + Check a Job:** every job now shows a
  0–100 Trust Score beside its Smart Score, with scam red flags in simple
  words; anyone can paste a WhatsApp/Instagram job forward on the public
  Check a Job page (no login) and get the same check. Rule-based, free,
  pasted text never stored.
- **4 job sources** (was 2): Remotive, Arbeitnow, **RemoteOK, Jobicy** — all free, no key.
- **Smart Score** ranking (was plain match %): `60% skill match + 20% salary fit + 10% recency + 10% remote/location fit`. Both `match_pct` and `smart_score` are returned; jobs sort by Smart Score.
- **Skill Gap panel**: in-demand skills live jobs ask for that are not on your profile, with 2 free learning links each (python.org, freeCodeCamp, MDN, W3Schools, Coursera, Git docs, etc.).
- **Resume Tips + Interview Prep** per job, built only from profile + job facts.
- **Cover-letter variants**: `short`, `detailed` (default, v1 behaviour), `email`.
- **CSV export** of the pipeline and a **daily digest** (new jobs, top 5, old jobs, applied count).
- Salary filter in the UI, Smart Score badge on every job card.

## How the agent works

1. **Profile** — your real skills, experience level, preferred location and
   minimum salary are stored in SQLite (single row, editable in the UI).
2. **Fetch (agentic step)** — on demand, the server calls four free, no-key
   public job APIs and stores new jobs in SQLite, de-duplicated by URL:
   - Remotive — `https://remotive.com/api/remote-jobs`
   - Arbeitnow — `https://www.arbeitnow.com/api/job-board-api`
   - RemoteOK — `https://remoteok.com/api` (JSON list; items have `position`, `company`, `salary_min`/`salary_max`, `url`, `date`, `description`)
   - Jobicy — `https://jobicy.com/api/v2/remote-jobs` (`{"jobs": [...]}` with `jobTitle`, `companyName`, `jobGeo`, `pubDate`, `url`, `jobDescription`)

   If all are unreachable (offline), the 8 seeded jobs keep everything working.
3. **Scraper tool** — paste any job URL; the server fetches the page and extracts
   the title/company from `<title>` / Open Graph meta tags, then saves it as a job.
4. **Smart Score** — for every job, each profile skill is checked (regex,
   word-boundary aware — e.g. `Java` does not match `JavaScript`) against the
   job title + description. `match % = matched skills ÷ total profile skills`.
   Then:
   - **Salary fit (20%)**: salary string parsed to a monthly ₹ amount
     (`₹15,000/month` as-is; `$50,000/year` ÷ 12 × ₹83). 100 if at/above your
     minimum salary, proportional below it, 50 (neutral) if no salary listed.
   - **Recency (10%)**: ≤7 days = 100, ≤14 = 90, ≤30 = 75, ≤60 = 50, ≤90 = 25, older = 10, no date = 50.
   - **Location fit (10%)**: Remote = 100 (remote-first profile), Hybrid = 70, India/Hyderabad = 60, Worldwide = 80, other = 50.
   - `smart_score = 0.6×match + 0.2×salary + 0.1×recency + 0.1×location`, rounded to 1 decimal. Jobs are ranked by Smart Score, with matched and missing skills listed per job.
5. **Skill Gap** — scans all jobs for in-demand skills not on your profile
   (React, Django, Flask, Node.js, TypeScript, AWS, Docker, Machine Learning,
   TensorFlow, PyTorch, Pandas, NumPy, Kubernetes, Angular, Vue.js, Next.js,
   FastAPI, PostgreSQL, MongoDB, Excel). Each gap shows how many jobs need it
   and 2 free learning links. If no such skills are found (seeded data only),
   it falls back to your least-covered profile skills. Learning a skill is a
   suggestion — never claim it until you actually learn it.
6. **Automation workflow** — pipeline `Saved → Applied → Interview → Offer / Rejected`,
   one-click cover-letter generation (3 variants), per-job resume tips,
   interview prep, per-job notes, and an analytics dashboard.
7. **Cover letters / tips / prep** — built only from profile + job facts (name,
   experience level, matched skills, the CareerPlus+ project, preferred
   location). No invented skills, experience, grades or employers. Resume tips
   explicitly list what **NOT** to claim (the job's missing skills).

## Tech

- Python 3 stdlib only (`http.server`, `sqlite3`, `urllib`, `csv`) — no pip installs
- SQLite database (`jobs.db`, created on first run)
- Vanilla HTML/CSS/JS frontend in `public/` (no external JS/CSS/chart library)

## Setup & run

```bash
cd job-automation-agent
python3 server.py
# Open http://localhost:8002
```

Requires Python 3.8+. No environment variables, no API keys, no credentials.

## Seeded data (first run)

- **Profile:** Siddartha Jamandla — 2nd-year B.Tech AI & ML student;
  skills: Python, C, C++, Java, JavaScript, SQL, HTML5, CSS3, DSA, OOP, Git,
  GitHub; key project: CareerPlus+ AI Resume Analyzer; preferred location:
  Remote (India / Worldwide); min salary ₹15,000/month.
- **8 seeded jobs:** AI/ML, Python, Web Dev, Data Science, Backend, Frontend,
  Junior Python Developer and AI Resume Tools internships/jobs, so the
  dashboard and matching work fully offline.

## API

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/health` | Public: `{"status":"ok", "version":"1.0", ...}` |
| POST | `/api/auth/register` | `{name, email, password}` (min 8 chars) → creates user + empty profile, sets session cookie |
| POST | `/api/auth/login` | `{email, password}` → sets session cookie (401 on wrong credentials) |
| POST | `/api/auth/logout` | Deletes session, clears cookie |
| GET | `/api/auth/me` | Current logged-in user (401 if logged out) |
| POST | `/api/auth/change-password` | `{current_password, new_password}` — logs out other sessions |
| POST | `/api/auth/account` | `{name}` — change display name (also updates profile name) |
| GET / PUT | `/api/profile` | Get / update **your own** profile (login required) |
| GET | `/api/jobs?search=&min_match=&min_salary=` | Jobs ranked by Smart Score, filtered |
| POST | `/api/jobs/fetch` | Fetch live jobs from Remotive + Arbeitnow + RemoteOK + Jobicy |
| POST | `/api/jobs/scrape` | `{"url": "..."}` — scrape & save a job |
| POST | `/api/jobs/{id}/cover-letter` | `{"variant": "short" \| "detailed" \| "email"}` (default detailed) |
| POST | `/api/jobs/{id}/resume-tips` | 3–5 tailored resume tips + what NOT to claim |
| POST | `/api/jobs/{id}/interview-prep` | 5 likely interview questions + 1 tip each |
| POST | `/api/jobs/{id}/status` | `{"status": "Applied", "notes": "..."}` — pipeline / notes |
| GET | `/api/jobs/export?format=csv` | CSV download: title, company, location, salary, match_pct, smart_score, status, url (`format=json` also works) |
| GET | `/api/digest` | Today's digest: new jobs (24h), top 5 by Smart Score, jobs >60 days old, applied count |
| GET | `/api/skill-gap` | Top missing/in-demand skills, jobs needing each, 2 free learning links each |
| GET | `/api/analytics` | Totals, avg match, avg Smart Score, applied count, jobs by source, top missing skills, applications over time |

## Project layout

```
server.py            # backend: HTTP server, auth (users/sessions), per-user
                     # profile + pipeline, fetching, Smart Score, tips/prep, export/digest
wsgi.py              # PythonAnywhere WSGI entry point (replays requests via Handler)
requirements.txt     # stdlib only — nothing to install
render.yaml          # Render free web service (build + start commands)
DEPLOYMENT.md        # free deployment guide: PythonAnywhere + Render
public/index.html    # landing, login/register, profile, settings, fetch/scrape,
                     # filters, skill-gap panel, digest, pipeline
public/app.js        # vanilla JS frontend logic + auth flow
public/styles.css    # light professional theme: #f8fafc background, white cards, indigo accent
jobs.db              # created on first run (SQLite)
README.md
```

## Notes / limits

- Seeded `example.com` job URLs are placeholders for the offline demo data;
  live fetched jobs link to their real postings.
- Remotive/Arbeitnow/RemoteOK/Jobicy listings are third-party data; always verify a role on
  the employer's own page before applying, and never pay a fee to apply.
- Salary parsing is approximate (USD converted at ₹83, annual ÷ 12); treat Smart Score as a ranking aid, not a pay guarantee.

---

**Created by CareerPlus+** — JobPilot

## Fixed / responsive — 1 Dec 2026

- Audit fix: job-card buttons no longer bake the job title into inline JS (titles with quotes/apostrophes broke Cover letter / Resume tips / Interview prep); buttons now pass only the job id. Top-5 Smart Score badges now use the correct colour band. `api()` now handles a dead server gracefully instead of an unhandled error, and Copy has a fallback when the clipboard API is unavailable.
- Responsive: breakpoints at 1024px, 900px, 768px, 560px and 360px. Grids collapse 2 → 1 column, nav scrolls cleanly, header stacks, tables/charts stack, forms and buttons go full-width on phones, modal fits mobile as a bottom sheet, tap targets are at least 44px on mobile, and there is no horizontal overflow at 320px. Long skill-gap links and modal text wrap instead of overflowing.
- Polish: dead CSS removed, entrance animations now target the real page cards, landing subtitle uses the theme colour (readable in Dark too), auth inputs have autocomplete, modal close has an aria-label, and the "Smart Score v2" label was renamed to "Smart Score".
