# PhishGuard Training Simulator

Ethical corporate phishing awareness and training simulator for a final thesis project.

The application does **not** send real phishing emails, collect credentials, or request sensitive data. It only presents fictional email scenarios so employees can practice identifying phishing indicators.

## Features

- Flask, SQLite, Jinja templates, Bootstrap, Chart.js
- Admin and Employee roles
- Secure password hashing
- 20 fictional phishing/legitimate email scenarios
- Employee test scoring with risk levels
- Training requirement and completion tracking
- Admin metrics, charts, and employee results table

## Run in PyCharm or Terminal

```bash
cd phishguard_flask
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000`.

The SQLite database is created automatically at `instance/phishguard.sqlite3`.

## Demo Flow

1. Register an Admin account.
2. Register an Employee account.
3. Log in as the employee and complete the 20-question simulation.
4. Log in as admin to view company-wide results and charts.

## Safety Notes

- All scenarios are fictional and marked for awareness training.
- The app never asks for real passwords except account login/registration.
- There are no email sending, tracking pixel, credential capture, or phishing delivery features.
