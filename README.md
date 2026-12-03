# Snip: URL Shortener with Click Analytics

**A small full stack web app built with Django, PostgreSQL and plain HTML, CSS and JavaScript (no frontend framework).** Paste a long link, get a short one, and see who clicked it and when.

> **Live demo:** **https://snip-url-shortener-18xu.onrender.com**
> **Demo login:** `demo@snip.dev` / `Demo@1234`
>
> Hosted on a free tier: the first visit after 15 minutes of inactivity can take about a minute to load.

---

## Why I built this

To practise the fundamentals of web development without a framework hiding them: HTML forms, CSS layout, JavaScript `fetch()` calls, a small JSON API, a database with indexes, and a deployment I set up myself.

| Job requirement | Where it shows up in this project |
|---|---|
| Python backend | Django views, models, URL routing, form validation |
| HTML, CSS, JavaScript | Hand-written templates, responsive CSS (Flexbox and Grid), vanilla JS for copy-to-clipboard, live form validation and charts |
| REST APIs | `/api/links/` JSON endpoints used by the page's own JavaScript |
| Database design | Two related tables, a unique index for fast lookups, aggregated click stats |
| Git/GitHub | Feature branches, meaningful commits, GitHub Actions CI |
| Problem solving | Short-code generation and collisions, blocking unsafe URLs, redirect performance |
| Docker | `docker compose up` runs the app and PostgreSQL |

---

## Features

### Core
- **Shorten a link:** paste a URL and get `snip-url-shortener-18xu.onrender.com/aB3x9Q`
- **Custom alias (optional):** `snip-url-shortener-18xu.onrender.com/my-portfolio`
- **Expiry date (optional):** expired links show a friendly "This link has expired" page
- **Redirect:** visiting a short link redirects to the original URL with HTTP 302
- **Click tracking:** each visit stores the time, referrer, device type (mobile/desktop/tablet) and browser
- **Analytics page per link:** total clicks, clicks per day (line chart), top referrers, device breakdown (doughnut chart)
- **QR code** for every short link, downloadable as PNG
- **Copy button** using the Clipboard API
- **Accounts:** sign up and log in to manage your links; anonymous users can still create links

### Safety and validation
- Only `http://` and `https://` URLs are accepted (blocks `javascript:` and `data:` links)
- Links pointing back to Snip itself are rejected, which prevents redirect loops
- Custom aliases: 3–30 characters, letters, numbers and dashes only, and reserved words (`admin`, `api`, `login`…) are blocked
- Rate limit: anonymous users can create 10 links per hour per IP
- No raw IP addresses are stored, only the parsed device and browser

### Stretch goals
- [ ] Bulk shorten from a pasted list
- [ ] Password-protected links
- [ ] Dark mode toggle that remembers your choice in `localStorage`

---

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Python 3.12, Django 5 |
| Database | PostgreSQL 16 |
| Frontend | Django templates, plain HTML5, CSS3, vanilla JavaScript (ES6+) |
| Charts | Chart.js (loaded from a CDN) |
| QR codes | `qrcode` Python library |
| User-agent parsing | `user-agents` Python library |
| Static files | WhiteNoise |
| Server | Gunicorn |
| Testing | pytest, pytest-django |
| DevOps | Docker, Docker Compose, GitHub Actions |
| Hosting | Render (free web service) + Neon (free PostgreSQL) |

---

## Database design

```
User 1 ────< Link 1 ────< Click
```

**Link**

| Field | Type | Notes |
|---|---|---|
| id | BigAutoField | |
| owner | FK → User, nullable | `null` for anonymous links |
| code | CharField(30), **unique, indexed** | The short code or custom alias |
| target_url | URLField(2048) | |
| title | CharField(200), blank | Optional label |
| expires_at | DateTimeField, nullable | |
| is_active | Boolean | Owners can disable a link |
| created_at | DateTimeField | |

**Click**

| Field | Type | Notes |
|---|---|---|
| id | BigAutoField | |
| link | FK → Link, indexed | |
| clicked_at | DateTimeField, indexed | |
| referrer | CharField(255), blank | Domain only, e.g. `facebook.com` |
| device | CharField(10) | `mobile`, `tablet`, `desktop`, `bot` |
| browser | CharField(30) | e.g. `Chrome` |

A composite index on `(link_id, clicked_at)` keeps the analytics queries fast.

### How short codes are generated
1. Generate 6 random characters from `[a-zA-Z0-9]` (62⁶ ≈ 56 billion combinations) using Python's `secrets` module.
2. Try to save. If the unique constraint fails (a collision), retry up to 5 times.
3. Random codes are used instead of encoding the database ID so that people can't guess other users' links by counting.

### Why 302 and not 301
A `301 Moved Permanently` gets cached by browsers, so repeat visits would skip the server and clicks wouldn't be counted. `302 Found` makes every visit go through Snip.

---

## Pages and API

### Pages (server-rendered)

| URL | Page |
|---|---|
| `/` | Home: shorten form, result card with copy button and QR code |
| `/dashboard/` | Your links in a table: clicks, created date, status, search box |
| `/links/<code>/stats/` | Analytics with charts |
| `/<code>` | Redirect (or 404 / expired page) |
| `/signup/`, `/login/`, `/logout/` | Accounts |

### JSON API (used by the page's JavaScript)

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/links/` | Create a short link. Body: `{"url": "...", "alias": "optional", "expires_at": "optional"}` |
| GET | `/api/links/` | List your links (login required) |
| PATCH | `/api/links/<code>/` | Change the title, expiry date or active status |
| DELETE | `/api/links/<code>/` | Delete a link |
| GET | `/api/links/<code>/stats/?days=30` | Click stats for charts |

Example response for `/api/links/aB3x9Q/stats/?days=7`:

```json
{
  "total_clicks": 142,
  "daily": [{"date": "2026-11-27", "clicks": 18}, {"date": "2026-11-28", "clicks": 25}],
  "devices": {"mobile": 98, "desktop": 41, "tablet": 3},
  "top_referrers": [{"referrer": "facebook.com", "clicks": 77}, {"referrer": "direct", "clicks": 40}]
}
```

Errors always use the same shape:

```json
{"error": "alias_taken", "message": "That alias is already in use."}
```

---

## Project structure

```
snip/
├── config/                 # settings, test_settings, urls, wsgi
├── links/
│   ├── models.py           # Link, Click
│   ├── services.py         # code generation, URL validation, click recording, stats, rate limit
│   ├── views.py            # page views + redirect view + QR code PNG
│   ├── api.py              # JSON endpoints
│   ├── serializers.py      # Link -> JSON
│   ├── forms.py            # no-JavaScript fallback for the shorten form
│   ├── urls.py
│   ├── management/commands/seed_demo.py
│   └── tests/
├── accounts/               # sign up, log in
├── templates/
│   ├── base.html
│   ├── home.html
│   ├── dashboard.html
│   ├── stats.html
│   └── errors/             # 404.html, expired.html, 500.html
├── static/
│   ├── css/styles.css
│   └── js/
│       ├── common.js       # CSRF-aware fetch() helper, copy buttons, toasts
│       ├── shorten.js      # form submit with fetch(), live validation
│       ├── dashboard.js    # search and delete without page reload
│       └── stats.js        # Chart.js charts
├── Dockerfile
├── docker-compose.yml
├── render.yaml             # optional Render Blueprint
├── .github/workflows/ci.yml
├── requirements.txt
└── .env.example
```

---

## Pre-filled demo data

So the demo doesn't look empty, a seed command creates a demo user, 12 links (a few expired or disabled) and about 3,000 clicks over the last 30 days. More clicks come in on weekdays and from mobile, and referrers include Facebook, LinkedIn, WhatsApp and direct visits.

```bash
python manage.py seed_demo           # does nothing if the demo data already exists
python manage.py seed_demo --reset   # wipe and recreate
```

---

## Running locally

```bash
git clone https://github.com/NaTsu879/snip-url-shortener.git
cd snip-url-shortener
cp .env.example .env
docker compose up --build          # also runs migrate + createcachetable on start
docker compose exec web python manage.py seed_demo
```

Open `http://localhost:8000`.

Without Docker (uses a local SQLite file by default; set `DATABASE_URL` in `.env` for PostgreSQL):

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env
python manage.py migrate && python manage.py createcachetable
python manage.py seed_demo
python manage.py runserver
```

### Environment variables

| Variable | Example |
|---|---|
| `SECRET_KEY` | random 50-character string |
| `DEBUG` | `True` locally, `False` in production |
| `DATABASE_URL` | `postgresql://postgres:postgres@db:5432/snip` |
| `ALLOWED_HOSTS` | `localhost,snip-url-shortener-18xu.onrender.com` |
| `CSRF_TRUSTED_ORIGINS` | **https://snip-url-shortener-18xu.onrender.com** |

---

## Deployment (free)

1. **Database:** create a free project on Neon and copy its connection string (with `?sslmode=require`).
2. **App:** on Render, create a free Web Service from the GitHub repo (or use the included `render.yaml` Blueprint).
   - Build: `pip install -r requirements.txt && python manage.py collectstatic --noinput && python manage.py migrate && python manage.py createcachetable`
   - Start: `gunicorn config.wsgi:application`
   - Health check path: `/health/`
   - Add the environment variables above (`DEBUG=False`).
3. **Seed:** run `python manage.py seed_demo` once from your machine with `DATABASE_URL` pointing at Neon.

`createcachetable` creates the table the anonymous rate limiter uses, so the limit is shared by all Gunicorn workers without needing Redis.

---

## Tests

```bash
pytest          # coverage report included; uses SQLite unless DATABASE_URL is set
```

Covered: code generation and collisions, URL validation (unsafe schemes, self-links), alias rules, redirect status codes, expired and disabled links, click recording, stats aggregation, permissions (you can't see or delete other users' links), rate limiting.

GitHub Actions runs the tests on every push.

---

## What I learned

- How a redirect actually works at the HTTP level, and why 301 vs 302 matters
- Using database constraints and indexes instead of checking in Python first
- Grouping and counting data in SQL with Django's `annotate()` and `TruncDate`
- Writing JavaScript that talks to my own API with `fetch()`, including CSRF tokens
- Debugging production-only problems (static files, `ALLOWED_HOSTS`, HTTPS settings)
