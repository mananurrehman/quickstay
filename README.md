# 🏨 QuickStay - Hotel Booking Application

A full-featured hotel booking web application built with Flask, PostgreSQL, and Tailwind CSS. QuickStay allows users to browse rooms, make bookings, manage profiles, and provides an admin dashboard for hotel management.

![Python](https://img.shields.io/badge/Python-3.11-blue?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.1-green?logo=flask&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15-blue?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Containerized-blue?logo=docker&logoColor=white)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-3.x-38B2AC?logo=tailwind-css&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-yellow)

---

## 📑 Table of Contents

- [Features](#-features)
- [Tech Stack](#-tech-stack)
- [Project Structure](#-project-structure)
- [Prerequisites](#-prerequisites)
- [Getting Started](#-getting-started)
  - [Option 1: Docker (Recommended)](#option-1-docker-deployment-recommended)
  - [Option 2: Manual Setup](#option-2-manual-setup)
- [Environment Variables](#-environment-variables)
- [Database Setup](#-database-setup)
- [CI/CD Pipeline](#-cicd-pipeline)
- [Deployment](#-deployment)
- [Screenshots](#-screenshots)
- [Contributing](#-contributing)
- [License](#-license)

---

## ✨ Features

### User Features
- 🔐 **Authentication** — Register, Login, Logout with session management
- 🔑 **Password Recovery** — OTP-based password reset via email (Flask-Mail)
- 👤 **Profile Management** — View, edit profile, change password, delete account
- 📥 **Data Export** — Download personal data as JSON (privacy compliance)
- 🌙 **Dark/Light Mode** — Toggle between themes
- 📱 **Fully Responsive** — Works on desktop, tablet, and mobile

### Security Features
- 🛡️ **CSRF Protection** — All forms protected with Flask-WTF
- 🔒 **Password Hashing** — Werkzeug security with salted hashes
- 🚫 **Account Deactivation** — Soft delete with password confirmation
- ⏱️ **OTP Expiry** — Time-limited OTP codes (10 minutes)

### Admin features
- Review arrivals, departures, occupied rooms and the full value of current and upcoming confirmed PKR bookings.
- Create rooms, set rates and capacity, and move rooms into maintenance or archive them.
- Search bookings by guest, room or booking number. Approve or reject pending bookings and cancel confirmed bookings before check-in.

- Upload, replace or remove one cover and up to five additional photos per room. Use a still JPEG, PNG or WebP up to 5 MiB and 16 megapixels. Back up the uploads volume with the database.
- Search customer accounts and block or restore access. Blocking revokes sessions and recovery codes. It does not cancel stays or reactivate self-deactivated accounts.
- Use **Inbox** to search, reply to or close inquiries. A reply closes the inquiry. The retry button attempts up to ten unsent booking and contact emails.
- Use **Reviews** to hide or restore verified comments. Only visible reviews count toward the room rating.

### Guest services

Guests can leave one rating and optional public comment per confirmed stay beginning on the checkout date in the hotel timezone. The room page and homepage display verified reviews without guest names.

Set `CONTACT_INBOX` to the hotel's support email. It defaults to `MAIL_USERNAME`. Without either setting, inquiries remain available in the admin inbox. Configure SMTP to deliver notifications for new bookings, approvals, rejections and cancellations. The local Docker setup captures messages in Mailpit. For hosting, migrate uploaded files to persistent storage before deploying on an ephemeral filesystem.

### DevOps & CI/CD
- 🐳 **Docker** — Multi-stage Dockerfile with Docker Compose
- 🔄 **Jenkins Pipeline** — Staging deployment (paused in Jenkinsfile)
- 🔍 **SonarQube** — Code quality analysis
- 🛡️ **Trivy** — Container security scanning
- 🔎 **OWASP** — Dependency vulnerability check
- 🗄️ **Auto Migrations** — Database migrations on container startup

---

## 🛠️ Tech Stack

| Layer | Technology |
|-------|-----------|
| **Backend** | Flask 3.1 (Python 3.11) |
| **Database** | PostgreSQL 15 |
| **ORM** | SQLAlchemy + Flask-Migrate (Alembic) |
| **Frontend** | Tailwind CSS + Jinja2 Templates |
| **Icons** | Lucide Icons |
| **Auth** | Flask-Login + Flask-WTF (CSRF) |
| **Email** | Flask-Mail (SMTP/Gmail) |
| **Containerization** | Docker + Docker Compose |
| **CI/CD** | Jenkins Pipeline |
| **Security Scanning** | SonarQube, Trivy, OWASP Dependency-Check |

---

## 📁 Project Structure
```
QuickStay/
│
├── app/
│ ├── init.py # App factory
│ ├── config.py # Configuration (dev/prod/test)
│ ├── utils.py # Helper functions
│ ├── extensions.py # Flask extensions initialization
│ │
│ ├── models/ # Database models
│ │ ├── init.py
│ │ ├── user.py # User model
│ │ ├── room.py # Room model
│ │ ├── booking.py # Booking model
│ │ └── review.py # Review model
│ │
│ ├── controllers/ # Route handlers (Blueprints)
│ │ ├── init.py
│ │ ├── auth_controller.py # Auth routes (login, register, etc.)
│ │ ├── main_controller.py # Public pages (home, about, etc.)
│ │ ├── booking_controller.py # Booking routes
│ │ ├── profile_controller.py # Profile management routes
│ │ └── admin/
│ │ ├── init.py
│ │ └── dashboard_controller.py # Admin dashboard
│ │
│ ├── templates/ # Jinja2 HTML templates
│ │ ├── base.html # Base layout
│ │ ├── auth/ # Auth pages
│ │ │ ├── login.html
│ │ │ ├── register.html
│ │ │ └── forgot-password.html
│ │ ├── main/ # Public pages
│ │ │ ├── home.html
│ │ │ ├── rooms.html
│ │ │ ├── about.html
│ │ │ ├── contact.html
│ │ │ └── faq.html
│ │ ├── profile/ # Profile pages
│ │ │ ├── view.html
│ │ │ ├── edit.html
│ │ │ └── change_password.html
│ │ ├── admin/ # Admin pages
│ │ └── extra/ # Error & legal pages
│ │ │ ├── 404.html
│ │ │ ├── 500.html
│ │ │ ├── privacy.html
│ │ │ └── terms.html
│ │
│ └── static/ # Static assets
│ ├── css/
│ ├── js/
│ └── images/
│
├── migrations/ # Database migrations (Alembic)
├── .env # Environment variables (dev)
├── .env.production # Environment variables (prod)
├── .dockerignore
├── .gitignore
├── deploy.sh # Deployment script
├── docker-compose.yml # Docker services
├── Dockerfile # Multi-stage Docker build
├── entrypoint.sh # Container startup script
├── Jenkinsfile # CI/CD pipeline
├── requirements.txt # Python dependencies
└── run.py # Application entry point
```
---

## 📋 Prerequisites

### For Docker Deployment (Recommended)
- [Docker](https://docs.docker.com/get-docker/) (v20+)
- [Docker Compose](https://docs.docker.com/compose/install/) (recent plugin with inline Dockerfile and --wait support)
- Git

### For Manual Setup
- Python 3.11+
- PostgreSQL 15+
- Git
- pip (Python package manager)

### For CI/CD Pipeline
- Jenkins (with Docker)
- SonarQube Server
- Trivy (installed on Jenkins server)
- OWASP Dependency-Check (Jenkins plugin)

---

## 🚀 Getting Started

### Option 1: Docker Deployment (Recommended)

Follow the [step-by-step Docker guide for WSL and Linux](LOCAL.md) to start Flask, PostgreSQL and Mailpit on your computer. It covers fresh installs, existing data, admin access, performance checks and backups. No cloud account is required.

Open [QuickStay](http://localhost:5000) and the [test inbox](http://localhost:8025) after startup. Use the local Compose file described in the guide. Production settings are separate.

### Option 2: Manual Setup
**Step 1: Clone the repository**
```
git clone https://github.com/mananurrehman/quickstay.git
cd quickstay
```
**Step 2: Create Virtual Environment**
```
# Create virtual environment
python -m venv venv

# Activate it
# On Linux/Mac:
source venv/bin/activate

# On Windows:
venv\Scripts\activate
```
**Step 3: Install dependencies**
```
pip install -r requirements.txt
```
**Step 4: Create environment file**
```
cp .env.example .env
```
Edit .env with your values:
```
# Flask
SECRET_KEY=replace-with-a-generated-secret
FLASK_ENV=development
FLASK_DEBUG=False

# Database
DATABASE_URL=postgresql://username:password@localhost:5432/quickstay

# Email (Gmail SMTP)
MAIL_SERVER=smtp.gmail.com
MAIL_PORT=587
MAIL_USERNAME=your-email@gmail.com
MAIL_PASSWORD=your-gmail-app-password
MAIL_DEFAULT_SENDER=your-email@gmail.com
```
**Step 5: Setup PostgreSQL database**
```
# Login to PostgreSQL
psql -U postgres

# Create database and user
CREATE USER quickstay_user WITH PASSWORD 'your_password';
CREATE DATABASE quickstay OWNER quickstay_user;
\q
```
**Step 6: Run database migrations**
```
flask --app run db upgrade

# Optional sample inventory for an empty local development database
FLASK_ENV=development flask --app run seed-rooms
```
Use a database owned by your migration role. PostgreSQL needs the `btree_gist` extension.
The migration enables it if permitted. Back up existing data first. Resolve overlapping
active stays or invalid prices, capacities and date ranges before upgrading. Money
values round to cents. Existing login cookies and reset codes will expire on upgrade.

Each room record represents one physical room. Pending and confirmed stays block
inventory until checkout, so another guest can arrive on the checkout date. Reservations
confirm immediately in PKR without online payment. Guests can cancel before check-in
day. Set `HOTEL_TIMEZONE` to the property's IANA timezone (default `Asia/Karachi`).
Use a stable, random `SECRET_KEY` in production and configure SMTP for recovery.
Recovery codes expire in ten minutes, allow five attempts and have a one-minute resend delay.

**Set up the first administrator**

Register a normal account and verify that it belongs to the intended administrator.
From a trusted shell connected to the intended database, run the following command
with the registered email and confirm the prompt.

```bash
flask --app run admin promote admin@example.com
```

Sign in and open `/admin/dashboard`. An active administrator can also use the account menu.
Promotion is available only from the application CLI.

**Upgrade existing inventory to PKR**

Back up your database and run `flask --app run db upgrade` before starting the updated app.
The currency migration assumes previous rates and bookings were in USD. It preserves the
original booking totals and hides legacy inventory from public search. Open **Rooms**,
filter by **Unpriced**, and enter a PKR rate for each room. No exchange rate is applied.
Downgrade is blocked once PKR data exists to avoid losing currency information.
Rooms with current or future reservations cannot be archived or taken offline.
New bookings confirm automatically. Pending actions apply to existing pending records.

Run `python -m pytest -q` for the local test suite.

**Step 7: Run the application**
```
python run.py
```
**Step 8: Access the application**
```
http://localhost:5000
```
## 🔐 Environment Variables

| Variable | Description | Required | Default |
|---|---|---|---|
| SECRET_KEY | Flask secret key for sessions | ✅ | None |
| FLASK_ENV | Environment (development/production) | Required | production |
| FLASK_DEBUG | Debug mode (True/False) | ❌ | False |
| DATABASE_URL | PostgreSQL connection string | ✅ | None |
| MAIL_SERVER | SMTP server address | ✅ | smtp.gmail.com |
| MAIL_PORT | SMTP port | ✅ | 587 |
| MAIL_USERNAME | SMTP email address | ✅ | None |
| MAIL_PASSWORD | SMTP password/app password | ✅ | None |
| MAIL_DEFAULT_SENDER | Default sender email | ✅ | None |

### Gmail App Password Setup

1. Go to **Google Account Security**
2. Enable **2-Step Verification**
3. Go to **App Passwords**
4. Select app: **Mail**, device: **Other** (enter "QuickStay")
5. Copy the **16-character password**
6. Use this as **MAIL_PASSWORD** in your `.env`

## 🗄️ Database Setup
### Models Overview

#### Database Schema

```
┌──────────┐     ┌──────────┐     ┌──────────┐
│  Users   │────→│ Bookings │←────│  Rooms   │
│          │     │          │     │          │
│ id       │     │ id       │     │ id       │
│ username │     │ user_id  │     │ name     │
│ email    │     │ room_id  │     │ type     │
│ password │     │ check_in │     │ price    │
│ role     │     │ check_out│     │ status   │
└──────────┘     └──────────┘     └──────────┘
      │                                 │
      │          ┌──────────┐           │
      └─────────→│ Reviews  │←──────────┘
                 │          │
                 │ id       │
                 │ user_id  │
                 │ room_id  │
                 │ rating   │
                 │ comment  │
                 └──────────┘
```

#### Migration Commands
```
# Generate new migration after model changes
flask db migrate -m "Description of changes"

# Apply migrations
flask db upgrade

# Rollback last migration
flask db downgrade

# View migration history
flask db history
```
## 🔄 CI/CD Pipeline

The guard at the top of [Jenkinsfile](Jenkinsfile) stops the pipeline before deployment. The diagram below describes the intended workflow when enabled. Local Docker testing runs independently.

#### Pipeline Architecture
```
GitHub Push
    ↓
Jenkins (Poll SCM - every 5 mins)
    ↓
┌─────────────────────────────────────┐
│  Stage 1: Clone Repository         │
│  Stage 2: SonarQube Analysis       │
│  Stage 3: Trivy Security Scan      │
│  Stage 4: OWASP Dependency Check   │
│  Stage 5: Deploy to Staging        │
│  Stage 6: Verify Deployment        │
└─────────────────────────────────────┘
    ↓
✅ App Live on Staging Server
```
#### Jenkins Setup Requirements

| Tool | Purpose |
|---|---|
| SSH Agent Plugin | SSH into staging server |
| SonarQube Scanner | Code quality analysis |
| OWASP Dependency-Check | Vulnerability scanning |
| GitHub Integration | Repository integration |

#### Jenkins Credentials Needed

| Credential ID | Type | Purpose |
|---|---|---|
| oracle-vm-ssh-testuser | SSH Key | Access to staging server |
| SonarQube Token | Secret Text | SonarQube authentication |

#### Pipeline Trigger
When enabled, Jenkins polls for new commits on this schedule.
```
Schedule: H/5 * * * *  (every 5 minutes)
```
## 🚢 Deployment
### Production configuration

The WSGI entrypoint defaults to production. Copy `.env.example` to a private file or configure a hosting secret store.

- Set `FLASK_ENV=production` and disable debug. Generate a stable signing key with `python -c "import secrets; print(secrets.token_hex(32))"`. Share it across workers.
- Supply a PostgreSQL `DATABASE_URL`. Back up the database and uploads before migrating. Hosted releases should run `flask --app run db upgrade` once before serving traffic.
- Set `TRUSTED_HOSTS` to comma-separated public hostnames without schemes. Terminate TLS and redirect HTTP to HTTPS at the edge. Production uses secure host-only cookies and HSTS.
- Keep `TRUSTED_PROXY_HOPS=0` unless all requests pass through a known number of proxies that sanitize forwarded headers. Verify the client address and HTTPS scheme at rollout.
- Provide authenticated STARTTLS SMTP with `MAIL_SERVER`, `MAIL_PORT`, `MAIL_USERNAME`, `MAIL_PASSWORD` and an authorized sender. Verify real delivery before public registration.
- The standalone Docker image starts two Gunicorn workers. For legacy VM Compose, prepare the bind paths, set a URL-safe `POSTGRES_PASSWORD` in `.env.production` and run `docker compose --env-file .env.production up -d --build`. Existing passwords also need updating in PostgreSQL. Only loopback port 5000 is published.

### Account protection and operations

New registrations require a six-digit email code in the original browser. It expires in ten minutes, allows five attempts and can be resent after one minute. Pending registrations store profile details, a password hash and a keyed code digest until verification or cleanup. Existing users retain access.

Login allows 10 submissions per identifier and 40 per source in 15 minutes. Registration allows 5 per email and 12 per source each hour. All submissions count. HTTP 429 includes Retry-After. Expired records are cleaned opportunistically. Run `flask --app run purge-expired` regularly on low-traffic systems.

Sessions expire after 30 minutes of inactivity. Customers can opt into seven-day remember cookies. Administrators must sign in again. Sign-out requires a CSRF-protected POST.

Use **Admin > Audit log** to search administrative actions and exports. CLI promotions are labeled separately. Store external copies if tamper resistance is required. Use the response header `X-Request-ID` to correlate errors with application logs. Keep cookies and request bodies out of proxy logs.

Before each release run `pip-audit` against a clean install, `python -m bandit -ll -r app run.py` and `python -m pytest -q`.

## 📸 Screenshots

These screenshots show the [local Docker deployment](LOCAL.md) with sample rooms and fictional reservations. A fresh installation starts with empty booking history.

### Guest experience

![Home page with stay dates and guest search](docs/screenshots/home.jpg)

| Room search and nightly PKR rates | Room details and availability |
| --- | --- |
| ![Available rooms](docs/screenshots/rooms.jpg) | ![Courtyard Queen](docs/screenshots/room.jpg) |

![Guest booking history and upcoming stays](docs/screenshots/stays.jpg)

### Hotel administration

![Hotel overview with occupancy and PKR totals](docs/screenshots/dashboard.jpg)

![Reservation calendar with confirmed nights highlighted](docs/screenshots/calendar.jpg)

| Room inventory | Booking management |
| --- | --- |
| ![Room inventory](docs/screenshots/inventory.jpg) | ![Reservations](docs/screenshots/bookings.jpg) |

<details>
<summary>Account screens and guest information</summary>

| Sign in | Create an account |
| --- | --- |
| ![Sign in](docs/screenshots/login.jpg) | ![Registration](docs/screenshots/register.jpg) |
| **Password recovery** | **About the hotel** |
| ![Recovery](docs/screenshots/recovery.jpg) | ![About](docs/screenshots/about.jpg) |
| **Contact** | **Frequently asked questions** |
| ![Contact](docs/screenshots/contact.jpg) | ![FAQ](docs/screenshots/faq.jpg) |

</details>

---

## 🤝 Contributing
1. Fork the repository
2. Create your feature branch
```
git checkout -b feature/amazing-feature
```
3. Commit your changes
```
git commit -m "Add amazing feature"
```
4. Push to the branch
```
git push origin feature/amazing-feature
```
5. Open a Pull Request 

## Development Guidelines

- Follow MVC architecture with Flask Blueprints
- Use Tailwind CSS for styling (match existing design patterns)
- Support dark mode in all templates
- Add CSRF protection on all forms
- Write responsive templates (mobile-first)
- Use Lucide icons consistently

## 📄 Author/Developer
#### Manan ur Rehman
- GitHub: [@mananurrehman](https://github.com/mananurrehman)
- LinkedIn: [@mananurrehman](https://www.linkedin.com/in/mananurrehman/)