from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timedelta
import hashlib, json, os, random

app = Flask(__name__)
app.secret_key = "oes_secret_key_2024"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///oes.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)

# ─── Models ───────────────────────────────────────────────────────────────────

class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.String(20), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    password = db.Column(db.String(100), nullable=False)
    active_fingerprint = db.Column(db.String(200), nullable=True)
    active_session_exam = db.Column(db.Integer, nullable=True)

class Exam(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    duration_minutes = db.Column(db.Integer, default=30)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)
    negative_marking = db.Column(db.Boolean, default=False)
    negative_value = db.Column(db.Float, default=0.25)
    randomize_questions = db.Column(db.Boolean, default=True)
    max_tab_switches = db.Column(db.Integer, default=3)
    questions = db.relationship("Question", backref="exam", lazy=True, cascade="all, delete")
    attempts = db.relationship("Attempt", backref="exam", lazy=True, cascade="all, delete")

class Question(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(db.Integer, db.ForeignKey("exam.id"), nullable=False)
    text = db.Column(db.Text, nullable=False)
    option_a = db.Column(db.String(300), nullable=False)
    option_b = db.Column(db.String(300), nullable=False)
    option_c = db.Column(db.String(300), nullable=False)
    option_d = db.Column(db.String(300), nullable=False)
    correct = db.Column(db.String(1), nullable=False)  # A/B/C/D

class Attempt(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("student.id"), nullable=False)
    exam_id = db.Column(db.Integer, db.ForeignKey("exam.id"), nullable=False)
    started_at = db.Column(db.DateTime, default=datetime.utcnow)
    submitted_at = db.Column(db.DateTime, nullable=True)
    score = db.Column(db.Integer, nullable=True)
    total = db.Column(db.Integer, nullable=True)
    answers = db.Column(db.Text, default="{}")  # JSON
    fingerprint = db.Column(db.String(200))
    tab_switches = db.Column(db.Integer, default=0)
    question_order = db.Column(db.Text, default="[]")
    student = db.relationship("Student", backref="attempts")

# ─── Helpers ──────────────────────────────────────────────────────────────────

def hash_password(pw):
    return hashlib.sha256(pw.encode()).hexdigest()

def make_fingerprint(fp_data):
    raw = json.dumps(fp_data, sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()[:40]

def get_deadline(attempt):
    exam = Exam.query.get(attempt.exam_id)
    return attempt.started_at + timedelta(minutes=exam.duration_minutes)

def seconds_left(attempt):
    remaining = (get_deadline(attempt) - datetime.utcnow()).total_seconds()
    return max(0, int(remaining))

# ─── Seed data ────────────────────────────────────────────────────────────────

def seed():
    if Student.query.first():
        return
    # Default admin student and demo students
    students = [
        Student(student_id="S001", name="Prithvi", password=hash_password("pass123")),
        Student(student_id="S002", name="Shanaya",    password=hash_password("pass123")),
        Student(student_id="S003", name="Lavanya",  password=hash_password("pass123")),
    ]
    db.session.add_all(students)

    exam = Exam(title="Introduction to Computer Science", duration_minutes=10)
    db.session.add(exam)
    db.session.flush()

    qs = [
        Question(exam_id=exam.id, text="What does CPU stand for?",
                 option_a="Central Processing Unit", option_b="Computer Personal Unit",
                 option_c="Central Program Utility", option_d="Core Processing Unit", correct="A"),
        Question(exam_id=exam.id, text="Which language is used for web styling?",
                 option_a="Python", option_b="Java", option_c="CSS", option_d="C++", correct="C"),
        Question(exam_id=exam.id, text="What is the binary representation of 5?",
                 option_a="110", option_b="101", option_c="011", option_d="100", correct="B"),
        Question(exam_id=exam.id, text="What does RAM stand for?",
                 option_a="Read Access Memory", option_b="Random Access Module",
                 option_c="Random Access Memory", option_d="Rapid Access Memory", correct="C"),
        Question(exam_id=exam.id, text="Which of the following is an operating system?",
                 option_a="Python", option_b="Chrome", option_c="MySQL", option_d="Linux", correct="D"),
    ]
    db.session.add_all(qs)
    db.session.commit()

# ─── Student Routes ───────────────────────────────────────────────────────────

@app.route("/")
def index():
    return redirect(url_for("student_login"))

@app.route("/login", methods=["GET", "POST"])
def student_login():
    if request.method == "POST":
        sid = request.form.get("student_id", "").strip()
        pw  = request.form.get("password", "")
        student = Student.query.filter_by(student_id=sid, password=hash_password(pw)).first()
        if not student:
            flash("Invalid Student ID or password.", "error")
            return redirect(url_for("student_login"))
        session["student_id"] = student.id
        return redirect(url_for("student_dashboard"))
    return render_template("student_login.html")

@app.route("/logout")
def student_logout():
    sid = session.pop("student_id", None)
    if sid:
        student = Student.query.get(sid)
        if student:
            student.active_fingerprint = None
            student.active_session_exam = None
            db.session.commit()
    return redirect(url_for("student_login"))

@app.route("/dashboard")
def student_dashboard():
    if "student_id" not in session:
        return redirect(url_for("student_login"))
    student = Student.query.get(session["student_id"])
    exams = Exam.query.filter_by(is_active=True).all()
    completed_exam_ids = {a.exam_id for a in student.attempts if a.submitted_at}
    return render_template("student_dashboard.html", student=student, exams=exams, completed=completed_exam_ids)

@app.route("/exam/<int:exam_id>/start", methods=["POST"])
def start_exam(exam_id):
    if "student_id" not in session:
        return jsonify({"error": "Not logged in"}), 401
    student = Student.query.get(session["student_id"])
    exam = Exam.query.get_or_404(exam_id)

    # Device fingerprinting check
    fp_data = request.get_json()
    fp = make_fingerprint(fp_data)

    # Already submitted this exam?
    existing = Attempt.query.filter_by(student_id=student.id, exam_id=exam_id).first()
    if existing and existing.submitted_at:
        return jsonify({"error": "You have already completed this exam."}), 403

    # Resume existing attempt
    if existing and not existing.submitted_at:
        secs = seconds_left(existing)
        if secs == 0:
            # Time expired, auto-submit blank
            _do_submit(existing, {})
            return jsonify({"error": "Your time expired. Exam auto-submitted."}), 403
        return jsonify({"redirect": url_for("take_exam", exam_id=exam_id)})

    # Fingerprint lock: if student already has an active session elsewhere
    if student.active_fingerprint and student.active_fingerprint != fp and student.active_session_exam:
        return jsonify({"error": "Another device is already in an active session for this student. Multiple logins are not allowed."}), 403

    # Register fingerprint
    student.active_fingerprint = fp
    student.active_session_exam = exam_id

    q_ids = [q.id for q in exam.questions]
    if exam.randomize_questions:
        random.shuffle(q_ids)
    attempt = Attempt(student_id=student.id, exam_id=exam_id, fingerprint=fp, question_order=json.dumps(q_ids))
    db.session.add(attempt)
    db.session.commit()

    return jsonify({"redirect": url_for("take_exam", exam_id=exam_id)})

@app.route("/exam/<int:exam_id>/take")
def take_exam(exam_id):
    if "student_id" not in session:
        return redirect(url_for("student_login"))
    student = Student.query.get(session["student_id"])
    attempt = Attempt.query.filter_by(student_id=student.id, exam_id=exam_id).first()
    if not attempt or attempt.submitted_at:
        flash("No active attempt found.", "error")
        return redirect(url_for("student_dashboard"))
    secs = seconds_left(attempt)
    if secs == 0:
        _do_submit(attempt, json.loads(attempt.answers or "{}"))
        flash("Time expired. Your exam was auto-submitted.", "warning")
        return redirect(url_for("student_dashboard"))
    exam = Exam.query.get(exam_id)
    saved = json.loads(attempt.answers or "{}")
    return render_template("take_exam.html", exam=exam, attempt=attempt,
                           seconds_left=secs, saved_answers=saved)

@app.route("/exam/<int:exam_id>/save", methods=["POST"])
def save_answers(exam_id):
    if "student_id" not in session:
        return jsonify({"ok": False}), 401
    student = Student.query.get(session["student_id"])
    attempt = Attempt.query.filter_by(student_id=student.id, exam_id=exam_id, submitted_at=None).first()
    if not attempt:
        return jsonify({"ok": False}), 404
    data = request.get_json()
    attempt.answers = json.dumps(data.get("answers", {}))
    db.session.commit()
    return jsonify({"ok": True})

@app.route("/exam/<int:exam_id>/submit", methods=["POST"])
def submit_exam(exam_id):
    if "student_id" not in session:
        return jsonify({"error": "Not logged in"}), 401
    student = Student.query.get(session["student_id"])
    attempt = Attempt.query.filter_by(student_id=student.id, exam_id=exam_id, submitted_at=None).first()
    if not attempt:
        return jsonify({"error": "No active attempt."}), 404
    data = request.get_json()
    answers = data.get("answers", {})
    _do_submit(attempt, answers)
    return jsonify({"redirect": url_for("exam_result", attempt_id=attempt.id)})

def _do_submit(attempt, answers):
    exam = Exam.query.get(attempt.exam_id)
    score = 0
    for q in exam.questions:
        given = answers.get(str(q.id), "").upper()
        if given == q.correct:
            score += 1
        elif given and exam.negative_marking:
            score -= exam.negative_value
    score = max(0, round(score, 2))
    attempt.answers = json.dumps(answers)
    attempt.submitted_at = datetime.utcnow()
    attempt.score = score
    attempt.total = len(exam.questions)
    student = Student.query.get(attempt.student_id)
    student.active_fingerprint = None
    student.active_session_exam = None
    db.session.commit()

@app.route("/result/<int:attempt_id>")
def exam_result(attempt_id):
    if "student_id" not in session:
        return redirect(url_for("student_login"))
    attempt = Attempt.query.get_or_404(attempt_id)
    if attempt.student_id != session["student_id"]:
        return redirect(url_for("student_dashboard"))
    exam = Exam.query.get(attempt.exam_id)
    answers = json.loads(attempt.answers or "{}")
    return render_template("result.html", attempt=attempt, exam=exam, answers=answers)

# ─── Admin Routes ─────────────────────────────────────────────────────────────

ADMIN_USER = "admin"
ADMIN_PASS = hash_password("admin123")

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        if request.form.get("username") == ADMIN_USER and \
           hash_password(request.form.get("password","")) == ADMIN_PASS:
            session["admin"] = True
            return redirect(url_for("admin_dashboard"))
        flash("Invalid admin credentials.", "error")
    return render_template("admin_login.html")

@app.route("/admin/logout")
def admin_logout():
    session.pop("admin", None)
    return redirect(url_for("admin_login"))

@app.route("/admin")
def admin_dashboard():
    if not session.get("admin"):
        return redirect(url_for("admin_login"))
    exams = Exam.query.order_by(Exam.created_at.desc()).all()
    students = Student.query.all()
    return render_template("admin_dashboard.html", exams=exams, students=students)

@app.route("/admin/exam/new", methods=["GET", "POST"])
def admin_new_exam():
    if not session.get("admin"):
        return redirect(url_for("admin_login"))
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        duration = int(request.form.get("duration", 30))
        exam = Exam(
            title=title,
            duration_minutes=duration,
            negative_marking="negative_marking" in request.form,
            negative_value=float(request.form.get("negative_value", 0.25)),
            randomize_questions="randomize_questions" in request.form,
            max_tab_switches=int(request.form.get("max_tab_switches", 3)),
        )
        db.session.add(exam)
        db.session.commit()
        flash(f'Exam "{title}" created.', "success")
        return redirect(url_for("admin_exam_detail", exam_id=exam.id))
    return render_template("admin_new_exam.html")

@app.route("/admin/exam/<int:exam_id>")
def admin_exam_detail(exam_id):
    if not session.get("admin"):
        return redirect(url_for("admin_login"))
    exam = Exam.query.get_or_404(exam_id)
    return render_template("admin_exam_detail.html", exam=exam)

@app.route("/admin/exam/<int:exam_id>/add_question", methods=["POST"])
def admin_add_question(exam_id):
    if not session.get("admin"):
        return redirect(url_for("admin_login"))
    q = Question(
        exam_id=exam_id,
        text=request.form["text"],
        option_a=request.form["option_a"],
        option_b=request.form["option_b"],
        option_c=request.form["option_c"],
        option_d=request.form["option_d"],
        correct=request.form["correct"].upper()
    )
    db.session.add(q)
    db.session.commit()
    flash("Question added.", "success")
    return redirect(url_for("admin_exam_detail", exam_id=exam_id))

@app.route("/admin/exam/<int:exam_id>/delete_question/<int:q_id>", methods=["POST"])
def admin_delete_question(exam_id, q_id):
    if not session.get("admin"):
        return redirect(url_for("admin_login"))
    q = Question.query.get_or_404(q_id)
    db.session.delete(q)
    db.session.commit()
    flash("Question deleted.", "success")
    return redirect(url_for("admin_exam_detail", exam_id=exam_id))

@app.route("/admin/exam/<int:exam_id>/toggle", methods=["POST"])
def admin_toggle_exam(exam_id):
    if not session.get("admin"):
        return redirect(url_for("admin_login"))
    exam = Exam.query.get_or_404(exam_id)
    exam.is_active = not exam.is_active
    db.session.commit()
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/exam/<int:exam_id>/delete", methods=["POST"])
def admin_delete_exam(exam_id):
    if not session.get("admin"):
        return redirect(url_for("admin_login"))
    exam = Exam.query.get_or_404(exam_id)
    db.session.delete(exam)
    db.session.commit()
    flash("Exam deleted.", "success")
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/exam/<int:exam_id>/results")
def admin_exam_results(exam_id):
    if not session.get("admin"):
        return redirect(url_for("admin_login"))
    exam = Exam.query.get_or_404(exam_id)
    attempts = Attempt.query.filter_by(exam_id=exam_id).all()
    return render_template("admin_results.html", exam=exam, attempts=attempts)

@app.route("/admin/student/add", methods=["POST"])
def admin_add_student():
    if not session.get("admin"):
        return redirect(url_for("admin_login"))
    sid = request.form.get("student_id","").strip()
    name = request.form.get("name","").strip()
    pw = request.form.get("password","")
    if Student.query.filter_by(student_id=sid).first():
        flash("Student ID already exists.", "error")
    else:
        db.session.add(Student(student_id=sid, name=name, password=hash_password(pw)))
        db.session.commit()
        flash(f"Student {name} added.", "success")
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/student/<int:sid>/delete", methods=["POST"])
def admin_delete_student(sid):
    if not session.get("admin"):
        return redirect(url_for("admin_login"))
    s = Student.query.get_or_404(sid)
    db.session.delete(s)
    db.session.commit()
    flash("Student removed.", "success")
    return redirect(url_for("admin_dashboard"))

@app.route("/exam/<int:exam_id>/tabswitch", methods=["POST"])
def log_tab_switch(exam_id):
    if "student_id" not in session:
        return jsonify({"ok": False}), 401
    student = Student.query.get(session["student_id"])
    attempt = Attempt.query.filter_by(student_id=student.id, exam_id=exam_id, submitted_at=None).first()
    if attempt:
        attempt.tab_switches = (attempt.tab_switches or 0) + 1
        db.session.commit()
        exam = Exam.query.get(exam_id)
        # Check if student exceeded limit
        if attempt.tab_switches > exam.max_tab_switches:
            _log_suspicious(student, exam, attempt.tab_switches)
            return jsonify({"ok": True, "count": attempt.tab_switches, "warning": True})
        return jsonify({"ok": True, "count": attempt.tab_switches, "warning": False})
    return jsonify({"ok": False})

def _log_suspicious(student, exam, switch_count):
    log_path = os.path.join(os.path.dirname(__file__), "suspicious_students.txt")
    timestamp = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{timestamp}] {student.name} ({student.student_id}) | Exam: {exam.title} | Tab Switches: {switch_count}\n"
    # Avoid duplicate entries
    if os.path.exists(log_path):
        with open(log_path, "r") as f:
            if line in f.read():
                return
    with open(log_path, "a") as f:
        f.write(line)

@app.route("/leaderboard/<int:exam_id>")
def leaderboard(exam_id):
    if "student_id" not in session:
        return redirect(url_for("student_login"))
    exam = Exam.query.get_or_404(exam_id)
    lb = _get_leaderboard(exam_id)
    return render_template("leaderboard.html", exam=exam, leaderboard=lb)

def _get_leaderboard(exam_id):
    attempts = Attempt.query.filter_by(exam_id=exam_id).filter(
        Attempt.submitted_at.isnot(None)).all()
    lb = []
    for a in attempts:
        pct = round((a.score / a.total) * 100, 1) if a.total else 0
        duration = int((a.submitted_at - a.started_at).total_seconds())
        lb.append({
            "name": a.student.name,
            "student_id": a.student.student_id,
            "score": a.score,
            "total": a.total,
            "pct": pct,
            "duration": duration,
            "tab_switches": a.tab_switches or 0,
        })
    lb.sort(key=lambda x: (-x["pct"], x["duration"]))
    for i, entry in enumerate(lb):
        entry["rank"] = i + 1
    return lb

@app.route("/admin/exam/<int:exam_id>/edit_question/<int:q_id>", methods=["GET", "POST"])
def admin_edit_question(exam_id, q_id):
    if not session.get("admin"):
        return redirect(url_for("admin_login"))
    q = Question.query.get_or_404(q_id)
    if request.method == "POST":
        q.text = request.form["text"]
        q.option_a = request.form["option_a"]
        q.option_b = request.form["option_b"]
        q.option_c = request.form["option_c"]
        q.option_d = request.form["option_d"]
        q.correct = request.form["correct"].upper()
        db.session.commit()
        flash("Question updated.", "success")
        return redirect(url_for("admin_exam_detail", exam_id=exam_id))
    return render_template("admin_edit_question.html", exam_id=exam_id, q=q)

@app.route("/admin/suspicious")
def admin_suspicious():
    if not session.get("admin"):
        return redirect(url_for("admin_login"))
    log_path = os.path.join(os.path.dirname(__file__), "suspicious_students.txt")
    entries = []
    if os.path.exists(log_path):
        with open(log_path, "r") as f:
            entries = f.readlines()
    return render_template("admin_suspicious.html", entries=entries)

@app.route("/admin/suspicious/download")
def admin_suspicious_download():
    if not session.get("admin"):
        return redirect(url_for("admin_login"))
    log_path = os.path.join(os.path.dirname(__file__), "suspicious_students.txt")
    if os.path.exists(log_path):
        from flask import send_file
        return send_file(log_path, as_attachment=True, download_name="suspicious_students.txt")
    flash("No suspicious activity logged yet.", "warning")
    return redirect(url_for("admin_suspicious"))

if __name__ == "__main__":
    with app.app_context():
        db.create_all()
        seed()
    app.run(debug=True, port=5000)
