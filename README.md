# Skill2Job — AI-Driven Placement Coordination & Skill Mapping System

<div align="center">

![Skill2Job Banner](https://img.shields.io/badge/Skill2Job-AI%20Placement%20System-4f46e5?style=for-the-badge&logo=graduation-cap)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python)
![Flask](https://img.shields.io/badge/Flask-3.1-000000?style=flat-square&logo=flask)
![React](https://img.shields.io/badge/React-18-61DAFB?style=flat-square&logo=react)
![TypeScript](https://img.shields.io/badge/TypeScript-5.6-3178C6?style=flat-square&logo=typescript)
![MySQL](https://img.shields.io/badge/MySQL-8.0-4479A1?style=flat-square&logo=mysql)

**An intelligent placement management platform that bridges students, placement officers, and companies using AI-powered skill matching, resume generation, and placement analytics.**

[Features](#features) · [Quick Start](#quick-start) · [API](#api-overview) · [Deployment](#deployment) · [Contributing](#contributing)

</div>

---

## Table of Contents

- [Overview](#overview)
- [System Architecture](#system-architecture)
- [Features](#features)
- [How the Project Works](#how-the-project-works-step-by-step)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Prerequisites](#prerequisites)
- [Hardware Requirements](#hardware-requirements)
- [Quick Start](#quick-start)
- [Running the Project](#running-the-project)
- [Default Accounts](#default-accounts)
- [API Overview](#api-overview)
- [Role-Based Access](#role-based-access)
- [Environment Variables](#environment-variables)
- [Database Schema](#database-schema)
- [Deployment](#deployment)
- [Running Tests](#running-tests)
- [Operational Notes](#operational-notes)
- [Contributing](#contributing)

---

## Overview

Skill2Job is a full-stack web application built as a Major Project for placement coordination. It uses **NLP**, **cosine similarity**, and **Random Forest ML** to:

- Match students to job roles based on skill vectors
- Generate AI-enhanced resumes tailored to dream jobs
- Identify skill gaps and recommend courses
- Predict placement success probability
- Give placement officers a complete dashboard to manage shortlisting, interviews, and placements
- Support placement drives with eligibility checks, registration, attendance verification, and missed-drive blocking
- Provide dream-job tracking, hiring updates, notifications, interview schedules, and placement history

---

## System Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    SKILL2JOB SYSTEM                      │
├──────────────┬──────────────────────┬───────────────────┤
│   STUDENT    │  PLACEMENT OFFICER   │      ADMIN        │
│  INTERFACE   │     INTERFACE        │    INTERFACE      │
├──────────────┴──────────────────────┴───────────────────┤
│                  React + TypeScript (Vite)               │
├─────────────────────────────────────────────────────────┤
│                   Flask REST API (Python)                │
├──────────┬──────────┬──────────┬──────────┬────────────┤
│ Profile  │  Resume  │  Skill   │   Job    │ Analytics  │
│ Module   │  Module  │ Analysis │ Matching │  Module    │
├──────────┴──────────┴──────────┴──────────┴────────────┤
│         SpaCy NLP │ Scikit-learn │ ReportLab            │
├─────────────────────────────────────────────────────────┤
│                    MySQL Database                        │
└─────────────────────────────────────────────────────────┘
```

---

## Features

### Student Interface

| Feature             | Description                                                           |
| ------------------- | --------------------------------------------------------------------- |
| 🔐 Auth             | Register, login, forgot/reset password, JWT sessions                  |
| 👤 Profile          | Academic details, skills, projects, certifications                    |
| 📄 Resume           | Upload PDF/DOCX for NLP parsing, generate AI-enhanced PDF resume      |
| 🧠 Skill Analysis   | Categorized skill breakdown with taxonomy matching                    |
| 💼 Job Matches      | Cosine similarity-based ranked job recommendations                    |
| 📊 Skill Gap        | Missing skills per job role with deficit scores                       |
| 📚 Courses          | Recommended courses (Coursera, Udemy, NPTEL, YouTube) per skill gap   |
| 🤖 AI Prediction    | Random Forest placement success probability with contributing factors |
| 🎯 Dream Jobs       | Save up to three target roles with AI match scores and skill gaps     |
| 📡 Hiring Updates   | View live job links and preparation resources for saved dream jobs    |
| 🗓️ Placement Drives | Check eligibility, register, verify attendance, and track status      |
| 🔔 Notifications    | Read placement announcements and interview/placement updates          |
| 🗣️ Interviews       | View scheduled interviews, results, and meeting details               |
| 📈 Placement Stats  | View placement history and cross-role statistics                      |
| ⚙️ Settings         | Change password, notification preferences                             |

### Placement Officer Interface

| Feature             | Description                                                                   |
| ------------------- | ----------------------------------------------------------------------------- |
| 📋 Dashboard        | Placement overview, active jobs, recent shortlists, top skills demand         |
| 🏢 Companies        | Add and manage company records                                                |
| 💼 Job Roles        | Create job roles with auto skill vector generation                            |
| 👥 Shortlist        | Review all student profiles, save reusable named lists, and manage list membership |
| 🗓️ Interviews       | Schedule interviews, update status/result, auto-create placement on selection |
| 🎓 Placements       | Record confirmed placements with package details                              |
| 🔔 Notifications    | Broadcast announcements to all students, shortlisted, or by department        |
| 🗓️ Placement Drives | Create drives with eligibility, employment and compensation details; notify eligible or selected students; manage registration and attendance |
| 📊 Analytics        | Placement stats, department/company breakdown, skill demand chart             |
| 📚 Courses          | Add course recommendations per skill                                          |
| 📈 Statistics       | View placement summaries and student outcomes                                 |
| ⚙️ Settings         | Manage account settings                                                       |

### Admin Interface

| Feature                 | Description                                                       |
| ----------------------- | ----------------------------------------------------------------- |
| 👥 User Management      | Create, search, paginate users; change roles; activate/deactivate |
| 🧠 Skill Taxonomy       | CRUD skill taxonomy with categories and synonyms                  |
| 📈 Placement Prediction | Train Random Forest model, batch predict all students             |
| 📊 Full Analytics       | All coordinator features + system health metrics                  |

### Core Workflows

1. **Start and sign in:** run the Flask API, MySQL database, and Vite frontend; register a student account or sign in with an account created by a seed script or an administrator.
2. **Build a student profile:** add academic details, graduation year, skills, projects, certifications, and optional resume files. Profile and resume data are stored through the Flask API in MySQL, with uploaded files stored under `UPLOAD_FOLDER`.
3. **Analyze skills and explore jobs:** the skill analyzer normalizes student skills against the taxonomy; the matching service compares student and job skill vectors, ranks recommendations, and reports role-specific skill gaps and course suggestions.
4. **Prepare a resume and career plan:** upload and parse a PDF/DOCX resume, review extracted profile information, generate a PDF resume, and optionally save up to three Dream Jobs with match and hiring-resource details.
5. **Build a reusable candidate list:** a placement officer opens Candidate Shortlisting, searches and filters all active student profiles, selects candidates, names the shortlist, and can later add/remove members or delete the list. This general list is not tied to a company or job role; it shows profile skills and graduation year rather than role-specific match scores.
6. **Create and publish a placement drive:** choose a company and job role, enter drive details and eligibility rules, choose notification recipients (eligible students, individuals, or a saved shortlist), review the preview, and confirm publishing.
7. **Register and complete the drive:** students see drives and eligibility results, register before the deadline, and verify attendance with the drive code. Missed eligible registrations can temporarily block future registrations.
8. **Complete placement coordination:** officers manage drive-specific shortlists, schedule interviews, update interview results, record confirmed placements, send notifications, and review analytics. Administrators manage users, the skill taxonomy, courses, and prediction tools.

### Request and data flow

```text
React page
  -> Axios API client (JWT attached from browser storage)
  -> Flask route (/api/...)
  -> service layer (profile, skill analysis, matching, resume, drive, analytics)
  -> SQLAlchemy models and MySQL
```

The browser does not connect directly to MySQL. Protected Flask routes enforce account roles. In local development Vite proxies `/api` requests to `http://localhost:5000`; in production set `VITE_API_BASE_URL` to the deployed API URL.

### Platform Capabilities

- JWT authentication with role-based access for students, placement officers, and administrators
- Skill taxonomy normalization with categories, synonyms, and vector-based matching
- PDF/DOCX resume parsing and generated PDF resumes with selectable templates
- Resume upload history, download, preview, profile autofill, and profile-photo support
- Cosine-similarity job recommendations, skill-gap analysis, and course recommendations
- Company-specific Dream Jobs with a three-role limit, AI match scoring, missing-skill analysis, hiring links, and preparation resources
- Random Forest placement prediction with contributing factors
- Placement-drive rules for minimum CGPA, graduation year, backlog requirements, registration deadlines, attendance codes, and missed-drive blocking
- Interview scheduling, status/result tracking, email alerts, confirmed placements, and placement history
- Search, filtering, and pagination for operational student and candidate lists
- Optional SMTP notifications; development mode logs email content when SMTP is not configured

---

## Tech Stack

Versions below are taken from the repository manifests/configuration. Python dependencies are pinned in `backend/requirements.txt`; JavaScript ranges are resolved to exact versions by `frontend/package-lock.json`.

| Area | Technology | Version / source |
| --- | --- | --- |
| Backend runtime | Python | Render config: 3.11.0; Docker image: 3.12; local workspace verified with 3.13.5 |
| Backend API | Flask | 3.1.1 |
| ORM / migrations | Flask-SQLAlchemy / Flask-Migrate | 3.1.1 / 4.1.0 |
| Database driver | PyMySQL | 1.1.1 |
| API / auth support | Flask-CORS / PyJWT / bcrypt | 5.0.1 / 2.10.1 / 4.3.0 |
| Database | MySQL | 8.0 in Docker Compose |
| Frontend runtime | Node.js / npm | 20.10.0 / 10.2.3 in the verified workspace; Node 18 is used by the frontend Docker build |
| UI | React / React DOM | 18.3.1 |
| Frontend language / bundler | TypeScript / Vite | 5.6.3 / 6.4.2 (lockfile-resolved) |
| Routing / charts / HTTP | React Router / Recharts / Axios | 6.30.3 / 2.15.4 / 1.15.2 (lockfile-resolved) |
| NLP | spaCy / `en_core_web_sm` | spaCy 3.8.4; model is downloaded separately and is not pinned in `requirements.txt` |
| Matching / prediction | scikit-learn / NumPy | 1.6.1 / 2.2.3 |
| PDF / document processing | ReportLab / PyPDF2 / python-docx | 4.4.0 / 3.0.1 / 1.1.2 |
| Tests | pytest / Hypothesis | 8.3.5 / 6.123.17 |
| Production serving | Gunicorn / Nginx | Gunicorn 22.0.0; Nginx Alpine image |

The frontend package manifest uses version ranges for several JavaScript dependencies; run `npm ci` to install the exact versions recorded in the lockfile. Local Python 3.11 or 3.12 is recommended for consistency with the deployment configurations.

---

## Project Structure

```
Skill2Job/
├── backend/                    # Flask API
│   ├── app/
│   │   ├── models/             # SQLAlchemy models
│   │   ├── routes/             # API blueprints
│   │   │   ├── auth_routes.py
│   │   │   ├── profile_routes.py
│   │   │   ├── skill_routes.py
│   │   │   ├── job_routes.py
│   │   │   ├── resume_routes.py
│   │   │   ├── dashboard_routes.py
│   │   │   ├── admin_routes.py
│   │   │   ├── interview_routes.py
│   │   │   ├── notification_routes.py
│   │   │   └── placement_routes.py
│   │   ├── services/           # Business logic
│   │   │   ├── auth_service.py
│   │   │   ├── profile_service.py
│   │   │   ├── skill_analyzer.py
│   │   │   ├── job_matching.py
│   │   │   ├── ai_resume_service.py
│   │   │   ├── resume_generator.py
│   │   │   ├── resume_parser.py
│   │   │   ├── placement_predictor.py
│   │   │   ├── dashboard_service.py
│   │   │   ├── analytics_service.py
│   │   │   ├── email_service.py
│   │   │   └── job_role_knowledge_base.py
│   │   └── utils/              # Helpers
│   ├── tests/                  # Unit, integration, property tests
│   ├── uploads/                # Resume file storage
│   ├── config.py
│   ├── run.py
│   ├── seed.py                 # Create ORM tables; seed taxonomy + default admin
│   ├── seed_courses.py         # Seed course recommendations
│   ├── seed_all.py             # Seed a complete demonstration dataset
│   └── requirements.txt
├── frontend/                   # React + TypeScript SPA
│   ├── src/
│   │   ├── pages/
│   │   │   ├── student/        # Dashboard, Profile, Resume, Skills, Jobs, Settings
│   │   │   └── admin/          # Dashboard, Companies, Jobs, Shortlist, Interviews,
│   │   │                       # Placements, Notifications, Analytics, UserMgmt, etc.
│   │   ├── components/         # ProtectedRoute, Toast, LoadingSkeleton, SummaryCard
│   │   ├── context/            # AuthContext (JWT session management)
│   │   ├── services/           # Axios API client
│   │   └── styles/             # Global CSS design system
│   ├── package.json
│   └── vite.config.ts
├── database/
│   ├── migrations/             # Numbered SQL schema changes
│   └── schema.sql              # MySQL schema reference
├── docker-compose.yml
├── Dockerfile
└── README.md
```

---

## Prerequisites

Make sure you have the following installed:

| Tool    | Version | Download                         |
| ------- | ------- | -------------------------------- |
| Python  | 3.11 or 3.12 recommended | https://python.org |
| Node.js | 20 LTS recommended      | https://nodejs.org |
| MySQL   | 8.0+    | https://dev.mysql.com/downloads/ |
| Git     | Latest  | https://git-scm.com              |

---

## Hardware Requirements

These are practical recommendations for local development and a small demonstration deployment, not hard limits enforced by the application.

| Resource | Minimum | Recommended |
| --- | --- | --- |
| CPU | 2-core 64-bit processor | 4-core 64-bit processor |
| Memory | 8 GB RAM | 16 GB RAM, especially when running Docker and the NLP model |
| Free storage | 10 GB | 20 GB or more for dependencies, database files, and uploaded resumes |
| Graphics | No dedicated GPU required | No dedicated GPU required |
| Network | Internet access for initial dependency/model downloads | Stable connection for deployment and optional email services |

## Quick Start

### 1. Clone the Repository

```bash
git clone https://github.com/PUNEETH1307/Skill-2-Job.git
cd Skill-2-Job
```

### 2. MySQL Database Setup

Open MySQL and create the database:

```sql
CREATE DATABASE skillbridge CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

> A fresh database needs the SQLAlchemy tables created by `python seed.py` or `python seed_all.py`; regular backend startup does not create all application tables.

### 3. Backend Setup

```bash
cd backend

# Create and activate virtual environment
python -m venv venv

# Windows PowerShell
.\venv\Scripts\Activate.ps1

# macOS / Linux
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Download SpaCy language model
python -m spacy download en_core_web_sm
```

Set backend configuration in the shell used for the seed commands and backend process. `backend/run.py` reads operating-system environment variables; it does not automatically load a `backend/.env` file. If you use a new terminal later, set the variables there again.

```powershell
# Windows PowerShell (replace the database username/password and secrets)
$env:FLASK_CONFIG = "development"
$env:DATABASE_URL = "mysql+pymysql://USER:PASSWORD@127.0.0.1:3306/skillbridge"
$env:SECRET_KEY = "replace-with-a-long-random-secret"
$env:JWT_SECRET_KEY = "replace-with-another-long-random-secret"
$env:JWT_TOKEN_EXPIRY_MINUTES = "60"
$env:SPACY_MODEL = "en_core_web_sm"
```

On macOS/Linux, export the same variables in the backend terminal, for example:

```bash
export FLASK_CONFIG=development
export DATABASE_URL='mysql+pymysql://USER:PASSWORD@127.0.0.1:3306/skillbridge'
export SECRET_KEY='replace-with-a-long-random-secret'
export JWT_SECRET_KEY='replace-with-another-long-random-secret'
export JWT_TOKEN_EXPIRY_MINUTES=60
export SPACY_MODEL=en_core_web_sm
```

Seed the initial database:

```bash
# This creates the SQLAlchemy tables, skill taxonomy, and default admin.
python seed.py
# Optional course recommendations:
python seed_courses.py
```

For a fuller demonstration dataset, run `python seed_all.py` instead of `seed.py` and `seed_courses.py`. It creates the ORM tables and adds demo users and records. Seeded accounts are for local demonstration only; change their passwords before any shared or deployed use.

### 4. Frontend Setup

```bash
cd ../frontend

# Install exact lockfile dependencies
npm ci

# Windows PowerShell
Copy-Item .env.example .env
# Git Bash / macOS / Linux
cp .env.example .env
```

The default `.env` is:

```env
VITE_API_BASE_URL=http://localhost:5000/api
```

Start the backend and frontend in separate terminals as described in [Running the Project](#running-the-project). Keep the backend environment variables set in the backend terminal.

The placement-statistics demo cohort is generated by `python seed_stats.py` from `backend`. Running it without arguments prints a dry-run replacement summary. To replace the local `skillbridge` development database, run `python seed_stats.py --replace-students`; this preserves `demostudent123@gmail.com`, `admin123@gmail.com`, and `atmece123@gmail.com`, and deletes other student accounts with their profile-linked records. The command refuses non-local or non-`skillbridge` databases.

The generated cohort has six VTU-aligned intakes (2021–2026) of 840 students each: CSE (180), CI (120), DS (60), CG (60), ISE (120), ECE (120), EEE (60), ME (60), and CV (60). Placement targets decline by year (70%, 65%, 60%, 55%, 50%, 45%) and are distributed across branches with varied counts. Each student receives a unique login such as `cse2025std001@gmail.com` / `2025cse001`, a profile, skills, projects, a certification, and a placement record according to the year's target.

---

## Running the Project

You need **two terminals** — one for the backend, one for the frontend. Reapply the backend environment variables from Quick Start in the backend terminal if it is a new terminal session.

### Terminal 1 — Backend (Flask)

```bash
cd backend
.\venv\Scripts\Activate.ps1  # Windows PowerShell
# source venv/bin/activate   # macOS/Linux

python run.py
```

Backend runs at: **http://localhost:5000**

### Terminal 2 — Frontend (Vite)

```bash
cd frontend
npm run dev
```

Frontend runs at: **http://localhost:3000**

> Open **http://localhost:3000** in your browser.

---

## Default Accounts

After running `seed.py`, the following account is created:

| Role      | Email                 | Password    | Access             |
| --------- | --------------------- | ----------- | ------------------ |
| **Admin** | `admin@skill2job.com` | `Admin@123` | Full system access |

For demo users, run `seed_all.py`:

| Role    | Email                      | Password       |
| ------- | -------------------------- | -------------- |
| Admin   | `sysadmin@skillbridge.com` | `SysAdmin1234` |
| Admin   | `admin@skillbridge.com`    | `Admin1234`    |
| Student | `teststudent@test.com`     | `Test@1234`    |

Change all seeded passwords before using the application outside local development.

> **First time setup without seed:** Register at `/register` as a student, then use the setup endpoint to create your first admin:
>
> ```bash
> curl -X POST http://localhost:5000/api/auth/setup \
>   -H "Content-Type: application/json" \
>   -d '{"name":"Admin","email":"admin@example.com","password":"Admin@1234","role":"admin"}'
> ```
>
> After that, create more staff via **Admin Panel → User Management**.

---

## API Overview

All API routes are prefixed with `/api`.

| Module        | Base Path            | Description                                                                 |
| ------------- | -------------------- | --------------------------------------------------------------------------- |
| Auth          | `/api/auth`          | Register, login, logout, password reset, role update                        |
| Profile       | `/api/profile`       | Student profile CRUD                                                        |
| Skills        | `/api/skills`        | Skill analysis                                                              |
| Jobs          | `/api/jobs`          | Recommendations, skill gap, courses                                         |
| Resume        | `/api/resume`        | Upload, parse, generate PDF                                                 |
| Dashboard     | `/api/dashboard`     | Role-specific summaries                                                     |
| Admin         | `/api/admin`         | Companies, jobs, reusable student shortlists, analytics, users, taxonomy, courses, prediction |
| Interviews    | `/api/interviews`    | Schedule and manage interviews                                              |
| Placements    | `/api/placements`    | Placement records and placement-drive management                            |
| Notifications | `/api/notifications` | Send and receive announcements                                              |
| Statistics    | `/api/stats`         | Cross-role placement statistics                                             |

### Important Endpoint Groups

| Area                   | Endpoints                                                                                            | Purpose                                                                                    |
| ---------------------- | ---------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------ |
| Authentication         | `/api/auth/register`, `/login`, `/logout`, `/forgot-password`, `/reset-password`, `/change-password` | Account lifecycle, JWT sessions, and password management                                   |
| Student profile        | `/api/profile/profile`, `/api/profile/profile/photo`                                                 | Academic profile, skills, projects, certifications, and profile photo                      |
| Skill analysis         | `/api/skills/analysis`                                                                               | Normalize and categorize profile skills and generate skill insights                        |
| Job matching           | `/api/jobs/recommendations`                                                                          | Ranked job-role recommendations based on skill compatibility                               |
| Dream Jobs             | `/api/jobs/options`, `/api/jobs/dream-jobs`, `/api/jobs/dream-jobs/updates`                          | Select target roles, save up to three, calculate match gaps, and retrieve hiring resources |
| Skill gaps and courses | `/api/jobs/<id>/skill-gap`, `/api/jobs/<id>/courses`                                                 | Explain missing skills and return learning recommendations                                 |
| Resumes                | `/api/resume/parse-for-profile`, `/upload`, `/uploads`, `/generate`, `/download`, `/preview`         | Parse, store, list, generate, download, and preview resumes                                |
| Dashboards             | `/api/dashboard/student`, `/coordinator`, `/admin`, `/student/prediction`                            | Role-specific summaries and placement prediction                                           |
| Companies and roles    | `/api/admin/companies`, `/api/admin/jobs`                                                            | Manage employers and job roles                                                             |
| Reusable shortlists    | `/api/admin/student-shortlists`, `/api/admin/student-shortlists/<id>`                                | Save, list, update, and delete role-independent student lists                              |
| Legacy job shortlists  | `/api/admin/jobs/<id>/shortlist`                                                                     | Retained API for job-specific shortlist records                                            |
| Drives                 | `/api/placements/drives`, `/api/placements/drive-management`                                         | Student registration and officer drive management                                          |
| Interviews             | `/api/interviews`, `/api/interviews/my`                                                              | Schedule, update, delete, and view interviews                                              |
| Notifications          | `/api/notifications`, `/api/notifications/student`                                                   | Broadcast and retrieve notifications                                                       |
| Placements             | `/api/placements`, `/api/placements/my`                                                              | Create, update, delete, and view placement records                                         |
| Admin tools            | `/api/admin/users`, `/api/admin/skills/taxonomy`, `/api/admin/courses`, `/api/admin/predictions/*`   | User management, taxonomy, courses, and ML prediction operations                           |

Protected endpoints require the JWT returned by `/api/auth/login`. Access is restricted by role where indicated in the route implementation.

### Frontend Route Map

| Area                        | Routes                                                                                                                                                                                                                                                     |
| --------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Public                      | `/`, `/login`, `/register`, `/forgot-password`, `/reset-password`                                                                                                                                                                                          |
| Student                     | `/student/dashboard`, `/student/profile`, `/student/skills`, `/student/jobs`, `/student/dream-jobs`, `/student/drives`, `/student/jobs/:id/gap`, `/student/resume`, `/student/settings`, `/student/notifications`, `/student/interviews`, `/student/stats` |
| Placement officer and admin | `/admin/dashboard`, `/admin/companies`, `/admin/jobs`, `/admin/shortlist`, `/admin/analytics`, `/admin/courses`, `/admin/interviews`, `/admin/notifications`, `/admin/placements`, `/admin/drives`, `/admin/stats`, `/admin/settings`                      |
| Admin only                  | `/admin/users`, `/admin/skills`                                                                                                                                                                                                                            |

---

## Role-Based Access

```
Admin
  └── Full access to everything below +
      └── User Management (create/edit/role-change)
      └── Skill Taxonomy Management

Placement Officer
  └── Companies, Job Roles, Shortlisting
  └── Placement Drives, Interviews, Placements, Notifications
  └── Courses, Analytics, Statistics & Placement Prediction

Student
  └── Profile, Resume, Skill Analysis
  └── Job Recommendations, Dream Jobs, Hiring Updates, Skill Gap
  └── Courses, Placement Drives, Interviews, Notifications, Statistics
  └── Settings and password management
```

Login redirects automatically based on role:

- `student` → `/student/dashboard`
- `placement_officer` → `/admin/dashboard` (coordinator view)
- `admin` → `/admin/dashboard` (admin view)

---

## Environment Variables

### Backend (process environment / hosting-provider settings)

`backend/run.py` does not load `.env` files itself. Set these variables in the shell before starting the API, or configure them in the hosting provider's environment settings.

| Variable                   | Required | Description                                        |
| -------------------------- | -------- | -------------------------------------------------- |
| `FLASK_CONFIG`             | No       | `development` by default; set to `production` when deployed |
| `SECRET_KEY`               | Production | Flask secret key; development has a code default |
| `JWT_SECRET_KEY`           | Production | JWT signing key; development has a code default  |
| `JWT_TOKEN_EXPIRY_MINUTES` | No       | Token TTL (default: 30 in the current backend config) |
| `DATABASE_URL`             | Yes      | MySQL connection string                            |
| `SPACY_MODEL`              | No       | SpaCy model (default: `en_core_web_sm`)            |
| `UPLOAD_FOLDER`            | No       | Resume upload path (default: `uploads`)            |
| `FRONTEND_URL`             | No       | For email links (default: `http://localhost:3000`) |
| `CORS_ORIGINS`             | No       | Comma-separated allowed frontend origins           |
| `SMTP_HOST`                | No       | SMTP server (leave empty for dev logging)          |
| `SMTP_PORT`                | No       | SMTP port (default: 587)                           |
| `SMTP_USER`                | No       | SMTP username                                      |
| `SMTP_PASSWORD`            | No       | SMTP password                                      |
| `FROM_EMAIL`               | No       | Sender email address                               |
| `FROM_NAME`                | No       | Sender display name                                |

### Frontend (`frontend/.env`)

| Variable            | Required | Description                                            |
| ------------------- | -------- | ------------------------------------------------------ |
| `VITE_API_BASE_URL` | No       | Backend API URL (default: `http://localhost:5000/api`) |

---

## Database Schema

The reference SQL is in [`database/schema.sql`](database/schema.sql), and tracked SQL changes are under `database/migrations/`. The current SQLAlchemy models use singular table names (for example, `user` and `student_profile`), while the reference SQL contains legacy plural names for several corresponding tables. For a fresh local development database, use `python seed.py` or `python seed_all.py`, which call `db.create_all()` before seeding. Normal application startup does not create every application table automatically; it only ensures the newer generic-shortlist tables exist. Keep `DATABASE_URL` and the database name consistent with the environment you are running; the local example uses `skillbridge`, while Docker Compose configures `skill2job`.

Key tables:

| Table                   | Description                                    |
| ----------------------- | ---------------------------------------------- |
| `user`                  | All users (students, officers, admins)         |
| `student_profile`       | Academic details, skills JSON, skill vector    |
| `company`               | Company records                                |
| `job_role`              | Job positions with skill vectors               |
| `dream_job`             | Student-specific saved target roles            |
| `placement_drive`       | Drive dates, eligibility rules, and attendance |
| `drive_registration`    | Student registration and attendance status     |
| `drive_shortlist`       | Drive-specific candidate shortlist             |
| `shortlist`             | Legacy job-specific shortlist records          |
| `student_shortlist`     | Reusable officer-created lists, independent of job roles |
| `student_shortlist_member` | Student memberships in reusable lists       |
| `interview`             | Interview scheduling and results               |
| `placement_record`      | Confirmed placements with package              |
| `skill_taxonomy`        | Canonical skills with categories and synonyms  |
| `course_recommendation` | Courses mapped to skills                       |
| `notification`          | Sent announcements                             |
| `resume_upload`         | Uploaded resume metadata and file history      |
| `password_reset_token`  | Temporary reset tokens                         |

---

## Deployment

### Docker Compose

The Compose files describe a MySQL, Gunicorn, and Nginx stack:

```bash
# Build and start all services
docker-compose up --build

# Stop
docker-compose down
```

Copy the root `.env.example` to `.env` and replace its development secrets before starting the stack. **Database bootstrap caveat:** Compose executes `database/schema.sql` only when initializing a new MySQL data volume, and that reference SQL has legacy table names that do not fully match the current SQLAlchemy models. Consequently, a clean Compose database bootstrap is not currently a verified setup; use the local Quick Start instructions for a fresh working development database, or align the SQL schema with the models before relying on Compose.

### Render + Vercel

The repository also includes a deployment guide for hosting the backend on Render, the frontend on Vercel, and MySQL on a managed provider:

- [DEPLOYMENT.md](DEPLOYMENT.md)
- [render.yaml](render.yaml)
- [frontend/vercel.json](frontend/vercel.json)

Configure `VITE_API_BASE_URL` on Vercel and `CORS_ORIGINS` / `FRONTEND_URL` on the backend with the deployed frontend origin.

---

## Running Tests

```bash
cd backend
.\venv\Scripts\Activate.ps1

# Run all tests
pytest

# Run with coverage (install pytest-cov separately if needed)
python -m pytest --cov=app tests/

# Run only unit tests
pytest tests/unit/

# Run only integration tests
pytest tests/integration/
```

Frontend checks:

```bash
cd frontend
npm run build
npm run lint
```

`npm run build` checks the production frontend build. The current repository does not include an ESLint configuration file, so `npm run lint` will report a configuration error until one is added.

---

## Operational Notes

- Resume uploads accept PDF and DOCX files; placement-drive company JD uploads accept PDF files. Uploads are limited to 10 MB. Uploaded resumes, generated resumes, profile photos, and drive JDs are stored under the configured `UPLOAD_FOLDER`.
- SMTP is optional. When SMTP credentials are empty in development, email content is logged instead of delivered.
- The backend initializes Flask-Migrate. `seed.py` and `seed_all.py` create the full set of ORM tables for a fresh local database; ordinary application startup only ensures the generic-shortlist tables exist. Use the SQL files under `database/migrations/` for tracked schema changes in environments that require migration control.
- `seed.py` creates the local demo admin `admin@skill2job.com`; `seed_all.py` creates the documented demo admin and student accounts. These scripts do not create a placement-officer account; an admin can assign that role in User Management.
- Automated tests use an in-memory SQLite database through the testing configuration; normal development and deployment use MySQL.
- Local-disk uploads are not durable on ephemeral hosting. Use persistent storage or object storage for production resume and profile-photo retention.
- Replace development secrets, seeded passwords, and default database credentials before deployment. Set `FLASK_CONFIG=production`, `CORS_ORIGINS`, and `FRONTEND_URL` for a deployed frontend.

---

## Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/your-feature`
3. Commit your changes: `git commit -m "feat: add your feature"`
4. Push to the branch: `git push origin feature/your-feature`
5. Open a Pull Request

---

## License

This project is developed as a Major Project submission. All rights reserved.

---

<div align="center">
  Built with ❤️ by <strong>Puneeth J</strong> · <a href="https://github.com/PUNEETH1307">@PUNEETH1307</a>
</div>
