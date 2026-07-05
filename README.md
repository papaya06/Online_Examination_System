# Online Examination System (OES)

A full-stack web-based examination system built with Python (Flask) featuring device fingerprinting, timed exams, and an admin panel.

## Features

- **Student Portal** — Login, take timed exams, view results with answer review
- **Device Fingerprinting** — Blocks multiple simultaneous logins from different devices
- **Auto-Submit** — Exam auto-submits when timer reaches zero
- **Live Answer Saving** — Answers are saved every 1.5s so no data is lost on refresh
- **Admin Panel** — Create exams, add/delete questions, manage students, view results
- **Results Dashboard** — Score breakdown, per-question review, class averages

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run the app
python app.py

# 3. Open your browser
# Student portal:  http://localhost:5000
# Admin panel:     http://localhost:5000/admin
```

## Default Credentials

| Role    | Username | Password  |
|---------|----------|-----------|
| Admin   | admin    | admin123  |
| Student | S001     | pass123   |
| Student | S002     | pass123   |
| Student | S003     | pass123   |

A demo exam "Introduction to Computer Science" with 5 questions is pre-loaded.

## How Device Fingerprinting Works

When a student clicks "Start Exam", the browser collects:
- User agent, platform, language
- Screen resolution, color depth, pixel ratio
- Timezone, CPU cores, device memory
- Installed plugins

These are hashed (SHA-256) into a unique fingerprint. If the same student account tries to open an exam from a **different device/browser**, the system rejects the second attempt with an error — preventing account sharing during exams.

The fingerprint is cleared when the student:
- Submits the exam
- The timer expires (auto-submit)
- Logs out

## Project Structure

```
oes/
├── app.py              # Flask app — all routes, models, logic
├── requirements.txt
├── oes.db              # SQLite database (auto-created)
└── templates/
    ├── base.html               # Shared layout & CSS
    ├── student_login.html      # Student login page
    ├── student_dashboard.html  # Exam list + fingerprint collection
    ├── take_exam.html          # Exam interface with timer
    ├── result.html             # Score + answer review
    ├── admin_login.html        # Admin login
    ├── admin_dashboard.html    # Exam & student management
    ├── admin_new_exam.html     # Create exam form
    ├── admin_exam_detail.html  # Add/delete questions
    └── admin_results.html      # View submissions & scores
```

## Tech Stack

- **Backend**: Python, Flask, Flask-SQLAlchemy
- **Database**: SQLite (zero-config; swap for PostgreSQL/MySQL for production)
- **Frontend**: Vanilla HTML/CSS/JS (no frameworks needed)
- **Security**: SHA-256 password hashing, session-based auth, device fingerprinting
