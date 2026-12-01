#!/usr/bin/env python3
"""
JobPilot — by CareerPlus+ — a full-stack product (Python stdlib only).

Created by CareerPlus+

Full-stack: vanilla JS frontend -> Python stdlib REST API -> SQLite.
Auth: users + pbkdf2_hmac password hashes + HttpOnly session cookies
(7-day sessions). Every user has their own profile and their own
job pipeline (status / notes); the job catalogue itself is shared,
so live fetches benefit everyone.

Run:  python3 server.py          (serves on http://localhost:8002,
                                  or $PORT on Render / PythonAnywhere)
No pip dependencies, no API keys. Jobs come from four free no-key public
APIs (Remotive + Arbeitnow + RemoteOK + Jobicy) with a seeded offline
fallback.

Smart Score = 60% skill match + 20% salary fit + 10% recency
                 + 10% remote/location fit.

Never invents skills, experience, grades or employers: cover letters,
resume tips and interview prep use ONLY profile + job facts.

Demo login (demo-only, change it in production):
    demo@careerplus.plus / Demo@CareerPlus26
Admin login (demo-only, change it in production):
    admin@careerplus.plus / Admin@CareerPlus26!
"""
import csv
import hashlib
import hmac
import html
import io
import json
import os
import re
import secrets
import sqlite3
import threading
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timezone, timedelta
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE = Path(__file__).resolve().parent
DB_PATH = BASE / "jobs.db"
PUBLIC = BASE / "public"
PORT = int(os.environ.get("PORT", "8002"))
VERSION = "1.0"

# ---------------------------------------------------------------- skills
# Profile skills are Siddartha's real skills only (from his resume).
# Each entry: display name -> regexes that count as evidence in a job text.
SKILL_PATTERNS = {
    "Python": [r"\bpython\b"],
    "C": [r"\bc\b(?![+#])", r"\bc language\b"],
    "C++": [r"c\+\+"],
    "Java": [r"\bjava\b(?!script)"],
    "JavaScript": [r"\bjavascript\b", r"\bjs\b"],
    "SQL": [r"\bsql\b", r"\bmysql\b", r"\bpostgresql\b", r"\bsqlite\b"],
    "HTML5": [r"\bhtml5?\b"],
    "CSS3": [r"\bcss3?\b"],
    "DSA": [r"\bdata structures?\b", r"\balgorithms?\b", r"\bdsa\b"],
    "OOP": [r"\bobject[- ]oriented\b", r"\boop\b"],
    "Git": [r"\bgit\b"],
    "GitHub": [r"\bgithub\b"],
}
PROFILE_SKILLS = list(SKILL_PATTERNS)
STATUSES = ["Saved", "Applied", "Interview", "Offer", "Rejected"]

# In-demand skills NOT on the profile, detected in job text for the
# skill-gap report. Only used to report market demand + free learning
# links — never added to the profile or claimed in any letter/tip.
EXTRA_SKILL_PATTERNS = {
    "React": [r"\breact\b"],
    "Django": [r"\bdjango\b"],
    "Flask": [r"\bflask\b"],
    "Node.js": [r"\bnode\.?js\b"],
    "TypeScript": [r"\btypescript\b"],
    "AWS": [r"\baws\b", r"\bamazon web services\b"],
    "Docker": [r"\bdocker\b"],
    "Machine Learning": [r"\bmachine learning\b", r"\bml\b"],
    "TensorFlow": [r"\btensorflow\b"],
    "PyTorch": [r"\bpytorch\b"],
    "Pandas": [r"\bpandas\b"],
    "NumPy": [r"\bnumpy\b"],
    "Kubernetes": [r"\bkubernetes\b"],
    "Angular": [r"\bangular\b"],
    "Vue.js": [r"\bvue\.?js\b"],
    "Next.js": [r"\bnext\.?js\b"],
    "FastAPI": [r"\bfastapi\b"],
    "PostgreSQL": [r"\bpostgresql\b", r"\bpostgres\b"],
    "MongoDB": [r"\bmongodb\b", r"\bmongo\b"],
    "Excel": [r"\bexcel\b"],
}

# Free learning links — well-known homepages / course pages only.
LEARNING_LINKS = {
    "Python": ["https://www.python.org/about/gettingstarted/",
               "https://www.freecodecamp.org/learn/scientific-computing-with-python/"],
    "C": ["https://www.w3schools.com/c/",
          "https://www.programiz.com/c-programming"],
    "C++": ["https://www.w3schools.com/cpp/",
            "https://www.programiz.com/cpp-programming"],
    "Java": ["https://www.w3schools.com/java/",
             "https://www.coursera.org/specializations/java-programming"],
    "JavaScript": ["https://developer.mozilla.org/en-US/docs/Web/JavaScript",
                   "https://www.freecodecamp.org/learn/javascript-algorithms-and-data-structures/"],
    "SQL": ["https://www.w3schools.com/sql/",
            "https://www.coursera.org/learn/sql-for-data-science"],
    "HTML5": ["https://developer.mozilla.org/en-US/docs/Web/HTML",
              "https://www.freecodecamp.org/learn/2022/responsive-web-design/"],
    "CSS3": ["https://developer.mozilla.org/en-US/docs/Web/CSS",
             "https://www.w3schools.com/css/"],
    "DSA": ["https://www.coursera.org/specializations/data-structures-algorithms",
            "https://www.geeksforgeeks.org/data-structures/"],
    "OOP": ["https://www.w3schools.com/java/java_oop.asp",
            "https://docs.oracle.com/javase/tutorial/java/concepts/"],
    "Git": ["https://git-scm.com/doc",
            "https://git-scm.com/book/en/v2"],
    "GitHub": ["https://docs.github.com/en/get-started",
               "https://skills.github.com/"],
    "React": ["https://react.dev/learn",
              "https://www.freecodecamp.org/learn/front-end-development-libraries/#front-end-development-libraries-projects"],
    "Django": ["https://www.djangoproject.com/start/",
               "https://www.freecodecamp.org/news/django-for-beginners/"],
    "Flask": ["https://flask.palletsprojects.com/",
              "https://www.freecodecamp.org/news/python-flask-tutorial/"],
    "Node.js": ["https://nodejs.org/en/learn/getting-started/introduction-to-nodejs",
                "https://www.freecodecamp.org/learn/back-end-development-and-apis/"],
    "TypeScript": ["https://www.typescriptlang.org/docs/handbook/intro.html",
                   "https://www.freecodecamp.org/news/learn-typescript/"],
    "AWS": ["https://aws.amazon.com/training/",
            "https://www.freecodecamp.org/news/aws-certified-cloud-practitioner/"],
    "Docker": ["https://docs.docker.com/get-started/",
               "https://www.freecodecamp.org/news/docker-for-beginners/"],
    "Machine Learning": ["https://www.coursera.org/specializations/machine-learning-introduction",
                         "https://www.kaggle.com/learn/intro-to-machine-learning"],
    "TensorFlow": ["https://www.tensorflow.org/learn",
                   "https://www.coursera.org/specializations/tensorflow2-for-deep-learning-specialization"],
    "PyTorch": ["https://pytorch.org/tutorials/",
                "https://www.kaggle.com/learn/intro-to-deep-learning"],
    "Pandas": ["https://pandas.pydata.org/docs/getting_started/index.html",
               "https://www.kaggle.com/learn/pandas"],
    "NumPy": ["https://numpy.org/learn/",
              "https://www.kaggle.com/learn/intro-to-programming"],
    "Kubernetes": ["https://kubernetes.io/docs/tutorials/",
                   "https://www.freecodecamp.org/news/kubernetes-for-beginners/"],
    "Angular": ["https://angular.dev/tutorials",
                "https://www.freecodecamp.org/news/learn-angular/"],
    "Vue.js": ["https://vuejs.org/guide/introduction.html",
               "https://www.freecodecamp.org/news/vue-js-for-beginners/"],
    "Next.js": ["https://nextjs.org/learn",
                "https://www.freecodecamp.org/news/next-js-for-beginners/"],
    "FastAPI": ["https://fastapi.tiangolo.com/tutorial/",
                "https://www.freecodecamp.org/news/fastapi-tutorial/"],
    "PostgreSQL": ["https://www.postgresql.org/docs/",
                   "https://www.freecodecamp.org/news/postgresql-tutorial/"],
    "MongoDB": ["https://www.mongodb.com/docs/",
                "https://www.freecodecamp.org/news/mongodb-tutorial/"],
    "Excel": ["https://support.microsoft.com/en-us/excel",
              "https://www.freecodecamp.org/news/excel-for-beginners/"],
}

SEED_PROFILE = {
    "name": "Siddartha Jamandla",
    "skills": ", ".join(PROFILE_SKILLS),
    "experience_level": "2nd-year B.Tech AI & ML student",
    "preferred_location": "Remote (India / Worldwide)",
    "min_salary": "15000",
    "project": "CareerPlus+ AI Resume Analyzer",
}

# 8 realistic seeded jobs (offline fallback + first-run dashboard data).
SEED_JOBS = [
    {"source": "seed", "title": "Python Developer Intern", "company": "CodeMatrix Labs",
     "location": "Remote (India)", "salary": "₹15,000/month",
     "url": "https://example.com/jobs/python-developer-intern",
     "posted_date": "2026-11-05",
     "description": "Remote Python Developer Intern. Build web features with Python, SQL and JavaScript. Use Git and GitHub for version control, work with HTML and CSS on the frontend, and apply data structures and algorithms and object-oriented programming to real tasks."},
    {"source": "seed", "title": "AI/ML Intern", "company": "NeuralNest AI",
     "location": "Remote (India)", "salary": "₹20,000/month",
     "url": "https://example.com/jobs/ai-ml-intern",
     "posted_date": "2026-11-04",
     "description": "AI/ML Intern for a student team. Work in Python on machine-learning prototypes, clean data with SQL, and use Git and GitHub. Data structures and algorithms and object-oriented programming fundamentals required. Exposure to JavaScript dashboards is a plus."},
    {"source": "seed", "title": "Web Development Intern", "company": "PixelForge Studio",
     "location": "Remote (India)", "salary": "₹12,000/month",
     "url": "https://example.com/jobs/web-dev-intern",
     "posted_date": "2026-11-03",
     "description": "Web Development Intern. Build responsive pages with HTML5, CSS3 and JavaScript, add Python backend endpoints, store data in SQL, and collaborate through Git and GitHub."},
    {"source": "seed", "title": "Data Science Intern", "company": "DataDhan Analytics",
     "location": "Remote (India)", "salary": "₹25,000/month",
     "url": "https://example.com/jobs/data-science-intern",
     "posted_date": "2026-11-02",
     "description": "Data Science Intern (part-time, remote). Analyse datasets in Python and SQL, present findings, and use Git and GitHub. Strong data structures and algorithms and object-oriented programming basics expected."},
    {"source": "seed", "title": "Backend Development Intern", "company": "StackBridge Technologies",
     "location": "Remote (India)", "salary": "₹18,000/month",
     "url": "https://example.com/jobs/backend-intern",
     "posted_date": "2026-11-01",
     "description": "Backend Development Intern. Build APIs in Python and Java, design SQL schemas, and apply object-oriented programming and data structures and algorithms. Git and GitHub workflow; JavaScript familiarity helpful."},
    {"source": "seed", "title": "Frontend Developer Intern", "company": "BrightUI Labs",
     "location": "Remote (India)", "salary": "₹10,000/month",
     "url": "https://example.com/jobs/frontend-intern",
     "posted_date": "2026-10-30",
     "description": "Frontend Developer Intern. Create interfaces with HTML5, CSS3 and JavaScript, connect them to Python APIs, and ship code via Git and GitHub."},
    {"source": "seed", "title": "Junior Python Developer", "company": "CloudKite Solutions",
     "location": "Hyderabad (Hybrid)", "salary": "₹30,000/month",
     "url": "https://example.com/jobs/junior-python-developer",
     "posted_date": "2026-10-28",
     "description": "Junior Python Developer open to freshers. Python and SQL daily, JavaScript for internal tools, Git and GitHub, object-oriented programming and data structures and algorithms in code reviews."},
    {"source": "seed", "title": "AI Resume Tools Intern", "company": "CareerSpark",
     "location": "Remote (Worldwide)", "salary": "₹15,000/month",
     "url": "https://example.com/jobs/ai-resume-tools-intern",
     "posted_date": "2026-10-27",
     "description": "Intern to improve AI resume-analysis features. Python, SQL and JavaScript, HTML5 and CSS3 for the product UI, Git and GitHub, and data structures and algorithms for ranking logic."},
]

# ---------------------------------------------------------------- db
_lock = threading.Lock()


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# ---------------------------------------------------------------- auth
DEMO_EMAIL = "demo@careerplus.plus"
DEMO_PASSWORD = "Demo@CareerPlus26"
ADMIN_EMAIL = "admin@careerplus.plus"
ADMIN_PASSWORD = "Admin@CareerPlus26!"



def is_strong_password(password):
    """Somewhat stronger: at least 8 chars, with a letter and a number."""
    return (len(password or "") >= 8
            and any(c.isalpha() for c in password)
            and any(c.isdigit() for c in password))

def _col_exists(conn, table, col):
    return any(r[1] == col for r in conn.execute(f"PRAGMA table_info({table})"))


def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                                 bytes.fromhex(salt), 100_000)
    return f"{salt}${digest.hex()}"


def verify_password(password, stored):
    try:
        salt, digest = stored.split("$", 1)
        check = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                                    bytes.fromhex(salt), 100_000).hex()
        return hmac.compare_digest(check, digest)
    except Exception:
        return False


def _create_session(user_id):
    token = secrets.token_urlsafe(32)
    expires = datetime.now(timezone.utc) + timedelta(days=7)
    with _lock, db() as conn:
        conn.execute("INSERT INTO sessions (token, user_id, expires_at, created_at)"
                     " VALUES (?, ?, ?, ?)",
                     (token, user_id, expires.isoformat(),
                      datetime.now(timezone.utc).isoformat()))
        conn.commit()
    return token


def _ensure_demo_user(conn):
    row = conn.execute("SELECT id, password_hash FROM users WHERE email=?", (DEMO_EMAIL,)).fetchone()
    if row:
        if verify_password("demo1234", row[1]):
            conn.execute("UPDATE users SET password_hash=? WHERE id=?",
                         (hash_password(DEMO_PASSWORD), row[0]))
        return row[0]
    cur = conn.execute(
        "INSERT INTO users (name, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
        (SEED_PROFILE["name"], DEMO_EMAIL, hash_password(DEMO_PASSWORD),
         datetime.now(timezone.utc).isoformat()))
    return cur.lastrowid


def _ensure_admin_user(conn):
    row = conn.execute("SELECT id, is_admin, password_hash FROM users WHERE email=?", (ADMIN_EMAIL,)).fetchone()
    if row:
        if not row["is_admin"]:
            conn.execute("UPDATE users SET is_admin=1 WHERE id=?", (row["id"],))
        if verify_password("admin1234", row["password_hash"]):
            conn.execute("UPDATE users SET password_hash=? WHERE id=?",
                         (hash_password(ADMIN_PASSWORD), row["id"]))
        return row["id"]
    cur = conn.execute(
        "INSERT INTO users (name, email, password_hash, is_admin, created_at) VALUES (?, ?, ?, 1, ?)",
        ("CareerPlus+ Admin", ADMIN_EMAIL, hash_password(ADMIN_PASSWORD),
         datetime.now(timezone.utc).isoformat()))
    return cur.lastrowid


def init_db():
    with _lock, db() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL,
            is_admin INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL)""")
        if not _col_exists(conn, "users", "is_admin"):
            conn.execute("ALTER TABLE users ADD COLUMN is_admin INTEGER NOT NULL DEFAULT 0")
        conn.execute("""CREATE TABLE IF NOT EXISTS sessions(
            token TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
            expires_at TEXT NOT NULL, created_at TEXT NOT NULL)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS jobs(
            id INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT, title TEXT,
            company TEXT, location TEXT, salary TEXT, url TEXT UNIQUE,
            posted_date TEXT, description TEXT, status TEXT DEFAULT 'Saved',
            notes TEXT DEFAULT '', applied_at TEXT, created_at TEXT)""")
        if not _col_exists(conn, "jobs", "user_id"):
            conn.execute("ALTER TABLE jobs ADD COLUMN user_id INTEGER")
        conn.execute("""CREATE TABLE IF NOT EXISTS job_status(
            user_id INTEGER NOT NULL REFERENCES users(id),
            job_id INTEGER NOT NULL REFERENCES jobs(id),
            status TEXT NOT NULL DEFAULT 'Saved', notes TEXT DEFAULT '',
            applied_at TEXT, PRIMARY KEY (user_id, job_id))""")
        demo_id = _ensure_demo_user(conn)
        _ensure_admin_user(conn)
        # --- profile: migrate v1/v2 single-row table (CHECK(id=1), no
        # user_id) to a per-user table. The old row belongs to the demo user.
        tables = {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        if "profile" not in tables:
            conn.execute("""CREATE TABLE profile(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER UNIQUE REFERENCES users(id),
                name TEXT, skills TEXT, experience_level TEXT,
                preferred_location TEXT, min_salary TEXT, project TEXT)""")
        elif not _col_exists(conn, "profile", "user_id"):
            conn.execute("""CREATE TABLE profile_new(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER UNIQUE REFERENCES users(id),
                name TEXT, skills TEXT, experience_level TEXT,
                preferred_location TEXT, min_salary TEXT, project TEXT)""")
            conn.execute("INSERT INTO profile_new (user_id, name, skills,"
                         " experience_level, preferred_location, min_salary, project)"
                         " SELECT ?, name, skills, experience_level,"
                         " preferred_location, min_salary, project FROM profile",
                         (demo_id,))
            conn.execute("DROP TABLE profile")
            conn.execute("ALTER TABLE profile_new RENAME TO profile")
        # Per-user pipeline: move any status/notes stored on the shared
        # jobs rows into job_status for the demo user (the only user
        # before auth existed). Scraped jobs are personal: assign them
        # to the demo user; fetched/seeded jobs stay shared (user_id NULL).
        conn.execute("UPDATE jobs SET user_id=? WHERE source='scraped'"
                     " AND user_id IS NULL", (demo_id,))
        conn.execute("INSERT OR IGNORE INTO job_status"
                     " (user_id, job_id, status, notes, applied_at)"
                     " SELECT ?, id, status, notes, applied_at FROM jobs"
                     " WHERE status != 'Saved' OR notes != '' OR applied_at IS NOT NULL",
                     (demo_id,))
        if conn.execute("SELECT COUNT(*) FROM profile").fetchone()[0] == 0:
            conn.execute(
                "INSERT INTO profile (user_id, name, skills, experience_level,"
                " preferred_location, min_salary, project) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (demo_id, SEED_PROFILE["name"], SEED_PROFILE["skills"],
                 SEED_PROFILE["experience_level"], SEED_PROFILE["preferred_location"],
                 SEED_PROFILE["min_salary"], SEED_PROFILE["project"]))
        if conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0] == 0:
            now = datetime.now(timezone.utc).isoformat()
            for j in SEED_JOBS:
                conn.execute(
                    "INSERT OR IGNORE INTO jobs (source,title,company,location,salary,url,"
                    "posted_date,description,status,created_at) VALUES (?,?,?,?,?,?,?,?, 'Saved',?)",
                    (j["source"], j["title"], j["company"], j["location"], j["salary"],
                     j["url"], j["posted_date"], j["description"], now))
        conn.commit()


def get_user(user_id):
    with db() as conn:
        row = conn.execute("SELECT id, name, email, is_admin, created_at FROM users WHERE id=?",
                           (user_id,)).fetchone()
    if not row:
        return None
    d = dict(row)
    d["is_admin"] = bool(d.get("is_admin"))
    return d


def get_user_by_email(email):
    with db() as conn:
        row = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    return dict(row) if row else None


def register_user(name, email, password):
    name, email = (name or "").strip(), (email or "").strip().lower()
    if not name:
        raise ValueError("name is required")
    if "@" not in email or "." not in email.split("@")[-1]:
        raise ValueError("enter a valid email address")
    if not is_strong_password(password):
        raise ValueError("password must be at least 8 characters, with a letter and a number")
    if get_user_by_email(email):
        raise ValueError("an account with this email already exists")
    with _lock, db() as conn:
        cur = conn.execute(
            "INSERT INTO users (name, email, password_hash, created_at)"
            " VALUES (?, ?, ?, ?)",
            (name, email, hash_password(password),
             datetime.now(timezone.utc).isoformat()))
        user_id = cur.lastrowid
        conn.execute(
            "INSERT INTO profile (user_id, name, skills, experience_level,"
            " preferred_location, min_salary, project) VALUES (?, ?, '', '', '', '', '')",
            (user_id, name))
        conn.commit()
    return get_user(user_id)


def get_profile(user_id):
    """One profile per user; created empty on first use (never invent skills)."""
    with db() as conn:
        row = conn.execute("SELECT * FROM profile WHERE user_id=?", (user_id,)).fetchone()
        if not row:
            user = conn.execute("SELECT name FROM users WHERE id=?", (user_id,)).fetchone()
            conn.execute(
                "INSERT INTO profile (user_id, name, skills, experience_level,"
                " preferred_location, min_salary, project)"
                " VALUES (?, ?, '', '', '', '', '')",
                (user_id, user["name"] if user else ""))
            conn.commit()
            row = conn.execute("SELECT * FROM profile WHERE user_id=?", (user_id,)).fetchone()
    return dict(row)


def profile_skills(profile=None, user_id=None):
    if profile is None:
        profile = get_profile(user_id) if user_id else {}
    raw = profile.get("skills") or ""
    return [s.strip() for s in raw.split(",") if s.strip()]


# ---------------------------------------------------------------- matching
def match_job(job_text, skills=None, profile=None):
    """Return (match_pct, matched_skills, missing_skills)."""
    if skills is None:
        skills = profile_skills(profile) if profile is not None else []
    text = (job_text or "").lower()
    matched, missing = [], []
    for skill in skills:
        patterns = SKILL_PATTERNS.get(skill, [re.escape(skill.lower())])
        hit = any(re.search(p, text) for p in patterns)
        (matched if hit else missing).append(skill)
    pct = round(100 * len(matched) / len(skills)) if skills else 0
    return pct, matched, missing


def extra_skills_in(job_text):
    """In-demand skills (not on the profile) mentioned in the job text."""
    text = (job_text or "").lower()
    return [s for s, pats in EXTRA_SKILL_PATTERNS.items()
            if any(re.search(p, text) for p in pats)]


# ---------------------------------------------------------------- Smart Score
USD_TO_INR = 83.0


def parse_salary_monthly_inr(salary):
    """Parse a salary string to an approximate monthly amount in INR.

    Handles ₹15,000/month, $50,000/year, $2,000/month, ranges, and plain
    numbers. Returns None when no usable number is found.
    """
    if not salary:
        return None
    s = str(salary)
    is_usd = "$" in s or "usd" in s.lower()
    numbers = [float(n.replace(",", "")) for n in re.findall(r"[\d,]+(?:\.\d+)?", s)]
    if not numbers:
        return None
    amount = max(numbers)  # top of a range, the most generous reading
    low = s.lower()
    if "year" in low or "annum" in low or "annual" in low or "/yr" in low:
        amount = amount / 12.0
    elif "week" in low:
        amount = amount * 52.0 / 12.0
    elif "hour" in low:
        amount = amount * 160.0
    # "/month", "/mo" and bare numbers are already monthly.
    if is_usd:
        amount = amount * USD_TO_INR
    return amount


def salary_fit_score(salary, min_salary):
    """0-100: 100 if at/above the profile minimum, proportional below it,
    50 (neutral) when the job lists no salary."""
    amount = parse_salary_monthly_inr(salary)
    if amount is None:
        return 50.0
    try:
        minimum = float(str(min_salary or "0").replace(",", "").replace("₹", "").strip() or 0)
    except ValueError:
        minimum = 0
    if minimum <= 0:
        return 100.0 if amount > 0 else 50.0
    return 100.0 if amount >= minimum else round(100.0 * amount / minimum, 1)


def recency_score(posted_date):
    """0-100: newer postings score higher; 50 when no date is listed."""
    if not posted_date:
        return 50.0
    try:
        posted = datetime.strptime(str(posted_date)[:10], "%Y-%m-%d").date()
    except ValueError:
        return 50.0
    days = (datetime.now(timezone.utc).date() - posted).days
    if days <= 7:
        return 100.0
    if days <= 14:
        return 90.0
    if days <= 30:
        return 75.0
    if days <= 60:
        return 50.0
    if days <= 90:
        return 25.0
    return 10.0


def location_fit_score(location, job_text, preferred_location):
    """0-100: remote beats hybrid beats on-site for a remote-first profile."""
    loc = f"{location or ''} {job_text or ''}".lower()
    pref = (preferred_location or "").lower()
    wants_remote = "remote" in pref
    if "remote" in loc:
        return 100.0 if wants_remote else 80.0
    if "hybrid" in loc:
        return 70.0
    if "india" in loc or "hyderabad" in loc or "warangal" in loc:
        return 60.0
    if "worldwide" in loc or "global" in loc:
        return 80.0
    return 50.0


def smart_score(job, match_pct, profile):
    """Smart Score = 60% skill match + 20% salary fit + 10% recency
    + 10% remote/location fit. Returns (score, breakdown dict)."""
    sal = salary_fit_score(job.get("salary"), profile.get("min_salary"))
    rec = recency_score(job.get("posted_date"))
    loc = location_fit_score(job.get("location"), job.get("description"), profile.get("preferred_location"))
    score = round(0.6 * match_pct + 0.2 * sal + 0.1 * rec + 0.1 * loc, 1)
    return score, {"salary_fit": sal, "recency": rec, "location_fit": loc}


def job_dict(row, skills=None, profile=None, user_id=None):
    d = dict(row)
    if profile is None:
        profile = get_profile(user_id) if user_id else {}
    if skills is None:
        skills = profile_skills(profile)
    pct, matched, missing = match_job(
        f"{d.get('title','')} {d.get('description','')}", skills, profile)
    d["match_pct"] = pct
    d["matched_skills"] = matched
    d["missing_skills"] = missing
    score, breakdown = smart_score(d, pct, profile)
    d["smart_score"] = score
    d["score_breakdown"] = breakdown
    if user_id:
        with db() as conn:
            st = conn.execute(
                "SELECT status, notes, applied_at FROM job_status"
                " WHERE user_id=? AND job_id=?", (user_id, d["id"])).fetchone()
        if st:
            d["status"] = st["status"]
            d["notes"] = st["notes"]
            d["applied_at"] = st["applied_at"]
    return d


def visible_jobs_query(user_id):
    """Shared catalogue (fetched/seeded, user_id NULL) plus this user's
    own scraped jobs. Other users' scraped jobs are never visible."""
    return ("SELECT * FROM jobs WHERE user_id IS NULL OR user_id=? "
            "ORDER BY created_at DESC, id DESC", (user_id,))


def upsert_job(job, user_id=None):
    """Shared catalogue jobs get user_id NULL (visible to everyone);
    a user's own scraped job gets their user_id (private to them)."""
    with _lock, db() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO jobs (source,title,company,location,salary,url,"
            "posted_date,description,created_at,user_id) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (job["source"], job["title"], job["company"], job["location"],
             job["salary"], job["url"], job["posted_date"], job["description"],
             datetime.now(timezone.utc).isoformat(), user_id))
        conn.commit()
        return conn.execute("SELECT changes()").fetchone()[0]


def set_job_status(user_id, job_id, status=None, notes=None):
    """Per-user pipeline state. Returns the user's status row (or None)."""
    with _lock, db() as conn:
        row = conn.execute("SELECT * FROM jobs WHERE id=? AND (user_id IS NULL OR user_id=?)",
                           (job_id, user_id)).fetchone()
        if not row:
            return None
        cur = conn.execute("SELECT status, notes, applied_at FROM job_status"
                           " WHERE user_id=? AND job_id=?", (user_id, job_id)).fetchone()
        cur_status = cur["status"] if cur else "Saved"
        cur_notes = cur["notes"] if cur else ""
        cur_applied = cur["applied_at"] if cur else None
        new_status = status if status else cur_status
        new_notes = notes if notes is not None else cur_notes
        new_applied = cur_applied
        if new_status == "Applied" and not cur_applied:
            new_applied = datetime.now(timezone.utc).isoformat()
        conn.execute("INSERT INTO job_status (user_id, job_id, status, notes, applied_at)"
                     " VALUES (?, ?, ?, ?, ?)"
                     " ON CONFLICT(user_id, job_id) DO UPDATE SET"
                     " status=excluded.status, notes=excluded.notes,"
                     " applied_at=excluded.applied_at",
                     (user_id, job_id, new_status, new_notes, new_applied))
        conn.commit()
        return {"status": new_status, "notes": new_notes, "applied_at": new_applied}


# ---------------------------------------------------------------- fetching
def _get_json(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": "JobPilot/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def _strip_html(s):
    s = re.sub(r"<[^>]+>", " ", s or "")
    return html.unescape(re.sub(r"\s+", " ", s)).strip()


def _date_str(value):
    """Normalise a posted date: ISO string, or an epoch int (Arbeitnow)."""
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, tz=timezone.utc).date().isoformat()
    return (str(value or ""))[:10]


def fetch_remote_jobs():
    """Fetch from Remotive + Arbeitnow + RemoteOK + Jobicy.
    Returns dict of counts / errors. Seeded jobs stay if all sources fail."""
    added, errors = 0, {}
    # Remotive — remote jobs, no key.
    try:
        for search in ("", "python", "software developer"):
            url = "https://remotive.com/api/remote-jobs?limit=50"
            if search:
                url += "&search=" + urllib.parse.quote(search)
            data = _get_json(url)
            for item in data.get("jobs", []):
                if item.get("url"):
                    added += upsert_job({
                        "source": "remotive", "title": item.get("title", "Untitled"),
                        "company": item.get("company_name", "Unknown"),
                        "location": item.get("candidate_required_location") or "Remote",
                        "salary": item.get("salary") or "",
                        "url": item.get("url", ""),
                        "posted_date": _date_str(item.get("publication_date")),
                        "description": _strip_html(item.get("description", ""))[:4000],
                    })
    except Exception as e:  # noqa: BLE001 - offline / API down -> seeded fallback
        errors["remotive"] = str(e)
    # Arbeitnow — no key.
    try:
        data = _get_json("https://www.arbeitnow.com/api/job-board-api")
        for item in data.get("data", [])[:30]:
            if item.get("url"):
                added += upsert_job({
                    "source": "arbeitnow", "title": item.get("title", "Untitled"),
                    "company": item.get("company_name", "Unknown"),
                    "location": item.get("location") or ("Remote" if item.get("remote") else ""),
                    "salary": "",
                    "url": item.get("url", ""),
                    "posted_date": _date_str(item.get("created_at")),
                    "description": _strip_html(item.get("description", ""))[:4000],
                })
    except Exception as e:  # noqa: BLE001
        errors["arbeitnow"] = str(e)
    # RemoteOK — no key. Returns a JSON list of job dicts; the first
    # element can be a legal notice, so only dicts with a position count.
    # Fields: position, company, location, salary_min/max, url (full URL),
    # date (ISO), description (HTML), tags.
    try:
        data = _get_json("https://remoteok.com/api")
        items = data if isinstance(data, list) else data.get("jobs", [])
        for item in items[:50]:
            if not isinstance(item, dict) or not item.get("position"):
                continue
            url = item.get("url") or ""
            if url and not url.startswith("http"):
                url = "https://remoteok.com" + url
            if not url:
                continue
            sal_min, sal_max = item.get("salary_min"), item.get("salary_max")
            salary = ""
            if sal_min or sal_max:
                if sal_min and sal_max:
                    salary = f"${int(sal_min):,} - ${int(sal_max):,}/year"
                else:
                    salary = f"${int(sal_min or sal_max):,}/year"
            added += upsert_job({
                "source": "remoteok", "title": item.get("position", "Untitled"),
                "company": item.get("company", "Unknown"),
                "location": item.get("location") or "Remote",
                "salary": salary,
                "url": url,
                "posted_date": _date_str(item.get("date")),
                "description": _strip_html(item.get("description", ""))[:4000],
            })
    except Exception as e:  # noqa: BLE001
        errors["remoteok"] = str(e)
    # Jobicy — no key. Returns {"jobs": [...]} with jobTitle, companyName,
    # jobGeo, jobLevel, pubDate, url, jobDescription, jobType.
    try:
        data = _get_json("https://jobicy.com/api/v2/remote-jobs")
        items = data.get("jobs", []) if isinstance(data, dict) else data
        for item in items[:50]:
            if not isinstance(item, dict) or not item.get("url"):
                continue
            salary = item.get("salary") or item.get("jobSalary") or ""
            added += upsert_job({
                "source": "jobicy", "title": item.get("jobTitle") or item.get("title", "Untitled"),
                "company": item.get("companyName") or item.get("company", "Unknown"),
                "location": item.get("jobGeo") or item.get("location") or "Remote",
                "salary": salary,
                "url": item.get("url", ""),
                "posted_date": _date_str(item.get("pubDate") or item.get("publication_date")),
                "description": _strip_html(item.get("jobDescription") or item.get("description", ""))[:4000],
            })
    except Exception as e:  # noqa: BLE001
        errors["jobicy"] = str(e)
    with db() as conn:
        total = conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
    return {"added": added, "total_jobs": total, "errors": errors,
            "sources": ["remotive", "arbeitnow", "remoteok", "jobicy"],
            "fetched_from_live_apis": not errors or added > 0}


def scrape_job(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 JobPilot/1.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        raw = resp.read().decode("utf-8", "replace")
    def meta(name):
        m = re.search(r'<meta[^>]+(?:property|name)=["\']' + re.escape(name) +
                      r'["\'][^>]+content=["\']([^"\']+)["\']', raw, re.I)
        if not m:
            m = re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:property|name)=["\']' +
                          re.escape(name) + r'["\']', raw, re.I)
        return html.unescape(m.group(1)).strip() if m else ""
    title = meta("og:title") or ""
    if not title:
        m = re.search(r"<title[^>]*>(.*?)</title>", raw, re.I | re.S)
        title = html.unescape(_strip_html(m.group(1))) if m else url
    title = re.sub(r"\s+", " ", title).strip()
    company = meta("og:site_name") or ""
    if not company:
        m = re.search(r"\bat\s+([A-Z][\w&.' -]{2,40})\s*$", title)
        if m:
            company = m.group(1).strip()
    if not company:
        for sep in (" | ", " — ", " – ", " - "):
            if sep in title:
                company = title.split(sep)[-1].strip()
                title = title.split(sep)[0].strip()
                break
    description = meta("og:description") or meta("description") or ""
    return {"source": "scraped", "title": title or url, "company": company or "Unknown",
            "location": "", "salary": "", "url": url, "posted_date": "",
            "description": description}


# ---------------------------------------------------------------- cover letter
def build_cover_letter(profile, job, variant="detailed"):
    pct, matched, _ = match_job(f"{job['title']} {job.get('description','')}",
                                profile_skills(profile), profile)
    skills_txt = ", ".join(matched) if matched else "the skills listed on my resume"
    name = profile["name"]
    if variant == "short":
        return (f"Dear {job['company']} hiring team,\n\n"
                f"I am {name}, {profile['experience_level']}, applying for the "
                f"{job['title']} role. My relevant skills include {skills_txt}. "
                f"I built {profile['project']}, an AI-powered web app for resume "
                f"analysis. I am looking for {profile['preferred_location']} work.\n\n"
                f"Thank you for considering my application.\n\nKind regards,\n{name}")
    if variant == "email":
        return (f"Subject: Application for {job['title']} — {name}\n\n"
                f"Dear {job['company']} hiring team,\n\n"
                f"I am writing to apply for the {job['title']} role at {job['company']}. "
                f"I am {name}, {profile['experience_level']}.\n\n"
                f"My relevant skills for this role include {skills_txt} "
                f"(skill match: {pct}%). I built {profile['project']}, an AI-powered "
                f"web app for resume analysis, which uses several of these skills in "
                f"a real project.\n\n"
                f"I am looking for {profile['preferred_location']} work and would love "
                f"to contribute to your team. My resume is attached.\n\n"
                f"Thank you for your time and consideration.\n\nKind regards,\n{name}")
    # detailed (default, unchanged from v1)
    return f"""Dear {job['company']} hiring team,

I am applying for the {job['title']} role at {job['company']}. I am {profile['name']}, {profile['experience_level']}.

My relevant skills for this role include {skills_txt} (skill match: {pct}%). I built {profile['project']}, an AI-powered web app for resume analysis, which uses several of these skills in a real project.

I am looking for {profile['preferred_location']} work and am keen to contribute to your team and learn from it. Thank you for considering my application.

Kind regards,
{profile['name']}
"""


# ---------------------------------------------------------------- resume tips / interview prep
def _job_keywords(job, profile):
    """Keywords from the job title + description that overlap the profile
    (matched skills) plus the job's own title words — profile facts only."""
    text = f"{job['title']} {job.get('description','')}"
    pct, matched, missing = match_job(text, profile_skills(profile), profile)
    title_words = [w for w in re.findall(r"[A-Za-z][A-Za-z+#]{2,}", job["title"])
                   if w.lower() not in {"and", "the", "for", "with", "intern", "junior", "developer"}]
    return matched, missing, title_words


def build_resume_tips(profile, job):
    matched, missing, title_words = _job_keywords(job, profile)
    tips = []
    if matched:
        tips.append(f"Lead your Skills section with the skills this role actually asks for: {', '.join(matched)}.")
    if title_words:
        tips.append(f"Mirror the job title's wording — '{job['title']}' — in your resume headline or objective so the match is obvious to a recruiter and an ATS.")
    if profile.get("project"):
        tips.append(f"Feature your {profile['project']} project first: it is the real project that proves {', '.join(matched[:3]) if matched else 'your skills'} in practice, not just a course listing.")
    if matched and len(matched) >= 4:
        tips.append(f"Add one bullet under {profile['project']} naming the tools you used from this role's list ({', '.join(matched[:4])}) — only tools you actually used.")
    tips.append("Keep the resume to one page and put your strongest matched skill in the first three lines — recruiters scan that first.")
    return {"job_id": job["id"], "job_title": job["title"], "company": job["company"],
            "tips": tips[:5], "matched_skills": matched,
            "do_not_claim": missing,
            "do_not_claim_note": ("Do NOT claim these on your resume for this role — "
                                  "the job does not list them as your skills, and claiming "
                                  "them would be inventing skills: " + (", ".join(missing) if missing else "none — all profile skills matched."))}


INTERVIEW_Q_TEMPLATES = {
    "Python": ("Walk me through a Python project you built — how did you structure it?",
               "Answer with your real project: describe what the code does, the Python features you used, and one problem you solved in it."),
    "SQL": ("How would you get the data you need from a database using SQL?",
            "Talk through a SELECT with JOIN / WHERE on a real example from your project work — only SQL you have actually written."),
    "JavaScript": ("How do you make a web page interactive with JavaScript?",
                   "Describe a real interaction you built (for example in your resume-analyzer UI) and how the JS talks to the backend."),
    "Java": ("Explain object-oriented programming using a Java example you have written.",
             "Use a class you actually wrote; explain the class, its fields and one method, and why OOP helped."),
    "DSA": ("How would you choose the right data structure for a problem?",
            "Pick a structure you have used (array, list, hash map, stack) and explain the trade-off in time vs. memory for your example."),
    "Git": ("How do you use Git and GitHub in a project?",
            "Describe your real workflow: commits, branches and pushing a project — only steps you actually do."),
    "GitHub": ("Show me a project on your GitHub — what does it do?",
               "Point to your real repo and walk through the README, the code layout and what you would improve next."),
    "HTML5": ("How do you build a page that works well on a phone and a laptop?",
              "Talk about semantic HTML and responsive layout you have actually built."),
    "CSS3": ("How do you style a page so it stays readable on any screen size?",
             "Describe responsive CSS you have written — layout, spacing and one fix you made for mobile."),
    "OOP": ("What is object-oriented programming, and where have you used it?",
            "Explain classes and objects with a real example from your own code."),
    "C": ("What is the difference between C and a language like Python, in your own words?",
          "Answer from your own C coursework — memory, types and compiling — without claiming production C experience."),
    "C++": ("Where have you used C++ and what did it teach you?",
            "Answer from your own C++ coursework only; be honest about it being academic work."),
}


def build_interview_prep(profile, job):
    matched, missing, title_words = _job_keywords(job, profile)
    questions = []
    for skill in matched:
        if skill in INTERVIEW_Q_TEMPLATES and len(questions) < 4:
            q, tip = INTERVIEW_Q_TEMPLATES[skill]
            questions.append({"question": q, "tip": tip, "skill": skill})
    # Fill to 5 with role-based questions grounded in the job + profile only.
    if len(questions) < 5:
        questions.append({"question": f"Why do you want the {job['title']} role at {job['company']}?",
                          "tip": "Mention the matched skills from this job and your real project — not the company's history you have not researched.",
                          "skill": "Role fit"})
    if len(questions) < 5:
        questions.append({"question": "Tell me about yourself.",
                          "tip": f"Keep it to facts: {profile['experience_level']}, your skills ({', '.join(matched) if matched else 'as listed on your resume'}), and your {profile['project']} project.",
                          "skill": "Introduction"})
    return {"job_id": job["id"], "job_title": job["title"], "company": job["company"],
            "matched_skills": matched, "questions": questions[:5]}


def build_skill_gap(profile, user_id=None):
    """Top missing / in-demand skills across the jobs visible to this user.

    Primary: skills NOT on the profile that many live jobs ask for
    (market demand, with free learning links). Fallback when none are
    found (e.g. seeded data only): the profile skills covered by the
    fewest jobs, so the panel is never empty.
    """
    skills = profile_skills(profile)
    with db() as conn:
        if user_id:
            sql, params = visible_jobs_query(user_id)
            rows = conn.execute(
                "SELECT title, description FROM jobs WHERE user_id IS NULL OR user_id=?",
                (user_id,)).fetchall()
        else:
            rows = conn.execute("SELECT title, description FROM jobs").fetchall()
    texts = [f"{r['title']} {r['description'] or ''}" for r in rows]
    total = len(texts) or 1
    # Extra (not-on-profile) skills, by number of jobs asking for them.
    extra_counts = Counter()
    for text in texts:
        for s in extra_skills_in(text):
            extra_counts[s] += 1
    gaps = []
    for skill, count in extra_counts.most_common(8):
        gaps.append({"skill": skill, "jobs_needing_it": count, "total_jobs": len(texts),
                     "in_profile": False,
                     "learning_links": LEARNING_LINKS.get(skill, [])})
    if not gaps:
        covered = Counter()
        for text in texts:
            _, matched, _ = match_job(text, skills)
            for s in matched:
                covered[s] += 1
        least = sorted(skills, key=lambda s: covered.get(s, 0))
        for skill in least[:8]:
            gaps.append({"skill": skill, "jobs_needing_it": covered.get(skill, 0),
                         "total_jobs": len(texts), "in_profile": True,
                         "note": "Least-covered profile skill in current jobs — strengthen it with these free resources.",
                         "learning_links": LEARNING_LINKS.get(skill, [])})
    return {"gaps": gaps, "total_jobs": len(texts)}


def build_digest(profile, user_id):
    """Today's digest: new jobs (last 24h), top 5 by Smart Score,
    jobs older than 60 days, applied count (this user's pipeline only)."""
    skills = profile_skills(profile)
    now = datetime.now(timezone.utc)
    with db() as conn:
        sql, params = visible_jobs_query(user_id)
        rows = conn.execute(sql, params).fetchall()
    jobs = [job_dict(r, skills, profile, user_id) for r in rows]
    new_jobs, old_jobs = [], []
    for j in jobs:
        try:
            created = datetime.fromisoformat(str(j.get("created_at") or "").replace("Z", "+00:00"))
            if created.tzinfo is None:
                created = created.replace(tzinfo=timezone.utc)
            if now - created <= timedelta(hours=24):
                new_jobs.append(j)
        except ValueError:
            pass
        try:
            posted = datetime.strptime(str(j.get("posted_date") or "")[:10], "%Y-%m-%d").date()
            if (now.date() - posted).days > 60:
                old_jobs.append(j)
        except ValueError:
            pass
    top5 = sorted(jobs, key=lambda j: j["smart_score"], reverse=True)[:5]
    applied = sum(1 for j in jobs if j["status"] != "Saved")
    slim = lambda j: {"id": j["id"], "title": j["title"], "company": j["company"],
                      "location": j["location"], "salary": j["salary"],
                      "match_pct": j["match_pct"], "smart_score": j["smart_score"],
                      "status": j["status"], "url": j["url"],
                      "posted_date": j["posted_date"]}
    return {"date": now.date().isoformat(), "total_jobs": len(jobs),
            "new_jobs_last_24h": [slim(j) for j in new_jobs],
            "new_count": len(new_jobs),
            "top_5_by_smart_score": [slim(j) for j in top5],
            "old_jobs_over_60_days": [slim(j) for j in old_jobs],
            "old_count": len(old_jobs),
            "applied_count": applied}


def build_profile_summary(user, profile):
    """Profile page data: account + profile facts + pipeline stats.
    All values come from the user's own rows — nothing invented."""
    skills = profile_skills(profile)
    with db() as conn:
        rows = conn.execute("SELECT * FROM jobs WHERE user_id IS NULL OR user_id=?",
                            (user["id"],)).fetchall()
        by_status = conn.execute(
            "SELECT status, COUNT(*) c FROM job_status WHERE user_id=? GROUP BY status",
            (user["id"],)).fetchall()
    jobs = [job_dict(r, skills, profile, user["id"]) for r in rows]
    return {
        "user": {"id": user["id"], "name": user["name"], "email": user["email"],
                 "is_admin": bool(user.get("is_admin")), "created_at": user.get("created_at")},
        "profile": profile,
        "stats": {
            "total_jobs": len(jobs),
            "saved": sum(1 for j in jobs if j["status"] == "Saved"),
            "applied": sum(1 for j in jobs if j["status"] != "Saved"),
            "interviews": sum(1 for j in jobs if j["status"] == "Interview"),
            "offers": sum(1 for j in jobs if j["status"] == "Offer"),
            "avg_smart_score": round(sum(j["smart_score"] for j in jobs) / len(jobs), 1) if jobs else 0,
            "by_status": {r["status"]: r["c"] for r in by_status},
        },
    }


# ---------------------------------------------------------------- http
class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):  # keep console clean
        pass

    # -- helpers
    def _send_json(self, code, obj, cookies=None):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        for c in (cookies or []):
            self.send_header("Set-Cookie", c)
        self.end_headers()
        self.wfile.write(body)

    def _session_cookie(self, token):
        return (f"ja_session={token}; HttpOnly; Path=/; Max-Age=604800; SameSite=Lax")

    def _clear_session_cookie(self):
        return "ja_session=; HttpOnly; Path=/; Max-Age=0; SameSite=Lax"

    def _get_cookie(self, name):
        for part in (self.headers.get("Cookie") or "").split(";"):
            if "=" in part:
                k, v = part.strip().split("=", 1)
                if k == name:
                    return v
        return None

    def _current_user(self):
        token = self._get_cookie("ja_session")
        if not token:
            return None
        with db() as conn:
            row = conn.execute(
                "SELECT u.id, u.name, u.email, u.is_admin, u.created_at, s.expires_at FROM sessions s"
                " JOIN users u ON u.id = s.user_id WHERE s.token=?", (token,)).fetchone()
            if not row:
                return None
            try:
                exp = datetime.fromisoformat(str(row["expires_at"]).replace("Z", "+00:00"))
            except ValueError:
                return None
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            if exp < datetime.now(timezone.utc):
                conn.execute("DELETE FROM sessions WHERE token=?", (token,))
                conn.commit()
                return None
            return {"id": row["id"], "name": row["name"], "email": row["email"],
                    "is_admin": bool(row["is_admin"]), "created_at": row["created_at"]}

    def _require_auth(self):
        user = self._current_user()
        if not user:
            self._send_json(401, {"error": "login required"})
            return None
        return user

    def _require_admin(self, user):
        if not user or not user.get("is_admin"):
            self._send_json(403, {"error": "admin only"})
            return None
        return user

    def _send_text(self, code, body, ctype, filename=None):
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(data)

    def _read_json(self):
        try:
            return json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0) or b"{}"))
        except Exception:
            return {}

    # -- routes
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path, qs = parsed.path, urllib.parse.parse_qs(parsed.query)
        try:
            if path == "/api/health":
                return self._send_json(200, {"status": "ok", "app": "CareerPlus+ JobPilot",
                                             "port": PORT, "version": VERSION})
            if path == "/api/auth/me":
                user = self._current_user()
                if not user:
                    return self._send_json(401, {"error": "login required"})
                return self._send_json(200, {"user": user})
            if path.startswith("/api/"):
                user = self._require_auth()
                if not user:
                    return
                profile = get_profile(user["id"])
            if path == "/api/profile":
                return self._send_json(200, profile)
            if path == "/api/profile/summary":
                return self._send_json(200, build_profile_summary(user, profile))
            if path == "/api/admin/stats":
                if not self._require_admin(user):
                    return
                with db() as conn:
                    total_users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
                    total_jobs = conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
                    total_apps = conn.execute(
                        "SELECT COUNT(*) FROM job_status WHERE status != 'Saved'").fetchone()[0]
                    recent = conn.execute(
                        "SELECT id, name, email, is_admin, created_at FROM users"
                        " ORDER BY id DESC LIMIT 5").fetchall()
                return self._send_json(200, {
                    "total_users": total_users, "total_jobs": total_jobs,
                    "total_applications": total_apps,
                    "recent_users": [{"id": r["id"], "name": r["name"], "email": r["email"],
                                      "is_admin": bool(r["is_admin"]),
                                      "created_at": r["created_at"]} for r in recent]})
            if path == "/api/admin/users":
                if not self._require_admin(user):
                    return
                with db() as conn:
                    rows = conn.execute(
                        "SELECT id, name, email, is_admin, created_at FROM users"
                        " ORDER BY id").fetchall()
                return self._send_json(200, {"users": [
                    {"id": r["id"], "name": r["name"], "email": r["email"],
                     "is_admin": bool(r["is_admin"]), "created_at": r["created_at"]}
                    for r in rows]})
            if path == "/api/skill-gap":
                return self._send_json(200, build_skill_gap(profile, user["id"]))
            if path == "/api/digest":
                return self._send_json(200, build_digest(profile, user["id"]))
            if path == "/api/jobs/export":
                fmt = (qs.get("format", ["csv"])[0] or "csv").lower()
                skills = profile_skills(profile)
                with db() as conn:
                    sql, params = visible_jobs_query(user["id"])
                    rows = conn.execute(sql, params).fetchall()
                jobs = [job_dict(r, skills, profile, user["id"]) for r in rows]
                if fmt == "json":
                    return self._send_json(200, {"jobs": jobs, "count": len(jobs)})
                buf = io.StringIO()
                w = csv.writer(buf)
                w.writerow(["title", "company", "location", "salary", "match_pct",
                            "smart_score", "status", "url"])
                for j in jobs:
                    w.writerow([j["title"], j["company"], j["location"], j["salary"],
                                j["match_pct"], j["smart_score"], j["status"], j["url"]])
                return self._send_text(200, buf.getvalue(), "text/csv; charset=utf-8",
                                       "jobs-pipeline.csv")
            if path == "/api/jobs":
                skills = profile_skills(profile)
                search = (qs.get("search", [""])[0] or "").lower()
                try:
                    min_match = int(qs.get("min_match", ["0"])[0] or 0)
                except ValueError:
                    min_match = 0
                try:
                    min_salary = float(qs.get("min_salary", ["0"])[0] or 0)
                except ValueError:
                    min_salary = 0
                with db() as conn:
                    sql, params = visible_jobs_query(user["id"])
                    rows = conn.execute(sql, params).fetchall()
                jobs = [job_dict(r, skills, profile, user["id"]) for r in rows]
                if search:
                    jobs = [j for j in jobs if search in
                            f"{j['title']} {j['company']} {j['description']}".lower()]
                jobs = [j for j in jobs if j["match_pct"] >= min_match]
                if min_salary:
                    jobs = [j for j in jobs
                            if (parse_salary_monthly_inr(j.get("salary")) or 0) >= min_salary]
                jobs.sort(key=lambda j: j["smart_score"], reverse=True)
                return self._send_json(200, {"jobs": jobs, "count": len(jobs)})
            if path == "/api/analytics":
                skills = profile_skills(profile)
                with db() as conn:
                    sql, params = visible_jobs_query(user["id"])
                    rows = conn.execute(sql, params).fetchall()
                    by_source = conn.execute(
                        "SELECT source, COUNT(*) c FROM jobs"
                        " WHERE user_id IS NULL OR user_id=? GROUP BY source",
                        (user["id"],)).fetchall()
                    over_time = conn.execute(
                        "SELECT substr(applied_at,1,10) d, COUNT(*) c FROM job_status"
                        " WHERE user_id=? AND applied_at IS NOT NULL GROUP BY d ORDER BY d",
                        (user["id"],)).fetchall()
                jobs = [job_dict(r, skills, profile, user["id"]) for r in rows]
                missing = Counter(s for j in jobs for s in j["missing_skills"])
                applied = [j for j in jobs if j["status"] != "Saved"]
                return self._send_json(200, {
                    "total_jobs": len(jobs),
                    "avg_match_pct": round(sum(j["match_pct"] for j in jobs) / len(jobs), 1) if jobs else 0,
                    "avg_smart_score": round(sum(j["smart_score"] for j in jobs) / len(jobs), 1) if jobs else 0,
                    "applied_count": len(applied),
                    "by_status": {s: sum(1 for j in jobs if j["status"] == s) for s in STATUSES},
                    "jobs_by_source": {r["source"]: r["c"] for r in by_source},
                    "top_missing_skills": [{"skill": s, "count": c} for s, c in missing.most_common(8)],
                    "applications_over_time": [{"date": r["d"], "count": r["c"]} for r in over_time],
                })
            # Static frontend
            if path in ("/", "/index.html"):
                return self._serve_file(PUBLIC / "index.html", "text/html")
            if path.startswith("/app.js"):
                return self._serve_file(PUBLIC / "app.js", "text/javascript")
            if path.startswith("/styles.css"):
                return self._serve_file(PUBLIC / "styles.css", "text/css")
            return self._send_json(404, {"error": "not found"})
        except Exception as e:  # noqa: BLE001
            return self._send_json(500, {"error": str(e)})

    def _serve_file(self, path, ctype):
        if not path.exists():
            return self._send_json(404, {"error": "file not found"})
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_PUT(self):
        if urllib.parse.urlparse(self.path).path == "/api/profile":
            user = self._require_auth()
            if not user:
                return
            data = self._read_json()
            fields = ("name", "skills", "experience_level", "preferred_location",
                      "min_salary", "project")
            current = get_profile(user["id"])
            values = [str(data.get(f, current[f]) or "") for f in fields]
            with _lock, db() as conn:
                conn.execute("UPDATE profile SET name=?,skills=?,experience_level=?,"
                             "preferred_location=?,min_salary=?,project=?"
                             " WHERE user_id=?", (*values, user["id"]))
                conn.commit()
            return self._send_json(200, get_profile(user["id"]))
        return self._send_json(404, {"error": "not found"})

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        try:
            # --- public auth endpoints ---
            if path == "/api/auth/register":
                data = self._read_json()
                try:
                    user = register_user(data.get("name"), data.get("email"),
                                         data.get("password"))
                except ValueError as exc:
                    return self._send_json(400, {"error": str(exc)})
                token = _create_session(user["id"])
                return self._send_json(201, {"user": user},
                                       cookies=[self._session_cookie(token)])
            if path == "/api/auth/login":
                data = self._read_json()
                stored = get_user_by_email((data.get("email") or "").strip().lower())
                if not stored or not verify_password(data.get("password") or "",
                                                     stored["password_hash"]):
                    return self._send_json(401, {"error": "invalid email or password"})
                user = {"id": stored["id"], "name": stored["name"],
                        "email": stored["email"], "is_admin": bool(stored.get("is_admin"))}
                token = _create_session(user["id"])
                return self._send_json(200, {"user": user},
                                       cookies=[self._session_cookie(token)])
            if path == "/api/auth/logout":
                token = self._get_cookie("ja_session")
                if token:
                    with _lock, db() as conn:
                        conn.execute("DELETE FROM sessions WHERE token=?", (token,))
                        conn.commit()
                return self._send_json(200, {"ok": True},
                                       cookies=[self._clear_session_cookie()])
            if path == "/api/auth/change-password":
                user = self._require_auth()
                if not user:
                    return
                data = self._read_json()
                stored = get_user_by_email(user["email"])
                if not verify_password(data.get("current_password") or "",
                                       stored["password_hash"]):
                    return self._send_json(400, {"error": "current password is wrong"})
                if not is_strong_password(data.get("new_password") or ""):
                    return self._send_json(400, {"error": "new password must be at least 8 characters, with a letter and a number"})
                with _lock, db() as conn:
                    conn.execute("UPDATE users SET password_hash=? WHERE id=?",
                                 (hash_password(data["new_password"]), user["id"]))
                    conn.execute("DELETE FROM sessions WHERE user_id=? AND token != ?",
                                 (user["id"], self._get_cookie("ja_session") or ""))
                    conn.commit()
                return self._send_json(200, {"ok": True})
            if path == "/api/auth/account":
                user = self._require_auth()
                if not user:
                    return
                data = self._read_json()
                name = (data.get("name") or "").strip()
                if not name:
                    return self._send_json(400, {"error": "name is required"})
                with _lock, db() as conn:
                    conn.execute("UPDATE users SET name=? WHERE id=?", (name, user["id"]))
                    conn.execute("UPDATE profile SET name=? WHERE user_id=?",
                                 (name, user["id"]))
                    conn.commit()
                return self._send_json(200, {"user": get_user(user["id"])})
            # --- everything else needs a session ---
            if path.startswith("/api/"):
                user = self._require_auth()
                if not user:
                    return
                profile = get_profile(user["id"])
            m_admin = re.match(r"^/api/admin/users/(\d+)/(make-admin|remove-admin|delete)$", path)
            if m_admin:
                if not self._require_admin(user):
                    return
                target_id = int(m_admin.group(1))
                action = m_admin.group(2)
                with _lock, db() as conn:
                    target = conn.execute(
                        "SELECT id, email FROM users WHERE id=?", (target_id,)).fetchone()
                    if not target:
                        return self._send_json(404, {"error": "user not found"})
                    if action == "delete":
                        if target_id == user["id"]:
                            return self._send_json(400, {"error": "you cannot delete your own admin account"})
                        if target["email"] == DEMO_EMAIL:
                            return self._send_json(400, {"error": "the demo user cannot be deleted"})
                        conn.execute("DELETE FROM sessions WHERE user_id=?", (target_id,))
                        conn.execute("DELETE FROM job_status WHERE user_id=?", (target_id,))
                        conn.execute("DELETE FROM profile WHERE user_id=?", (target_id,))
                        conn.execute("DELETE FROM jobs WHERE user_id=?", (target_id,))
                        conn.execute("DELETE FROM users WHERE id=?", (target_id,))
                        conn.commit()
                        return self._send_json(200, {"ok": True, "deleted": target_id})
                    conn.execute("UPDATE users SET is_admin=? WHERE id=?",
                                 (1 if action == "make-admin" else 0, target_id))
                    conn.commit()
                return self._send_json(200, {"ok": True, "user_id": target_id,
                                             "is_admin": action == "make-admin"})
            if path == "/api/jobs/fetch":
                return self._send_json(200, fetch_remote_jobs())
            if path == "/api/jobs/scrape":
                url = (self._read_json().get("url") or "").strip()
                if not url.startswith(("http://", "https://")):
                    return self._send_json(400, {"error": "provide a valid http(s) job URL"})
                job = scrape_job(url)
                upsert_job(job, user_id=user["id"])
                with db() as conn:
                    row = conn.execute("SELECT * FROM jobs WHERE url=?", (url,)).fetchone()
                return self._send_json(200, job_dict(row, profile=profile,
                                                     user_id=user["id"]))
            m = re.match(r"^/api/jobs/(\d+)/(cover-letter|status|resume-tips|interview-prep)$", path)
            if m:
                job_id, action = int(m.group(1)), m.group(2)
                with db() as conn:
                    row = conn.execute(
                        "SELECT * FROM jobs WHERE id=? AND (user_id IS NULL OR user_id=?)",
                        (job_id, user["id"])).fetchone()
                if not row:
                    return self._send_json(404, {"error": "job not found"})
                job = job_dict(row, profile=profile, user_id=user["id"])
                if action == "cover-letter":
                    data = self._read_json()
                    variant = str(data.get("variant") or "detailed").lower()
                    if variant not in ("short", "detailed", "email"):
                        return self._send_json(400, {"error": "variant must be short, detailed or email"})
                    letter = build_cover_letter(profile, job, variant)
                    return self._send_json(200, {"job_id": job_id, "variant": variant,
                                                 "cover_letter": letter})
                if action == "resume-tips":
                    return self._send_json(200, build_resume_tips(profile, job))
                if action == "interview-prep":
                    return self._send_json(200, build_interview_prep(profile, job))
                data = self._read_json()
                status = data.get("status", "")
                if status and status not in STATUSES:
                    return self._send_json(400, {"error": f"status must be one of {STATUSES}"})
                notes = data.get("notes")
                if set_job_status(user["id"], job_id,
                                  status=status or None,
                                  notes=(str(notes) if notes is not None else None)) is None:
                    return self._send_json(404, {"error": "job not found"})
                with db() as conn:
                    row = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
                return self._send_json(200, job_dict(row, profile=profile,
                                                     user_id=user["id"]))
            return self._send_json(404, {"error": "not found"})
        except Exception as e:  # noqa: BLE001
            return self._send_json(500, {"error": str(e)})


    def do_DELETE(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        try:
            if path == "/api/auth/delete-account":
                user = self._require_auth()
                if not user:
                    return
                with _lock, db() as conn:
                    conn.execute("DELETE FROM sessions WHERE user_id=?", (user["id"],))
                    conn.execute("DELETE FROM job_status WHERE user_id=?", (user["id"],))
                    conn.execute("DELETE FROM profile WHERE user_id=?", (user["id"],))
                    conn.execute("DELETE FROM jobs WHERE user_id=?", (user["id"],))
                    conn.execute("DELETE FROM users WHERE id=?", (user["id"],))
                    conn.commit()
                return self._send_json(200, {"ok": True},
                                       cookies=[self._clear_session_cookie()])
            return self._send_json(404, {"error": "not found"})
        except Exception as e:  # noqa: BLE001
            return self._send_json(500, {"error": str(e)})


if __name__ == "__main__":
    init_db()
    print(f"CareerPlus+ JobPilot {VERSION} running at http://localhost:{PORT}")
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
