from datetime import datetime
from functools import wraps

from flask import Flask, flash, redirect, render_template, request, session, url_for
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash


db = SQLAlchemy()


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)

    results = db.relationship("TestResult", backref="user", lazy=True, cascade="all, delete-orphan")
    training_status = db.relationship(
        "TrainingStatus", backref="user", uselist=False, cascade="all, delete-orphan"
    )


class Question(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sender_name = db.Column(db.String(120), nullable=False)
    sender_email = db.Column(db.String(160), nullable=False)
    subject = db.Column(db.String(200), nullable=False)
    body = db.Column(db.Text, nullable=False)
    correct_answer = db.Column(db.String(20), nullable=False)
    explanation = db.Column(db.Text, nullable=False)


class TestResult(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    correct_count = db.Column(db.Integer, nullable=False)
    wrong_count = db.Column(db.Integer, nullable=False)
    score_percentage = db.Column(db.Float, nullable=False)
    risk_level = db.Column(db.String(30), nullable=False)
    passed = db.Column(db.Boolean, nullable=False)
    training_required = db.Column(db.Boolean, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    answers = db.relationship("Answer", backref="test_result", lazy=True, cascade="all, delete-orphan")


class Answer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    test_result_id = db.Column(db.Integer, db.ForeignKey("test_result.id"), nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey("question.id"), nullable=False)
    selected_answer = db.Column(db.String(20), nullable=False)
    is_correct = db.Column(db.Boolean, nullable=False)

    question = db.relationship("Question")


class TrainingStatus(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), unique=True, nullable=False)
    completed = db.Column(db.Boolean, nullable=False, default=False)
    completed_at = db.Column(db.DateTime, nullable=True)


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY="change-this-secret-key-for-production",
        SQLALCHEMY_DATABASE_URI="sqlite:///phishguard.sqlite3",
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
    )
    if test_config:
        app.config.update(test_config)

    db.init_app(app)

    with app.app_context():
        db.create_all()
        seed_questions()

    register_routes(app)
    return app


def current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    return db.session.get(User, user_id)


def latest_result(user_id):
    return (
        TestResult.query.filter_by(user_id=user_id)
        .order_by(TestResult.created_at.desc())
        .first()
    )


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user():
            flash("Please log in first.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped


def role_required(role):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = current_user()
            if not user:
                flash("Please log in first.", "warning")
                return redirect(url_for("login"))
            if user.role != role:
                flash("You do not have permission to view that page.", "danger")
                return redirect(url_for("index"))
            return view(*args, **kwargs)

        return wrapped

    return decorator


def calculate_risk(correct_count):
    if correct_count >= 18:
        return "Low Risk"
    if correct_count >= 15:
        return "Medium Risk"
    return "High Risk"


def register_routes(app):
    @app.context_processor
    def inject_user():
        return {"current_user": current_user()}

    @app.route("/")
    def index():
        return render_template("index.html")

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            role = request.form.get("role", "Employee")

            if role not in {"Admin", "Employee"}:
                flash("Please select a valid role.", "danger")
                return redirect(url_for("register"))
            if not name or not email or not password:
                flash("Name, email, and password are required.", "danger")
                return redirect(url_for("register"))
            if User.query.filter_by(email=email).first():
                flash("An account with that email already exists.", "danger")
                return redirect(url_for("register"))

            user = User(
                name=name,
                email=email,
                password_hash=generate_password_hash(password),
                role=role,
            )
            db.session.add(user)
            db.session.commit()
            flash("Registration successful. You can now log in.", "success")
            return redirect(url_for("login"))

        return render_template("register.html")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            user = User.query.filter_by(email=email).first()

            if not user or not check_password_hash(user.password_hash, password):
                flash("Invalid email or password.", "danger")
                return redirect(url_for("login"))

            session.clear()
            session["user_id"] = user.id
            session["role"] = user.role
            flash(f"Welcome back, {user.name}.", "success")
            if user.role == "Admin":
                return redirect(url_for("admin_dashboard"))
            return redirect(url_for("employee_dashboard"))

        return render_template("login.html")

    @app.route("/logout")
    def logout():
        session.clear()
        flash("You have been logged out.", "info")
        return redirect(url_for("index"))

    @app.route("/employee/dashboard")
    @role_required("Employee")
    def employee_dashboard():
        user = current_user()
        result = latest_result(user.id)
        training = user.training_status
        return render_template("employee_dashboard.html", result=result, training=training)

    @app.route("/test/start")
    @role_required("Employee")
    def test_start():
        questions = Question.query.order_by(Question.id.asc()).all()
        return render_template("test.html", questions=questions)

    @app.route("/test/submit", methods=["POST"])
    @role_required("Employee")
    def test_submit():
        user = current_user()
        questions = Question.query.order_by(Question.id.asc()).all()
        correct_count = 0
        pending_answers = []

        for question in questions:
            selected = request.form.get(f"question_{question.id}", "")
            is_correct = selected == question.correct_answer
            if is_correct:
                correct_count += 1
            pending_answers.append((question, selected or "No answer", is_correct))

        total = len(questions)
        wrong_count = total - correct_count
        score_percentage = round((correct_count / total) * 100, 2) if total else 0
        passed = correct_count >= 15
        result = TestResult(
            user_id=user.id,
            correct_count=correct_count,
            wrong_count=wrong_count,
            score_percentage=score_percentage,
            risk_level=calculate_risk(correct_count),
            passed=passed,
            training_required=not passed,
        )
        db.session.add(result)
        db.session.flush()

        for question, selected, is_correct in pending_answers:
            db.session.add(
                Answer(
                    test_result_id=result.id,
                    question_id=question.id,
                    selected_answer=selected,
                    is_correct=is_correct,
                )
            )

        if not passed:
            training = user.training_status or TrainingStatus(user_id=user.id)
            training.completed = False
            training.completed_at = None
            db.session.add(training)

        db.session.commit()
        return redirect(url_for("test_result", id=result.id))

    @app.route("/test/result/<int:id>")
    @role_required("Employee")
    def test_result(id):
        result = db.session.get(TestResult, id)
        if not result or result.user_id != current_user().id:
            flash("Result not found.", "danger")
            return redirect(url_for("employee_dashboard"))
        wrong_answers = [answer for answer in result.answers if not answer.is_correct]
        return render_template("result.html", result=result, wrong_answers=wrong_answers)

    @app.route("/training")
    @role_required("Employee")
    def training():
        user = current_user()
        result = latest_result(user.id)
        status = user.training_status
        if result and result.training_required:
            return render_template("training.html", status=status)
        flash("Training is unlocked after a failed simulation test.", "info")
        return redirect(url_for("employee_dashboard"))

    @app.route("/training/complete", methods=["POST"])
    @role_required("Employee")
    def training_complete():
        user = current_user()
        training = user.training_status or TrainingStatus(user_id=user.id)
        training.completed = True
        training.completed_at = datetime.utcnow()
        db.session.add(training)
        db.session.commit()
        flash("Training marked as completed.", "success")
        return redirect(url_for("employee_dashboard"))

    @app.route("/admin/dashboard")
    @role_required("Admin")
    def admin_dashboard():
        metrics = build_admin_metrics()
        return render_template("admin_dashboard.html", metrics=metrics)

    @app.route("/admin/results")
    @role_required("Admin")
    def admin_results():
        rows = build_results_rows()
        return render_template("admin_results.html", rows=rows)


def build_admin_metrics():
    employees = User.query.filter_by(role="Employee").all()
    results = [latest_result(employee.id) for employee in employees]
    results = [result for result in results if result]
    total_tests = len(results)
    passed = sum(1 for result in results if result.passed)
    failed = total_tests - passed
    average_score = round(sum(result.score_percentage for result in results) / total_tests, 2) if total_tests else 0
    training_required = sum(1 for result in results if result.training_required)
    training_completed = sum(
        1
        for employee in employees
        if employee.training_status and employee.training_status.completed
    )
    completion_rate = round((training_completed / training_required) * 100, 2) if training_required else 0
    risk_counts = {
        "Low Risk": sum(1 for result in results if result.risk_level == "Low Risk"),
        "Medium Risk": sum(1 for result in results if result.risk_level == "Medium Risk"),
        "High Risk": sum(1 for result in results if result.risk_level == "High Risk"),
    }
    return {
        "total_employees": len(employees),
        "total_tests": total_tests,
        "average_score": average_score,
        "passed": passed,
        "failed": failed,
        "training_required": training_required,
        "training_completed": training_completed,
        "completion_rate": completion_rate,
        "risk_counts": risk_counts,
    }


def build_results_rows():
    rows = []
    employees = User.query.filter_by(role="Employee").order_by(User.name.asc()).all()
    for employee in employees:
        result = latest_result(employee.id)
        training = employee.training_status
        rows.append({"employee": employee, "result": result, "training": training})
    return rows


def seed_questions():
    if Question.query.count() >= 20:
        return

    questions = [
        ("IT Service Desk", "it-helpdesk@company.example", "Scheduled password expiry notice", "Your corporate password expires next week. Please open the internal IT portal from the company intranet and follow the normal reset process.", "Legitimate", "The message avoids external links, uses normal timing, and directs employees to the known internal portal."),
        ("Microsoft 365 Security", "microsoft365-alerts@secure-login.example", "Mailbox locked: verify now", "Your mailbox will be disabled in 15 minutes. Click http://m365-verify.example/login to keep access.", "Phishing", "Urgent pressure and a look-alike external domain are strong phishing indicators."),
        ("Human Resources", "hr@company.example", "Updated leave policy", "The updated annual leave policy is now available in the HR section of the intranet. No action is required today.", "Legitimate", "The sender is internal, the wording is calm, and it does not request credentials or immediate action."),
        ("Payroll Team", "payroll-update@company-benefits.example", "Salary adjustment document", "Open the attached salary_adjustment.exe file to review your confidential pay increase.", "Phishing", "Executable attachments and unexpected salary lures are common phishing tactics."),
        ("Facilities", "facilities@company.example", "Meeting room maintenance Friday", "Conference rooms on floor 4 will be unavailable Friday from 09:00 to 12:00 for projector maintenance.", "Legitimate", "This is a routine internal notice with no suspicious link, attachment, or credential request."),
        ("Delivery Support", "support@parcel-redelivery.example", "Package delivery failed", "We could not deliver your company package. Pay a small redelivery fee at http://parcel-fee.example within 2 hours.", "Phishing", "Unexpected payment requests, urgency, and unknown domains are warning signs."),
        ("CEO Office", "ceo.office@gmail.example", "Urgent confidential transfer", "I am in a meeting. Purchase gift cards immediately and send the codes to this address. Do not call me.", "Phishing", "Unusual payment instructions, secrecy, and an external sender pretending to be leadership indicate phishing."),
        ("Project Phoenix", "project.phoenix@company.example", "Sprint notes and next steps", "Thanks for today's review. The sprint notes are posted in the normal project workspace under Phoenix > Meetings.", "Legitimate", "The message references a known workspace and does not ask the recipient to bypass normal processes."),
        ("Cloud Drive", "sharing@cloud-storage-access.example", "Document shared with you", "A confidential board document has been shared. Sign in at http://cloud-storage-access.example to view it.", "Phishing", "A generic shared-document lure with an unfamiliar sign-in domain is suspicious."),
        ("Internal Communications", "newsletter@company.example", "Company newsletter - May edition", "This month's newsletter includes product updates, volunteer events, and office announcements. Read it on the intranet news page.", "Legitimate", "A routine newsletter with internal location guidance and no urgent request is likely legitimate."),
        ("Bank Security", "alerts@bank-secure-center.example", "Corporate card suspended", "Your corporate card is suspended. Confirm your card number and security code at the link below.", "Phishing", "Requests for payment card details are sensitive-data collection attempts and should be reported."),
        ("Legal Department", "legal@company.example", "Contract review meeting moved", "The vendor contract review has moved to Thursday at 14:00. Calendar invitations have been updated.", "Legitimate", "This is a normal scheduling update and does not request risky behavior."),
        ("Benefits Portal", "benefits@company-rewards.example", "New bonus benefit available", "Log in with your company email password to claim your bonus before midnight.", "Phishing", "Credential requests on an unfamiliar benefits domain and deadline pressure are phishing signs."),
        ("IT Operations", "it.operations@company.example", "Planned network maintenance", "Network maintenance is scheduled Saturday 22:00-23:00. VPN access may be interrupted. No user action is needed.", "Legitimate", "Clear operational information with no credential request or external link is consistent with a legitimate notice."),
        ("Accounts Payable", "invoice@vendor-payments.example", "Overdue invoice attachment", "Please open the attached invoice.zip and approve payment today to avoid penalties.", "Phishing", "Unexpected compressed attachments and payment pressure are risky and should be verified."),
        ("Security Awareness Team", "security.awareness@company.example", "Monthly security tip", "This month, remember to report suspicious emails using the Report Phishing button in your mail client.", "Legitimate", "The sender and topic align with awareness training and the advice uses approved reporting channels."),
        ("Document Scanner", "scanner@company.example", "Scanned file from reception", "Reception scanned a visitor form for your department. The PDF is stored in the shared admin folder.", "Legitimate", "The message points to a normal shared folder and does not include a suspicious attachment or link."),
        ("Help Desk", "helpdesk@company-reset.example", "Account verification required", "We detected unusual activity. Reply with your username and password so we can verify ownership.", "Phishing", "Legitimate support teams should never ask users to reply with passwords."),
        ("Marketing Team", "marketing@company.example", "Campaign draft feedback", "Please review the campaign draft in the approved marketing workspace before Friday's planning meeting.", "Legitimate", "The message uses normal collaboration channels and contains no suspicious demand."),
        ("Tax Authority Notice", "notice@tax-refund-office.example", "Refund pending approval", "Your business tax refund is waiting. Enter bank details at http://tax-refund-office.example to receive payment.", "Phishing", "Unexpected refund claims and bank-detail requests through an unknown domain are phishing indicators."),
    ]

    for sender_name, sender_email, subject, body, correct_answer, explanation in questions:
        db.session.add(
            Question(
                sender_name=sender_name,
                sender_email=sender_email,
                subject=subject,
                body=body,
                correct_answer=correct_answer,
                explanation=explanation,
            )
        )
    db.session.commit()


app = create_app()


if __name__ == "__main__":
    app.run(debug=True)
