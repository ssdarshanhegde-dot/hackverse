import json
import smtplib
import os
from email.message import EmailMessage
from pathlib import Path
from urllib import request, error

# Load .env file from node_backend directory
env_path = Path(__file__).parent / "node_backend" / ".env"
if env_path.exists():
    with open(env_path) as f:
        for line in f:
            if line.strip() and not line.startswith("#"):
                key, value = line.strip().split("=", 1)
                os.environ.setdefault(key.strip(), value.strip())
else:
    # Fallback: try looking in parent directory
    env_path = Path(__file__).parent.parent / ".env"
    if env_path.exists():
        with open(env_path) as f:
            for line in f:
                if line.strip() and not line.startswith("#"):
                    key, value = line.strip().split("=", 1)
                    os.environ.setdefault(key.strip(), value.strip())


def _resolve_smtp(smtp_user, smtp_password, smtp_host, smtp_port):
    user = smtp_user or os.getenv("SMTP_USER", "")
    password = smtp_password or os.getenv("SMTP_PASSWORD", "")
    host = smtp_host or os.getenv("SMTP_HOST", "smtp.gmail.com")
    port = int(os.getenv("SMTP_PORT", str(smtp_port or 587)))
    return user, password, host, port


def send_email(
    parent_email,
    topic,
    status,
    student_name="Student",
    smtp_user="",
    smtp_password="",
    smtp_host="smtp.gmail.com",
    smtp_port=587,
):
    try:
        smtp_user, smtp_password, smtp_host, smtp_port = _resolve_smtp(
            smtp_user,
            smtp_password,
            smtp_host,
            smtp_port,
        )

        if not smtp_user or not smtp_password:
            return False, "SMTP credentials not configured"

        message = EmailMessage()
        message["Subject"] = "AI Study Planner - Task Completion Alert"
        message["From"] = smtp_user
        message["To"] = parent_email
        message.set_content(
            f"Hello Parent,\n\nStudent Name: {student_name}\nTopic: {topic}\n"
            f"Status: {status}\n\nPrediction based on ML behavioral analysis.\n\nRegards,\nAI Study Planner"
        )

        server = smtplib.SMTP(smtp_host, smtp_port)
        server.starttls()
        server.login(smtp_user, smtp_password)
        server.send_message(message)
        server.quit()
        return True, "Email sent"
    except Exception as exc:
        return False, f"Email failed: {exc}"


def send_parent_alert_email(
    to_email,
    student_name,
    subject,
    status,
    score=None,
    smtp_user="",
    smtp_password="",
    smtp_host="smtp.gmail.com",
    smtp_port=587,
):
    try:
        smtp_user, smtp_password, smtp_host, smtp_port = _resolve_smtp(
            smtp_user,
            smtp_password,
            smtp_host,
            smtp_port,
        )

        if not smtp_user or not smtp_password:
            return False, "SMTP credentials not configured"

        score_part = f"Score: {score}" if score is not None else "Score: N/A"
        message = EmailMessage()
        message["Subject"] = "AI Study Planner Pro Alert"
        message["From"] = smtp_user
        message["To"] = to_email
        message.set_content(
            f"Hello Parent,\n\nStudent: {student_name}\nSubject: {subject}\n"
            f"Status: {status}\n{score_part}\n\nPlease review this update.\n\nRegards,\nAI Study Planner Pro"
        )

        server = smtplib.SMTP(smtp_host, smtp_port)
        server.starttls()
        server.login(smtp_user, smtp_password)
        server.send_message(message)

        server.quit()
        return True, "Email sent"
    except Exception as exc:
        return False, f"Email failed: {exc}"


def send_email_with_attachment(
    to_email,
    subject,
    message,
    file_path,
    smtp_user="",
    smtp_password="",
    smtp_host="smtp.gmail.com",
    smtp_port=587,
):
    try:
        smtp_user, smtp_password, smtp_host, smtp_port = _resolve_smtp(
            smtp_user,
            smtp_password,
            smtp_host,
            smtp_port,
        )

        if not smtp_user or not smtp_password:
            return False, "SMTP credentials not configured"

        email_message = EmailMessage()
        email_message["Subject"] = subject
        email_message["From"] = smtp_user
        email_message["To"] = to_email
        email_message.set_content(message)

        with open(file_path, "rb") as attachment:
            file_data = attachment.read()
            file_name = os.path.basename(file_path)
            email_message.add_attachment(
                file_data,
                maintype="application",
                subtype="pdf",
                filename=file_name,
            )

        server = smtplib.SMTP(smtp_host, smtp_port)
        server.starttls()
        server.login(smtp_user, smtp_password)
        server.send_message(email_message)
        server.quit()
        return True, "Email with attachment sent"
    except Exception as exc:
        return False, f"Email with attachment failed: {exc}"


def send_email_via_node_api(
    student_name,
    parent_email,
    subject,
    score,
    time_spent,
    status,
    ml_confidence,
    engagement_score=0,
    violations=0,
    scheduled_time="",
    actual_login_time="",
    active_time=0,
    final_status="",
):
    """Send email alert using the Node.js backend /send-email endpoint."""
    configured_url = os.getenv("NODE_EMAIL_API_URL", "http://localhost:5000").rstrip("/")
    endpoint = configured_url if configured_url.endswith("/send-email") else f"{configured_url}/send-email"
    payload = {
        "student_name": student_name,
        "parent_email": parent_email,
        "subject": subject,
        "score": score,
        "time_spent": time_spent,
        "active_time": active_time,
        "scheduled_time": scheduled_time,
        "actual_login_time": actual_login_time,
        "engagement_score": round(float(engagement_score), 4),
        "violations": int(violations),
        "status": status,
        "final_status": final_status or status,
        "ml_confidence": round(float(ml_confidence), 4),
        "message": (
            f"Scheduled Time: {scheduled_time or 'N/A'}\n"
            f"Actual Login Time: {actual_login_time or 'N/A'}\n"
            f"Time Spent: {time_spent} seconds\\n"
            f"Active Time: {active_time} seconds\n"
            f"Engagement Score: {round(float(engagement_score), 4)}\\n"
            f"Violations: {int(violations)}\\n"
            f"ML Confidence: {round(float(ml_confidence) * 100, 2)}%\\n"
            f"Final Status: {final_status or status}"
        ),
    }

    data = json.dumps(payload).encode("utf-8")
    req = request.Request(
        endpoint,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with request.urlopen(req, timeout=10) as resp:
            body = resp.read().decode("utf-8", errors="ignore")
            return True, body or "Node email sent"
    except error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")
        return False, f"Node email HTTP error {exc.code}: {detail}"
    except Exception as exc:
        return False, f"Node email failed: {exc}"