# PulseFlow — Smart Digital Queue Management System

> **Kigali Health Centre, Rwanda**
> A full-stack clinic queue management system built with Flask + vanilla JavaScript, featuring a cinematic city-night UI.

---

## Table of Contents

1. [Overview](#overview)
2. [Tech Stack](#tech-stack)
3. [Project Structure](#project-structure)
4. [Features](#features)
5. [Pages & Portals](#pages--portals)
6. [Setup & Installation](#setup--installation)
7. [Default Credentials](#default-credentials)
8. [API Reference](#api-reference)
9. [Database Schema](#database-schema)
10. [Design System & UI/UX Guide](#design-system--uiux-guide)
11. [Frontend Architecture](#frontend-architecture)
12. [Backend Architecture](#backend-architecture)
13. [What's Complete](#whats-complete)
14. [What's Remaining — Backend](#whats-remaining--backend)
15. [What's Remaining — Frontend](#whats-remaining--frontend)
16. [Production Deployment — VPS / Ubuntu Server](#production-deployment--vps--ubuntu-server)
17. [Production Deployment — Docker](#production-deployment--docker)
18. [Production Deployment — Raspberry Pi (Clinic LAN)](#production-deployment--raspberry-pi-clinic-lan)
19. [Production Deployment — Cloud (Render / Railway)](#production-deployment--cloud-render--railway)
20. [Nginx Configuration](#nginx-configuration)
21. [SSL / HTTPS with Let's Encrypt](#ssl--https-with-lets-encrypt)
22. [Environment Variables](#environment-variables)
23. [Database Backups](#database-backups)
24. [Monitoring & Logging](#monitoring--logging)
25. [Device Setup — Kiosk & TV](#device-setup--kiosk--tv)
26. [Deployment Checklist](#deployment-checklist)
27. [Security Notes](#security-notes)
28. [Contributing Guide](#contributing-guide)

---

## Overview

PulseFlow is a real-time digital queue management system designed for clinic environments. Patients register at a self-service kiosk and receive a numbered ticket. Staff call patients in priority order from their dashboard. A waiting-room display board shows who is being served and who is next. An admin panel provides session management, audit logs, user management, and daily reports.

The system handles three priority tiers — **emergency**, **priority** (elderly/pregnant), and **regular** — with automatic queue sorting.

**Clinic workflow:**
```
Patient → Kiosk (register + get ticket)
              ↓
       Queue (priority sorted)
              ↓
Staff Dashboard → Call Next → Consultation → Mark Served
              ↓
      Display Board (TV shows who is being called)
              ↓
      Admin Panel (reports, resets, user management)
```

---

## Tech Stack

### Backend
| Layer | Technology | Version |
|-------|-----------|---------|
| Language | Python | 3.9+ |
| Framework | Flask | 3.0+ |
| Database | SQLite 3 | WAL mode, FK enforced |
| Auth | Flask sessions + Werkzeug PBKDF2 | — |
| ORM | Raw SQL via `sqlite3` stdlib | No ORM |
| CSV Export | Python `csv` stdlib | — |
| Concurrency | WAL journal mode (thread-safe reads) | — |

### Frontend
| Layer | Technology | Notes |
|-------|-----------|-------|
| Rendering | Vanilla HTML5 / CSS3 / JavaScript | No framework — zero dependencies |
| Background engine | Custom HTML5 Canvas class | `CityNightBackground` — 5 animated layers |
| Fonts | Google Fonts | Playfair Display, DM Sans, JetBrains Mono |
| Animations | CSS keyframes + `requestAnimationFrame` | Delta-time based — frame-rate independent |
| Audio | Web Audio API | Two-tone chime on patient call |
| i18n | Built-in string maps | English / Kinyarwanda |
| HTTP | Native `fetch()` API | No axios / jQuery |

### Infrastructure
| Layer | Technology | Notes |
|-------|-----------|-------|
| Dev server | Flask built-in | Single-threaded — dev only |
| Prod server | Gunicorn | 4 workers recommended |
| Reverse proxy | Nginx | SSL termination + static serving |
| Database | SQLite file | `pulseflow.db` — auto-created |
| Sessions | Flask cookie sessions | HttpOnly, SameSite=Lax |

---

## Project Structure

```
pulse/
│
├── app.py              # Flask backend — all routes, business logic, DB helpers
├── schema.sql          # SQLite schema — 5 tables, indexes, seed accounts
├── requirements.txt    # Python dependencies
├── pulseflow.db        # SQLite database (auto-generated on first run, git-ignored)
│
├── index.html          # Portal landing page — role selector (/)
├── kiosk.html          # Patient self-service kiosk (/kiosk)
├── display.html        # Waiting room TV display board (/display)
├── staff.html          # Doctor / staff dashboard (/staff)
├── admin.html          # Admin management panel (/admin)
│
├── README.md           # This file
│
└── .gitignore          # Should ignore pulseflow.db and .env
```

### app.py internal sections (in order)
```
1.  Imports & app setup
2.  DB helpers: get_db(), query(), execute()
3.  DB initialisation: init_db(), seed accounts
4.  Auth decorators: @login_required, @admin_required
5.  Business logic helpers: get_active_session_id(), get_waiting_queue(),
                            next_ticket_number(), calc_est_wait(), session_stats()
6.  Response helpers: ok(), err(), audit()
7.  Page routes: /, /kiosk, /display, /staff, /admin
8.  Auth endpoints: /auth/login, /auth/logout
9.  Patient endpoints: /api/register
10. Queue endpoints: /api/queue, /api/queue/display
11. Staff action endpoints: /api/call-next, /api/mark-served, /api/mark-noshow,
                            /api/priority, /api/notes
12. Ticket lookup: /api/ticket/<number>, /api/ticket/phone/<phone>
13. Stats: /api/stats
14. Admin endpoints: /api/reset, /api/audit, /api/export, /api/users
15. Entry point: if __name__ == '__main__'
```

---

## Features

### Patient Kiosk (`/kiosk`)
- Full name + phone number registration
- Priority self-declaration: Emergency / Elderly / Pregnant
- Ticket number issued immediately (format: `A-001`, `A-002`, …)
- Estimated wait time shown at registration
- "Check My Number" — look up existing ticket by phone
- Real-time queue position polling every 10s
- Bilingual UI: English ↔ Kinyarwanda (full string map)
- Duplicate detection — same patient, same session returns existing ticket
- Mock data fallback when server is unreachable

### Staff Dashboard (`/staff`)
- Secure login (session-based auth, PBKDF2 hashed passwords)
- Full queue list with colour-coded priority cards (coral/amber/white)
- **Call Next** — pulls highest-priority waiting patient
- **Mark Served** — closes consultation, increments session served count
- **Mark No-Show** — 60-second SVG countdown ring, then auto-marks
- **Escalate Priority** — bump any waiting ticket to higher priority
- Consultation timer — live elapsed HH:MM:SS per patient
- Pace gauge — SVG semicircle arc showing your avg vs session avg
- Quick notes — free-text saved to patient's ticket record
- Live stats chips: Served / Waiting / Avg Wait / Emergencies (count-up animation)
- Keyboard shortcuts: `Alt+N` call next · `Alt+S` served · `Alt+X` no-show
- Mock queue for offline demo

### Queue Display (`/display`)
- Full-screen TV board, server-polls every 5 seconds
- **NOW SERVING** — airport-style 3D flip number reveal animation
- **UP NEXT** — next 3 patients with priority colour-coded left border
- Web Audio two-tone chime (880Hz → 1100Hz, sine wave) on each new call
- Live stats bar: Waiting / Served / Avg Wait / Session start time
- Connection status dot (teal=live, coral=reconnecting)
- Mock data cycling when server unreachable — never shows blank screen

### Portal Landing Page (`/`)
- Role selector: Patient / Staff / Queue Display
- Live stats pulled from `/api/stats` every 10s, count-up animation
- Cinematic city-night canvas background (full intensity)
- 3D card tilt tracking mouse within each card
- Smooth lagging custom cursor ring
- Live clock + date in footer

### Admin Panel (`/admin`)
- Session reset — archives current session, opens fresh one
- Audit log — paginated, every action timestamped with user
- Daily report — hourly chart (7am–5pm) with served / emergency / no-show breakdown
- CSV export — download session data as spreadsheet
- User management — create and delete staff accounts with role assignment
- Queue statistics overview

---

## Pages & Portals

| URL | Page | Auth | Who Uses It |
|-----|------|------|-------------|
| `/` | Portal | None | Everyone — entry point |
| `/kiosk` | Patient Kiosk | None | Patients at reception tablet |
| `/display` | Queue Display | None | Waiting room TV screen |
| `/staff` | Staff Dashboard | Doctor / Admin | Doctors, nurses |
| `/admin` | Admin Panel | Admin only | Clinic manager |

---

## Setup & Installation

### Requirements
- Python 3.9 or higher
- pip
- A modern browser (Chrome, Firefox, Edge, Safari)

### 1. Clone the repository
```bash
git clone https://github.com/k-nizy/pulse.git
cd pulse
```

### 2. (Recommended) Create a virtual environment
```bash
python3 -m venv venv
source venv/bin/activate        # Linux / macOS
venv\Scripts\activate           # Windows
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Set environment variables (optional for dev, required for prod)
```bash
# Linux / macOS
export PULSEFLOW_SECRET="your-random-secret-key-here"

# Windows
set PULSEFLOW_SECRET=your-random-secret-key-here
```

Or create a `.env` file (see [Environment Variables](#environment-variables)).

### 5. Run the development server
```bash
python app.py
```

The database `pulseflow.db` is created automatically on first run. Default staff accounts are seeded. You will see:
```
╔══════════════════════════════════════╗
║   PulseFlow — Queue Management       ║
╠══════════════════════════════════════╣
║  Kiosk  → http://localhost:5000/     ║
║  Staff  → http://localhost:5000/staff║
╚══════════════════════════════════════╝
* Running on http://0.0.0.0:5000
```

### 6. Open in browser
```
http://localhost:5000/          ← Start here (portal)
http://localhost:5000/kiosk     ← Patient kiosk
http://localhost:5000/staff     ← Staff login
http://localhost:5000/display   ← Waiting room TV
http://localhost:5000/admin     ← Admin panel
```

### Reset the database (wipe and start fresh)
```bash
rm pulseflow.db
python app.py   # re-seeds default accounts
```

---

## Default Credentials

| Role | Username | Password | Access |
|------|----------|----------|--------|
| Admin | `admin` | `admin123` | All pages + admin panel |
| Doctor | `doctor` | `pulse123` | Staff dashboard only |

> **Change these immediately** on any real or public-facing deployment.
> New staff accounts can be created from the Admin panel → User Management.

---

## API Reference

### Response envelope
All responses use the same wrapper:
```json
// Success
{ "success": true, "data": { ... } }

// Error
{ "success": false, "error": "Human-readable message" }
```

### Public endpoints (no authentication)

| Method | Endpoint | Body / Params | Description |
|--------|----------|---------------|-------------|
| `POST` | `/api/register` | `name, phone, priority_level, priority_notes` | Register patient, issue ticket |
| `GET` | `/api/queue/display` | — | TV display: serving + next 3 + stats |
| `GET` | `/api/ticket/<ticket_number>` | — | Ticket by number (kiosk polling) |
| `GET` | `/api/ticket/phone/<phone>` | — | Active ticket by phone (Check My Number) |
| `GET` | `/api/stats` | — | Session summary statistics |

### Staff endpoints (session cookie required)

| Method | Endpoint | Body | Description |
|--------|----------|------|-------------|
| `POST` | `/auth/login` | `username, password` | Login — sets session cookie |
| `POST` | `/auth/logout` | — | Clear session |
| `GET` | `/api/queue` | — | Full queue + stats for staff dashboard |
| `POST` | `/api/call-next` | — | Pull next priority patient to serving |
| `POST` | `/api/mark-served` | `ticket_id` | End consultation, record served |
| `POST` | `/api/mark-noshow` | `ticket_id` | Mark patient as no-show |
| `POST` | `/api/priority` | `ticket_id, priority_level` | Escalate/change ticket priority |
| `POST` | `/api/notes` | `ticket_id, notes` | Save free-text note to ticket |
| `GET` | `/api/export` | `fmt=json\|csv` | Daily report (JSON or CSV download) |

### Admin-only endpoints (admin role required)

| Method | Endpoint | Body | Description |
|--------|----------|------|-------------|
| `POST` | `/api/reset` | — | Archive session, open new one |
| `GET` | `/api/audit` | `page, per_page` | Paginated audit log |
| `GET` | `/api/users` | — | List all staff accounts |
| `POST` | `/api/users` | `username, name, password, role` | Create staff account |
| `DELETE` | `/api/users/<id>` | — | Delete staff account |

### Full request/response examples

**Register a patient**
```bash
curl -X POST http://localhost:5000/api/register \
  -H "Content-Type: application/json" \
  -d '{"name":"Esperance Mukamana","phone":"+250780123456","priority_level":1,"priority_notes":"elderly"}'

# Response
{
  "success": true,
  "data": {
    "id": 5,
    "ticket_number": "A-005",
    "patient_name": "Esperance Mukamana",
    "priority_level": 1,
    "status": "waiting",
    "position": 2,
    "total_ahead": 1,
    "est_wait_mins": 9,
    "joined_at": "2026-03-25 09:14:32"
  }
}
```

**Login as staff**
```bash
curl -X POST http://localhost:5000/auth/login \
  -H "Content-Type: application/json" \
  -c cookies.txt \
  -d '{"username":"doctor","password":"pulse123"}'
```

**Call next patient**
```bash
curl -X POST http://localhost:5000/api/call-next \
  -b cookies.txt
```

**Mark as served**
```bash
curl -X POST http://localhost:5000/api/mark-served \
  -H "Content-Type: application/json" \
  -b cookies.txt \
  -d '{"ticket_id": 5}'
```

**Download CSV report**
```bash
curl http://localhost:5000/api/export?fmt=csv \
  -b cookies.txt \
  -o report.csv
```

---

## Database Schema

### Entity Relationship
```
patients ──< queue_tickets >── sessions
                  │
              audit_logs >── users
```

### `patients`
| Column | Type | Constraint | Notes |
|--------|------|-----------|-------|
| `id` | INTEGER | PK AUTOINCREMENT | |
| `name` | TEXT | NOT NULL | Full name |
| `phone` | TEXT | NOT NULL | Indexed — natural lookup key |
| `created_at` | TEXT | DEFAULT now | ISO datetime |

### `sessions`
| Column | Type | Constraint | Notes |
|--------|------|-----------|-------|
| `id` | INTEGER | PK AUTOINCREMENT | |
| `date` | TEXT | NOT NULL | ISO date `YYYY-MM-DD` |
| `started_at` | TEXT | NOT NULL | Session open time |
| `reset_at` | TEXT | NULLABLE | Set when archived |
| `total_served` | INTEGER | DEFAULT 0 | Incremented on mark-served |
| `is_active` | INTEGER | DEFAULT 1 | Only one active session at a time |

### `queue_tickets`
| Column | Type | Constraint | Notes |
|--------|------|-----------|-------|
| `id` | INTEGER | PK AUTOINCREMENT | |
| `patient_id` | INTEGER | FK → patients | |
| `session_id` | INTEGER | FK → sessions | |
| `ticket_number` | TEXT | UNIQUE per session | `A-001` format |
| `priority_level` | INTEGER | DEFAULT 0 | 0=regular · 1=priority · 2=emergency |
| `priority_notes` | TEXT | DEFAULT '' | `elderly` · `pregnant` · `emergency` |
| `status` | TEXT | DEFAULT 'waiting' | `waiting` → `serving` → `served` / `noshow` |
| `position` | INTEGER | NULLABLE | Queue snapshot |
| `joined_at` | TEXT | NOT NULL | Registration timestamp |
| `called_at` | TEXT | NULLABLE | When staff called patient |
| `served_at` | TEXT | NULLABLE | When consultation ended |
| `notes` | TEXT | DEFAULT '' | Staff quick notes |

### `users`
| Column | Type | Constraint | Notes |
|--------|------|-----------|-------|
| `id` | INTEGER | PK AUTOINCREMENT | |
| `username` | TEXT | UNIQUE NOT NULL | Login identifier |
| `name` | TEXT | NOT NULL | Display name |
| `password_hash` | TEXT | NOT NULL | Werkzeug PBKDF2 hash |
| `role` | TEXT | DEFAULT 'doctor' | `doctor` or `admin` |
| `created_at` | TEXT | DEFAULT now | |
| `last_active` | TEXT | NULLABLE | Updated on each login |

### `audit_logs`
| Column | Type | Constraint | Notes |
|--------|------|-----------|-------|
| `id` | INTEGER | PK AUTOINCREMENT | |
| `user_id` | INTEGER | FK NULLABLE | NULL for patient-originated events |
| `action` | TEXT | NOT NULL | e.g. `Patient called`, `Staff login` |
| `ticket_id` | INTEGER | FK NULLABLE | |
| `timestamp` | TEXT | DEFAULT now | |
| `details` | TEXT | DEFAULT '' | Extra context string |

### Queue priority sort
```sql
ORDER BY
  CASE priority_level WHEN 2 THEN 0 WHEN 1 THEN 1 ELSE 2 END,
  joined_at ASC
-- Emergency first → Priority → Regular, then FIFO within each tier
```

---

## Design System & UI/UX Guide

This section is for developers working on the frontend. All pages share a strict design token system defined in `:root` CSS variables.

### Colour Palette
| Token | Hex | Usage |
|-------|-----|-------|
| `--pulse-navy` / `--navy` | `#0A1628` | Page background, darkest surface |
| `--pulse-deep` / `--deep` | `#111E35` | Cards, panels, elevated surfaces |
| `--pulse-surface` | `#1A2845` | Inputs, secondary surfaces |
| `--pulse-amber` / `--amber` | `#F5A623` | Primary brand colour — CTAs, highlights, patient |
| `--pulse-coral` / `--coral` | `#FF6B6B` | Emergency, no-show, errors, warnings |
| `--pulse-teal` / `--teal` | `#00C9A7` | Success, served, staff, live indicators |
| `--pulse-white` / `--white` | `#F0F4FF` | Body text, headings |
| `--pulse-muted` / `--muted` | `#8899AA` | Secondary text, labels, placeholders |
| `--pulse-border` / `--border` | `rgba(255,255,255,0.08)` | Card borders, dividers |
| `--pulse-glass` / `--glass` | `rgba(255,255,255,0.04-0.05)` | Glass-morphism backgrounds |
| `--indigo` | `#6C8EFF` | Display screen accent (portal only) |

### Typography
| Token | Family | Usage |
|-------|--------|-------|
| `--font-d` / `--font-display` | Playfair Display | Headings, ticket numbers, hero text |
| `--font-b` / `--font-body` | DM Sans | All body copy, buttons, labels |
| `--font-m` / `--font-mono` | JetBrains Mono | Ticket numbers, clocks, stats values, code |

### Spacing & Shape
| Token | Value | Usage |
|-------|-------|-------|
| `--pill` | `9999px` | Fully rounded pills — badges, buttons |
| `--card` / `--radius-card` | `14–24px` | Card border-radius |
| `--tr` / `--transition` | `0.2–0.28s ease` | All interactive transitions |

### Glow shadows (used on hover)
```css
--amber-glow:  0 0 24-32px rgba(245,166,35,0.3-0.4)
--teal-glow:   0 0 20-24px rgba(0,201,167,0.3-0.4)
--coral-glow:  0 0 20-24px rgba(255,107,107,0.3-0.4)
```

### Standard component patterns

**Glass card**
```css
background: rgba(17,30,53,0.70-0.92);
border: 1px solid rgba(255,255,255,0.07-0.12);
border-radius: 18-24px;
backdrop-filter: blur(16-20px);
```

**Pill badge**
```css
padding: 3-4px 10-12px;
border-radius: 9999px;
font-size: 10-11px;
font-weight: 700;
letter-spacing: 0.10-0.15em;
text-transform: uppercase;
```

**Primary button (amber)**
```css
background: var(--amber);
color: var(--navy);
border-radius: 9999px;
padding: 12-14px 24px;
font-weight: 700;
/* hover: */ box-shadow: 0 0 32px rgba(245,166,35,0.4);
             transform: translateY(-1px);
```

**Outline button (teal/coral)**
```css
background: transparent;
border: 1.5px solid var(--teal); /* or --coral */
color: var(--teal);
border-radius: 9999px;
/* hover: */ background: rgba(0,201,167,0.1);
```

### Background intensity guide
All pages use `CityNightBackground` at different intensities to match the mood of each page:

| Page | Intensity | Speed | Rationale |
|------|-----------|-------|-----------|
| `index.html` | `1.05` | `0.88` | Showstopper — full cinematic effect for first impression |
| `kiosk.html` | `0.85` | `0.90` | Welcoming — visible but not distracting for patients |
| `display.html` | `1.20` | `0.95` | Dramatic — TV screen, needs visual presence from far away |
| `staff.html` | `0.40` | `0.60` | Subtle — calm for clinical work, doesn't distract doctor |
| `admin.html` | `0.30` | `0.50` | Minimal — tool-focused panel, background should not compete |

### Animation conventions
- **Entry animations**: `riseIn` (Y+22px → 0, opacity 0→1), `cardUp` (Y+36px + scale 0.96 → 1)
- **Hover lifts**: `translateY(-4 to -8px)` depending on card size
- **Hover glows**: radial-gradient from accent colour at 8-10% opacity
- **Count-up numbers**: `1 - (1-p)^3` cubic easing over 500-700ms
- **Flip animation** (display board): `perspective:600px`, flipOut (0°→90°) → flipIn (-90°→0°) with 250ms gap
- **Delta-time rule**: all canvas motion multiplied by `dt * 60` — frame-rate independent at any FPS

---

## Frontend Architecture

### CityNightBackground class
The canvas background engine is embedded inline in each HTML file (no external JS file). The class is self-contained and identical across all pages except for the init options.

```javascript
// Constructor
const bg = new CityNightBackground('canvas-element-id', {
  intensity: 1.0,   // 0.0–1.5 — scales opacity of all layers
  speed: 1.0,       // 0.0–1.5 — scales all movement velocities
});
bg.start();  // begin animation loop
bg.stop();   // pause
bg.resize(); // call on window resize (auto-bound internally)

// Layer toggles (for debugging)
bg.layers.windows = true;   // flickering city windows
bg.layers.bokeh   = true;   // floating light orbs
bg.layers.rain    = true;   // diagonal rain streaks
bg.layers.streaks = true;   // horizontal/vertical light streaks
bg.layers.fog     = true;   // depth vignette fog
```

**Five canvas layers (draw order):**
1. `#0A1628` solid fill (base)
2. **Windows** — 22×15 grid of flickering warm/cool rectangles with radial glow
3. **Bokeh** — 45 radial-gradient orbs drifting with torus wrap (6-colour palette)
4. **Rain** — 80 diagonal drops at 75°, alpha 0.09–0.24
5. **Streaks** — 15 horizontal/vertical light trails (car lights), fade in/out
6. **Fog** — radial depth gradient darkening edges

**Z-index layer stack (every page):**
```
z-index: 0  →  <canvas> (CityNightBackground)
z-index: 1  →  .vignette-overlay (CSS radial gradient)
z-index: 2  →  .noise-overlay / .grain (animated film grain SVG)
z-index: 3+ →  UI content
z-index: 999 → Login overlays / modals
z-index: 9999 → Toast notifications / cursor ring
```

### How polling works
All pages use plain `setInterval` + `fetch()` — no WebSockets yet.

| Page | Polls | Interval | Endpoint |
|------|-------|----------|----------|
| kiosk | Queue position after registration | 10s | `/api/ticket/<number>` |
| display | Full display refresh | 5s | `/api/queue/display` |
| staff | Full queue refresh | 8s | `/api/queue` |
| portal | Stats strip | 10s | `/api/stats` |

### i18n (kiosk only)
String maps for EN and RW are stored in a `STRINGS` object at the top of `kiosk.html`. To add a new language:
```javascript
STRINGS.fr = {
  'clinic-badge': 'CENTRE DE SANTÉ DE KIGALI',
  'btn-join': 'Rejoindre la file',
  // ... all keys from STRINGS.en
};
```
Then add a language toggle button and call `setLang('fr')`.

### Adding a new page
1. Copy the background boilerplate (canvas + vignette + grain) from any existing page
2. Initialize `CityNightBackground` with appropriate intensity/speed
3. Add a Flask route in `app.py`:
   ```python
   @app.route("/mypage")
   def mypage():
       return send_from_directory(".", "mypage.html")
   ```
4. Add a link card on `index.html` if it's a user-facing portal

---

## Backend Architecture

### Request lifecycle
```
Browser → Flask route → decorator checks (login_required, admin_required)
       → business logic (get_active_session_id, queue helpers)
       → query() / execute() → SQLite
       → ok() / err() envelope → JSON response
```

### Key helper functions in app.py

| Function | Purpose |
|----------|---------|
| `get_active_session_id()` | Returns current session ID; creates one if none exists |
| `get_waiting_queue(session_id)` | Priority-sorted waiting tickets |
| `get_full_queue(session_id)` | All tickets (serving + waiting) for staff view |
| `next_ticket_number(session_id)` | Generates `A-001`, `A-002`, etc. for the session |
| `calc_est_wait(position, session_id)` | Wait estimate based on position × avg service time |
| `session_stats(session_id)` | Served count, waiting count, avg wait, emergency count |
| `audit(action, ticket_id, details)` | Appends to audit_logs with current user |
| `ok(data)` | Returns `{"success": true, "data": data}` |
| `err(msg, status)` | Returns `{"success": false, "error": msg}` |

### Adding a new API endpoint
```python
@app.route("/api/my-endpoint", methods=["POST"])
@login_required          # remove if public
@admin_required          # add if admin-only
def api_my_endpoint():
    data = request.get_json(force=True) or {}

    # validate
    ticket_id = data.get("ticket_id")
    if not ticket_id:
        return err("ticket_id required")

    # query
    ticket = query("SELECT * FROM queue_tickets WHERE id = ?", (ticket_id,), one=True)
    if not ticket:
        return err("Ticket not found", 404)

    # mutate
    execute("UPDATE queue_tickets SET ... WHERE id = ?", (..., ticket_id))

    # log
    audit("My action", ticket_id=ticket_id, details=f"ticket={ticket['ticket_number']}")

    return ok({"ticket_id": ticket_id})
```

---

## What's Complete

### Backend ✅
- [x] SQLite database with WAL mode and foreign keys
- [x] Session-based authentication with PBKDF2 password hashing
- [x] Role-based access control (`doctor` / `admin`)
- [x] Patient registration with per-session duplicate detection
- [x] Priority queue sorting (emergency → priority → regular → FIFO)
- [x] Ticket number generation per session (`A-001`, `A-002`, …)
- [x] Full queue state endpoint for staff dashboard
- [x] Lightweight display endpoint (serving + next 3) for TV board
- [x] Ticket lookup by number and by phone
- [x] Call-next, mark-served, mark-noshow actions
- [x] Priority escalation
- [x] Quick notes per ticket
- [x] Session reset (archive + new session, lingering tickets closed)
- [x] Audit log — every action with user + timestamp
- [x] Daily report — hourly breakdown 7am–5pm grid
- [x] CSV export
- [x] User management (list, create, delete)
- [x] Estimated wait time calculation
- [x] Stats endpoint (waiting, served, avg wait, emergency count, peak hour)
- [x] Python 3.9 compatible

### Frontend ✅
- [x] Portal landing page — two-column split, 3D card tilt, live stats
- [x] Patient kiosk — registration, ticket reveal, lookup, i18n (EN/RW)
- [x] Staff dashboard — queue, actions, pace gauge, notes, timer, keyboard shortcuts
- [x] Waiting room display — flip animation, chime, priority borders, mock fallback
- [x] Admin panel — stats, audit log, hourly chart, user management, CSV
- [x] CityNightBackground canvas engine on all pages
- [x] Film grain + vignette on all pages
- [x] Glass-morphism panels and cards
- [x] Responsive layouts with mobile breakpoints

---

## What's Remaining — Backend

### 🔴 Critical — Must have before production

**1. SMS Notifications**
Patients should be texted when their number is called — especially if they step away.
- Integrate **Africa's Talking SMS API** (Rwanda, cheapest local option) or Twilio
- Trigger inside `/api/call-next` after updating status to `serving`
- SMS body: `"PulseFlow: Ticket A-042 is now being called. Please come to the consultation room. - Kigali Health Centre"`
- Add `sms_sent_at TEXT` column to `queue_tickets`
- Add `AT_API_KEY`, `AT_USERNAME`, `AT_SENDER_ID` to environment variables
- Fail gracefully — if SMS fails, the call-next action should still succeed

**2. Secure Secret Key + .env**
- `app.secret_key` has a hardcoded dev fallback — must never reach production
- Install `python-dotenv`, load a `.env` file
- Add `.env` to `.gitignore` immediately (if not already)
- Generate a proper secret: `python -c "import secrets; print(secrets.token_hex(32))"`

**3. Production WSGI Server**
- Flask's built-in server is single-threaded and not suitable for any real traffic
- Use **Gunicorn**: `gunicorn -w 4 -b 127.0.0.1:5000 app:app`
- Behind Nginx as reverse proxy (see [Nginx Configuration](#nginx-configuration))

**4. HTTPS / TLS**
- All cookies and patient data travel in plaintext over HTTP right now
- Use **Let's Encrypt** + Certbot with Nginx
- Once HTTPS is active, add to `app.py`:
  ```python
  app.config["SESSION_COOKIE_SECURE"] = True
  ```

---

### 🟡 Important — Should have soon after launch

**5. Real-time Push (Server-Sent Events)**
- All pages currently poll on a timer — the display polls every 5s, staff every 8s
- Replace with **SSE** (`text/event-stream`) so the display updates instantly when a patient is called
- Flask implementation (no extra library needed):
  ```python
  @app.route("/api/stream")
  def stream():
      def event_generator():
          while True:
              data = json.dumps(get_display_state())
              yield f"data: {data}\n\n"
              time.sleep(1)
      return Response(event_generator(), mimetype="text/event-stream")
  ```
- Frontend: replace `setInterval(fetchAndUpdate, 5000)` with `new EventSource('/api/stream')`

**6. Password Change Endpoint**
- Staff cannot change their own password through the app
- Add `POST /api/users/<id>/password`:
  ```json
  { "old_password": "...", "new_password": "..." }
  ```
- Admin can change any user's password without `old_password` check
- Frontend: Add "Change Password" modal to staff dashboard settings

**7. Multi-Room / Multi-Doctor Support**
- System currently assumes a single consultation room
- Schema changes needed:
  - Add `room_id` to `users` table
  - Add `assigned_room` to `queue_tickets`
  - Add a `rooms` table: `id, name, is_active`
- Each doctor's `/api/call-next` pulls from their room's sub-queue
- Display board shows multiple room columns
- This is a significant refactor — plan carefully

**8. Automatic Daily Session Reset**
- Currently a human must hit the reset button each morning
- Add a background thread or use **APScheduler**:
  ```python
  from apscheduler.schedulers.background import BackgroundScheduler
  scheduler = BackgroundScheduler()
  scheduler.add_job(auto_reset_session, 'cron', hour=0, minute=0)
  scheduler.start()
  ```
- Or a simple Linux cron job that hits `POST /api/reset` at midnight

**9. Rate Limiting**
- `/api/register` is fully public — anyone can spam the queue with fake patients
- Install **Flask-Limiter**:
  ```bash
  pip install flask-limiter
  ```
  ```python
  from flask_limiter import Limiter
  limiter = Limiter(app, key_func=get_remote_address)

  @app.route("/api/register", methods=["POST"])
  @limiter.limit("10 per minute")
  def api_register(): ...
  ```
- Also rate-limit `/auth/login` to prevent brute force: `5 per minute`

**10. Backend Input Validation**
- Phone number validation only happens on the frontend — bypass with curl and anything goes
- Add server-side validation:
  ```python
  import re
  PHONE_RE = re.compile(r'^\+?250[0-9]{9}$|^07[0-9]{8}$')
  if not PHONE_RE.match(phone):
      return err("Invalid phone number format")
  ```
- Sanitise `name` and `notes` fields — strip HTML tags before storing

**11. CSRF Protection**
- POST endpoints have no CSRF tokens — vulnerable to cross-site request forgery
- Install **Flask-WTF** or implement a manual token:
  ```python
  from flask_wtf.csrf import CSRFProtect
  csrf = CSRFProtect(app)
  ```
- All state-changing POSTs must include the CSRF token in headers

---

### 🟢 Nice to Have — Future roadmap

**12. Historical Analytics**
- Reports only show the current session — no way to see yesterday or last month
- Add `GET /api/reports/history?from=YYYY-MM-DD&to=YYYY-MM-DD`
- Query across archived sessions
- Return: daily totals, no-show rates, avg wait trends, peak day/hour

**13. Patient Visit History**
- Phone is stored but never cross-referenced across sessions
- Add `GET /api/patient/<phone>/history`
- Show all previous visits, priority flags, notes from past tickets

**14. QR Code on Ticket**
- Ticket screen has a QR placeholder but nothing real is generated
- Add `GET /api/ticket/<number>/qr` returning a PNG image
- Install: `pip install qrcode[pil]`
- QR links to `/kiosk?check=<ticket_number>` so patient can self-check on their phone

**15. Staff Performance Per Doctor**
- Currently no tracking of which doctor called which patient
- Add `called_by_user_id INTEGER FK` to `queue_tickets`
- Populate in `/api/call-next` with `session['user_id']`
- Expose `GET /api/users/<id>/stats`:
  - Patients served today, avg consultation time, on-time rate vs session avg

**16. No-Show Requeue**
- No-show tickets are permanently closed — latecomers who arrive 5 minutes late are rejected
- Add `POST /api/ticket/<id>/requeue`
- Moves ticket back to `waiting` status at the end of the queue
- Accessible from the staff dashboard actions panel

**17. Patient Ticket Cancellation**
- Patients can't remove themselves from the queue if they need to leave
- Add `POST /api/ticket/<id>/cancel` — verify ownership via phone number match
- Updates status to `cancelled` (add to the status enum)
- Cleans up queue, improves wait time accuracy

**18. Scheduled Database Backup**
- `pulseflow.db` is the single source of truth — if it's lost, everything is lost
- Add `GET /api/admin/backup` (admin only) to download the SQLite file directly
- Set up a cron job to backup to external storage daily:
  ```bash
  0 2 * * * cp /path/to/pulseflow.db /backups/pulseflow-$(date +\%Y\%m\%d).db
  ```

**19. Appointment Pre-booking**
- Currently walk-in only — patients cannot book a time slot in advance
- Add a `bookings` table: `id, patient_id, scheduled_date, scheduled_time, status`
- At scheduled time, automatically insert a ticket into the queue
- Frontend: add booking form to kiosk

**20. Notification Preferences**
- WhatsApp Business API is widely used in Rwanda — more reliable than SMS for many patients
- Integrate WhatsApp Cloud API for ticket notifications
- Let patient choose: SMS vs WhatsApp at registration

---

## What's Remaining — Frontend

**1. Admin panel cinematic upgrade**
- `admin.html` is the only page without the `CityNightBackground` canvas engine
- Follow the same pattern as `staff.html` — add canvas, vignette, grain layers
- Use `intensity: 0.30, speed: 0.50` (most subtle — tool-heavy interface)

**2. Real QR code on kiosk ticket screen**
- The ticket reveal screen shows a QR placeholder
- Once the backend `/api/ticket/<number>/qr` endpoint exists, replace placeholder with `<img src="/api/ticket/A-042/qr">`

**3. Staff password change modal**
- Add a gear/settings icon to the staff dashboard top bar
- Slide-in panel with old password + new password + confirm fields
- Calls `POST /api/users/<id>/password`

**4. PWA / Offline support for kiosk**
- Add a `manifest.json` and `sw.js` Service Worker
- Cache kiosk HTML, fonts, and assets on first load
- Store registrations in `localStorage` when offline, sync on reconnect
- Critical for unreliable clinic internet

**5. Multi-language expansion**
- Kiosk supports EN/RW
- French (`fr`) would serve Congolese patients common in Rwanda
- Swahili (`sw`) for broader East African reach
- String maps are already structured for easy extension

**6. Tablet-optimised kiosk layout**
- Current kiosk layout is designed for landscape tablets
- Add a proper portrait phone layout for walk-up use on phones
- Increase touch target sizes: buttons min `56px` height, inputs min `52px`

**7. Accessibility (a11y)**
- Add `aria-live="polite"` regions for queue status updates
- Ensure colour contrast ratios meet WCAG AA (4.5:1 for body text)
- Add `role="alert"` to toast notifications
- Add keyboard focus styles (currently stripped by `outline: none`)
- Screen reader labels for all icon-only buttons

---

## Production Deployment — VPS / Ubuntu Server

Tested on Ubuntu 22.04 LTS. This is the recommended deployment method for a dedicated server.

### 1. Server setup
```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install Python, Nginx, Certbot
sudo apt install -y python3 python3-pip python3-venv nginx certbot python3-certbot-nginx

# Create app user (don't run as root)
sudo useradd -m -s /bin/bash pulseflow
sudo su - pulseflow
```

### 2. Clone and install
```bash
git clone https://github.com/k-nizy/pulse.git
cd pulse
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
pip install gunicorn
```

### 3. Environment file
```bash
# /home/pulseflow/pulse/.env
cat > .env << 'EOF'
PULSEFLOW_SECRET=your-very-long-random-secret-here-minimum-32-chars
EOF
chmod 600 .env
```

Install python-dotenv and load it at the top of `app.py`:
```python
from dotenv import load_dotenv
load_dotenv()
```

### 4. Test Gunicorn
```bash
cd /home/pulseflow/pulse
source venv/bin/activate
gunicorn -w 4 -b 127.0.0.1:5000 app:app
# Should start without errors — Ctrl+C to stop
```

### 5. Systemd service (auto-start on reboot)
```bash
sudo nano /etc/systemd/system/pulseflow.service
```

```ini
[Unit]
Description=PulseFlow Queue Management
After=network.target

[Service]
User=pulseflow
WorkingDirectory=/home/pulseflow/pulse
Environment="PATH=/home/pulseflow/pulse/venv/bin"
EnvironmentFile=/home/pulseflow/pulse/.env
ExecStart=/home/pulseflow/pulse/venv/bin/gunicorn -w 4 -b 127.0.0.1:5000 --timeout 120 app:app
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable pulseflow
sudo systemctl start pulseflow
sudo systemctl status pulseflow   # should show "active (running)"
```

### 6. Configure Nginx (see [Nginx Configuration](#nginx-configuration))

### 7. Enable HTTPS (see [SSL / HTTPS with Let's Encrypt](#ssl--https-with-lets-encrypt))

---

## Production Deployment — Docker

### Dockerfile
Create `Dockerfile` in the project root:

```dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn

COPY . .

EXPOSE 5000

CMD ["gunicorn", "-w", "4", "-b", "0.0.0.0:5000", "--timeout", "120", "app:app"]
```

### docker-compose.yml
```yaml
version: '3.8'

services:
  pulseflow:
    build: .
    restart: always
    ports:
      - "5000:5000"
    environment:
      - PULSEFLOW_SECRET=${PULSEFLOW_SECRET}
    volumes:
      - ./data:/app/data          # persist DB outside container
    env_file:
      - .env
```

If you use a volume for the DB, update `DB_PATH` in `app.py`:
```python
DB_PATH = os.path.join(os.path.dirname(__file__), "data", "pulseflow.db")
```

### Build and run
```bash
docker compose up -d
docker compose logs -f          # watch logs
docker compose down             # stop
```

### .dockerignore
```
pulseflow.db
.env
venv/
__pycache__/
*.pyc
```

---

## Production Deployment — Raspberry Pi (Clinic LAN)

Ideal for a clinic with no internet — everything runs on a local network.

### Hardware recommendations
- Raspberry Pi 4 (4GB RAM minimum) or any x86 mini-PC
- SSD over SD card — SQLite is write-heavy and SD cards degrade fast
- UPS (uninterruptible power supply) to prevent DB corruption on power loss

### Setup on Raspberry Pi OS (64-bit)
```bash
sudo apt update && sudo apt install -y python3-pip python3-venv nginx

git clone https://github.com/k-nizy/pulse.git
cd pulse
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt gunicorn
```

Follow the same systemd service steps as the VPS setup above.

### Network setup
```bash
# Find Pi's IP address
hostname -I
# e.g. 192.168.1.86

# Configure devices:
# Kiosk tablet:     http://192.168.1.86/kiosk
# Waiting room TV:  http://192.168.1.86/display
# Doctor laptop:    http://192.168.1.86/staff
# Admin PC:         http://192.168.1.86/admin
```

### Offline fonts
Google Fonts require internet. For full offline operation:
```bash
# Download fonts
mkdir -p static/fonts
curl -o static/fonts/playfair.woff2 "https://fonts.gstatic.com/s/playfairdisplay/v36/..."
# (get URLs from Google Fonts CSS)
```
Then replace the Google Fonts `<link>` tags in each HTML with `@font-face` declarations pointing to `/static/fonts/`.

---

## Production Deployment — Cloud (Render / Railway)

Both platforms support Python/Flask apps with zero server management.

### Render (render.com)

1. Push code to GitHub
2. New Web Service → Connect repo
3. **Build command**: `pip install -r requirements.txt`
4. **Start command**: `gunicorn app:app`
5. **Environment variables**: Add `PULSEFLOW_SECRET` in the dashboard
6. **Disk**: Add a persistent disk mounted at `/data` — update `DB_PATH` to `/data/pulseflow.db`

Add `render.yaml` for infrastructure-as-code:
```yaml
services:
  - type: web
    name: pulseflow
    env: python
    buildCommand: pip install -r requirements.txt
    startCommand: gunicorn app:app
    disk:
      name: pulseflow-data
      mountPath: /data
      sizeGB: 1
    envVars:
      - key: PULSEFLOW_SECRET
        generateValue: true
```

### Railway (railway.app)

1. `railway login` then `railway init`
2. Add `PULSEFLOW_SECRET` env variable in dashboard
3. Add `Procfile`:
   ```
   web: gunicorn app:app
   ```
4. `railway up`

> **Note:** Both platforms use ephemeral filesystems by default — SQLite will be wiped on redeploy unless you attach persistent storage. Always add a persistent volume for `pulseflow.db`.

---

## Nginx Configuration

Place this file at `/etc/nginx/sites-available/pulseflow`:

```nginx
server {
    listen 80;
    server_name yourdomain.com www.yourdomain.com;
    # Redirect HTTP to HTTPS (after SSL is configured)
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl http2;
    server_name yourdomain.com www.yourdomain.com;

    # SSL certs (Certbot fills these in)
    ssl_certificate     /etc/letsencrypt/live/yourdomain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/yourdomain.com/privkey.pem;
    include             /etc/letsencrypt/options-ssl-nginx.conf;
    ssl_dhparam         /etc/letsencrypt/ssl-dhparams.pem;

    # Security headers
    add_header X-Frame-Options "SAMEORIGIN";
    add_header X-Content-Type-Options "nosniff";
    add_header Referrer-Policy "strict-origin-when-cross-origin";
    add_header Content-Security-Policy "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; img-src 'self' data:;";

    # Proxy to Gunicorn
    location / {
        proxy_pass         http://127.0.0.1:5000;
        proxy_set_header   Host $host;
        proxy_set_header   X-Real-IP $remote_addr;
        proxy_set_header   X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header   X-Forwarded-Proto $scheme;
        proxy_read_timeout 120s;
        proxy_buffering    off;    # important for SSE streams when implemented
    }

    # Larger body for file uploads (future use)
    client_max_body_size 10M;

    # Gzip compression
    gzip on;
    gzip_types text/plain text/css application/javascript application/json;
    gzip_min_length 1000;
}
```

Enable and test:
```bash
sudo ln -s /etc/nginx/sites-available/pulseflow /etc/nginx/sites-enabled/
sudo nginx -t          # test config — must say "ok"
sudo systemctl reload nginx
```

---

## SSL / HTTPS with Let's Encrypt

```bash
# Install Certbot (if not already)
sudo apt install certbot python3-certbot-nginx

# Get certificate (replace with your actual domain)
sudo certbot --nginx -d yourdomain.com -d www.yourdomain.com

# Certbot auto-renews — test the renewal timer
sudo certbot renew --dry-run

# Auto-renewal is handled by a systemd timer:
sudo systemctl status certbot.timer
```

After SSL is active, update `app.py`:
```python
app.config["SESSION_COOKIE_SECURE"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Strict"   # upgrade from Lax
```

---

## Environment Variables

Create a `.env` file in the project root (never commit this):

```bash
# .env — copy this template and fill in values

# Required in production
PULSEFLOW_SECRET=change-this-to-a-long-random-string-minimum-32-characters

# SMS (Africa's Talking — when implemented)
AT_API_KEY=your-africas-talking-api-key
AT_USERNAME=your-username
AT_SENDER_ID=PulseFlow

# Optional: override database path
# DB_PATH=/data/pulseflow.db

# Optional: override server port
# PORT=5000
```

Generate a secure secret key:
```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

Add to `.gitignore`:
```
.env
pulseflow.db
venv/
__pycache__/
*.pyc
*.pyo
```

---

## Database Backups

### Manual backup
```bash
# Download a copy of the live database
sqlite3 pulseflow.db ".backup backup-$(date +%Y%m%d-%H%M%S).db"

# Or simply copy the file (safe with WAL mode)
cp pulseflow.db backups/pulseflow-$(date +%Y%m%d).db
```

### Automated daily backup (cron)
```bash
# Open crontab
crontab -e

# Add this line — backs up at 2am daily, keeps 30 days
0 2 * * * cp /home/pulseflow/pulse/pulseflow.db /home/pulseflow/backups/pulseflow-$(date +\%Y\%m\%d).db && find /home/pulseflow/backups -name "*.db" -mtime +30 -delete
```

### Backup to cloud storage (optional)
```bash
# Install AWS CLI or rclone, then:
0 3 * * * rclone copy /home/pulseflow/backups/ remote:pulseflow-backups/
```

### Restore from backup
```bash
# Stop the app first
sudo systemctl stop pulseflow

# Replace database
cp backups/pulseflow-20260325.db pulseflow.db

# Restart
sudo systemctl start pulseflow
```

---

## Monitoring & Logging

### View live application logs
```bash
# Systemd journal (Gunicorn output)
sudo journalctl -u pulseflow -f

# Last 100 lines
sudo journalctl -u pulseflow -n 100
```

### Nginx access logs
```bash
sudo tail -f /var/log/nginx/access.log
sudo tail -f /var/log/nginx/error.log
```

### Simple uptime monitoring (free options)
- **UptimeRobot** (uptimerobot.com) — monitors your URL every 5 minutes, alerts by email/SMS if down
- **Betterstack** — more detailed, free tier available
- Configure a health check endpoint (add to `app.py`):
  ```python
  @app.route("/health")
  def health():
      return ok({"status": "ok", "db": "connected"})
  ```
  Then point your uptime monitor to `https://yourdomain.com/health`.

### Disk space alert
SQLite grows over time. Set a cron alert:
```bash
# Alert if disk over 80% full
0 * * * * df -h / | awk 'NR==2{if(+$5>80) print "Disk "$5" full on PulseFlow server"}' | mail -s "Disk Alert" you@email.com
```

---

## Device Setup — Kiosk & TV

### Kiosk tablet (patient self-service)
Lock the tablet to `/kiosk` so patients cannot navigate away.

**Android (Chrome)**
1. Enable Developer Options
2. Install **Fully Kiosk Browser** (paid, ~$7) — most reliable option
3. Set start URL to `http://your-server/kiosk`
4. Enable "Motion Detection" to wake screen on approach

**Chrome / Chromium (any OS)**
```bash
# Launch in kiosk mode — hides address bar, prevents navigation
chromium-browser --kiosk --noerrdialogs --disable-infobars http://your-server/kiosk

# On Raspberry Pi touchscreen
DISPLAY=:0 chromium-browser --kiosk http://your-server/kiosk
```

**Windows**
```batch
start "" "C:\Program Files\Google\Chrome\Application\chrome.exe" --kiosk --noerrdialogs http://your-server/kiosk
```

### Waiting room display TV
The display page is designed for 1080p (Full HD) or 4K screens in landscape orientation.

```bash
# Chromium in kiosk mode on a Raspberry Pi connected to HDMI TV
DISPLAY=:0 chromium-browser \
  --kiosk \
  --noerrdialogs \
  --disable-infobars \
  --disable-session-crashed-bubble \
  --incognito \
  http://your-server/display
```

**Autostart on Raspberry Pi boot** (`/home/pi/.config/autostart/display.desktop`):
```ini
[Desktop Entry]
Type=Application
Name=PulseFlow Display
Exec=chromium-browser --kiosk http://your-server/display
```

**TV brightness**: The display page background is dark (navy `#0A1628`). Make sure the TV brightness is set to at least 60% and is placed so it faces the majority of the waiting area.

---

## Deployment Checklist

Complete this checklist before any real clinic deployment:

### Security
- [ ] Generate and set a strong `PULSEFLOW_SECRET` (32+ chars)
- [ ] Delete or change default `admin / admin123` password
- [ ] Delete or change default `doctor / pulse123` password
- [ ] Add `.env` and `pulseflow.db` to `.gitignore`
- [ ] Enable HTTPS with a valid SSL certificate
- [ ] Set `SESSION_COOKIE_SECURE = True` in app.py
- [ ] Configure firewall to only expose ports 80 and 443

### Backend
- [ ] Switch from Flask dev server to Gunicorn
- [ ] Set up Nginx reverse proxy
- [ ] Create and enable systemd service for auto-restart
- [ ] Implement SMS notifications (Africa's Talking or Twilio)
- [ ] Add rate limiting on `/api/register` and `/auth/login`
- [ ] Add CSRF protection to all POST endpoints
- [ ] Add backend phone number validation

### Database
- [ ] Confirm `pulseflow.db` is on a persistent volume (not ephemeral)
- [ ] Set up automated daily backups
- [ ] Test backup restore procedure before go-live
- [ ] Confirm WAL mode is active: `PRAGMA journal_mode;` → should return `wal`

### Infrastructure
- [ ] Set up uptime monitoring (UptimeRobot or similar)
- [ ] Configure disk space alerts
- [ ] Test server survives reboot: `sudo reboot` → verify app restarts automatically
- [ ] Configure log rotation for Nginx and application logs

### Devices
- [ ] Lock kiosk tablet to `/kiosk` in fullscreen browser mode
- [ ] Lock display TV to `/display` in fullscreen browser mode
- [ ] Bookmark `/staff` on all doctor devices
- [ ] Bookmark `/admin` on admin device only
- [ ] Test all 4 portals from each device on the clinic network
- [ ] Verify audio chime works on display TV (may need to click once to unlock browser audio)

### Operations
- [ ] Brief all staff on login credentials and keyboard shortcuts
- [ ] Confirm session reset procedure is documented for end of day
- [ ] Test the entire patient flow end-to-end with real staff before first patient day
- [ ] Set up SMS integration and test with real Rwandan numbers
- [ ] Plan what happens when the server is down (printed ticket fallback?)

---

## Security Notes

| Item | Current Status | Action Required |
|------|---------------|----------------|
| Password hashing | ✅ PBKDF2 via Werkzeug | Secure — no action needed |
| SQL injection | ✅ Parameterised queries everywhere | Secure — no action needed |
| Session fixation | ✅ `session.clear()` on login | Secure |
| XSS — output | ✅ `escHtml()` in all JS renders | Secure on frontend |
| XSS — storage | ⚠️ Backend stores raw input | Add server-side sanitisation |
| CSRF | ❌ No tokens on POST endpoints | Implement Flask-WTF or manual tokens |
| Brute force | ❌ No rate limiting | Add Flask-Limiter |
| HTTPS | ❌ HTTP only in dev | Required before production |
| Secret key | ⚠️ Dev fallback hardcoded | Override with env variable |
| Phone validation | ⚠️ Frontend only | Add regex on backend |
| Patient PII | ⚠️ Names + phones in plaintext SQLite | Consider encryption at rest for HIPAA/GDPR |
| Audit trail | ✅ All actions logged | Secure |
| Admin routes | ✅ `@admin_required` decorator | Secure |
| Cookie flags | ✅ HttpOnly + SameSite=Lax | Add `Secure` flag when HTTPS is live |

---

## Contributing Guide

### Code style — Python
- Follow **PEP 8**
- Use `Optional[type]` for nullable return types (Python 3.9 compatible — no `type | None`)
- All database calls go through `query()` or `execute()` — never call `get_db()` directly in routes
- All responses go through `ok()` or `err()` — never return `jsonify()` directly
- All mutating actions must call `audit()` at the end

### Code style — HTML/CSS/JS
- CSS tokens first in `:root` — no magic numbers anywhere else
- All colours must use CSS variables — never hardcode hex outside `:root`
- JS functions follow camelCase, constants are UPPER_SNAKE_CASE
- All `fetch()` calls must have a `.catch()` block that falls back to mock data
- New animations should be defined as `@keyframes` in the CSS block, not inline styles
- No external JavaScript libraries — keep it vanilla

### Adding a new language to the kiosk
1. Add a new key to the `STRINGS` object in `kiosk.html`:
   ```javascript
   STRINGS.fr = {
     'clinic-badge': 'CENTRE DE SANTÉ DE KIGALI',
     // ... copy all keys from STRINGS.en and translate
   };
   ```
2. Add a toggle button to the language switcher bar
3. Call `setLang('fr')` on click

### Adding a new priority tier
1. Add the new level integer to `priority_level` enum documentation
2. Update the queue sort SQL in `get_waiting_queue()`
3. Add CSS class and badge variant in `staff.html` and `display.html`
4. Add string entry in kiosk i18n maps for the new priority label

### Git workflow
```bash
# Feature branch
git checkout -b feature/sms-notifications

# Commit with descriptive messages
git commit -m "feat: add Africa's Talking SMS on call-next"
git commit -m "fix: handle SMS failure gracefully without blocking call-next"

# Push and open a PR
git push origin feature/sms-notifications
```

### Commit message prefixes
| Prefix | Use |
|--------|-----|
| `feat:` | New feature |
| `fix:` | Bug fix |
| `ui:` | Frontend / styling change |
| `refactor:` | Code restructure, no behaviour change |
| `docs:` | README, comments |
| `chore:` | Config, deps, tooling |
| `security:` | Security-related change |

---

## LAN Deployment (Clinic Local Network)

For a clinic with unreliable or no internet — everything runs on a local router.

```
[Raspberry Pi / Mini-PC — Server]
        ↓  (LAN, e.g. 192.168.1.86)
[Reception Tablet]     → http://192.168.1.86/kiosk    (fullscreen, touch)
[Waiting Room TV]      → http://192.168.1.86/display  (fullscreen HDMI)
[Doctor Laptop/Tablet] → http://192.168.1.86/staff
[Admin PC]             → http://192.168.1.86/admin
```

**Router DNS tip:** Set a friendly hostname on your router so devices can use `http://pulseflow.local/` instead of an IP address.

**Offline fonts:** Google Fonts CDN requires internet. To run fully offline, download and self-host the three font families in a `static/fonts/` directory.

---

*PulseFlow v1.0 — Built for Kigali Health Centre*
*Questions or issues: https://github.com/k-nizy/pulse/issues*
