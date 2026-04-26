import os
from datetime import datetime
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer


def _safe_filename(value):
    cleaned = "".join(char if char.isalnum() or char in ("-", "_") else "_" for char in str(value))
    return cleaned.strip("_") or "student"


def _section(title, section_style):
    return Paragraph(title, section_style)


def _line(label, value, line_style):
    safe_value = value if str(value).strip() else "N/A"
    return Paragraph(f"<b>{label}:</b> {safe_value}", line_style)


def _parse_legacy_input(student_data):
    quiz_scores = student_data.get("quiz_scores", [])
    latest_quiz = quiz_scores[0] if quiz_scores else {}
    topics = student_data.get("topics_studied", [])

    return {
        "student_name": student_data.get("student_name", "Student"),
        "parent_name": student_data.get("parent_email", "N/A"),
        "subject": latest_quiz.get("subject") or (student_data.get("subjects") or ["General"])[0],
        "topic": topics[0] if topics else student_data.get("reason", "General Topic"),
        "score": student_data.get("latest_score", latest_quiz.get("score", "N/A")),
        "status": student_data.get("final_status", "Not Completed"),
        "prediction": student_data.get("ml_prediction", "Unknown"),
        "student_id": student_data.get("student_id"),
    }


def generate_report(
    student_name,
    parent_name=None,
    subject=None,
    topic=None,
    score=None,
    status=None,
    prediction=None,
    student_id=None,
):
    """Generate a professional student performance PDF and return its file path."""
    if isinstance(student_name, dict):
        legacy = _parse_legacy_input(student_name)
        student_name = legacy["student_name"]
        parent_name = legacy["parent_name"]
        subject = legacy["subject"]
        topic = legacy["topic"]
        score = legacy["score"]
        status = legacy["status"]
        prediction = legacy["prediction"]
        student_id = legacy["student_id"]

    now = datetime.now()
    date_text = now.strftime("%Y-%m-%d")
    day_text = now.strftime("%A")
    time_text = now.strftime("%H:%M:%S")

    reports_dir = Path(os.getenv("REPORTS_DIR", "reports"))
    reports_dir.mkdir(parents=True, exist_ok=True)
    stamp = now.strftime("%Y%m%d_%H%M%S")
    if student_id is not None:
        file_name = f"student_report_{student_id}_{stamp}.pdf"
    else:
        file_name = f"student_report_{_safe_filename(student_name)}_{stamp}.pdf"
    file_path = str(reports_dir / file_name)

    doc = SimpleDocTemplate(
        file_path,
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=16 * mm,
    )

    sample_styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=sample_styles["Title"],
        fontSize=22,
        leading=28,
        alignment=1,
        textColor=colors.HexColor("#114B8C"),
        spaceAfter=8,
    )
    subtitle_style = ParagraphStyle(
        "Subtitle",
        parent=sample_styles["BodyText"],
        alignment=1,
        fontSize=10,
        textColor=colors.HexColor("#4F5B6B"),
        spaceAfter=10,
    )
    section_style = ParagraphStyle(
        "SectionHeading",
        parent=sample_styles["Heading2"],
        fontSize=12,
        leading=14,
        textColor=colors.white,
        backColor=colors.HexColor("#2E75B6"),
        leftIndent=6,
        rightIndent=6,
        spaceBefore=8,
        spaceAfter=6,
    )
    line_style = ParagraphStyle(
        "FieldLine",
        parent=sample_styles["BodyText"],
        fontSize=10.5,
        leading=14,
        textColor=colors.HexColor("#1F2933"),
        leftIndent=6,
    )
    footer_style = ParagraphStyle(
        "Footer",
        parent=sample_styles["BodyText"],
        alignment=1,
        fontSize=9,
        textColor=colors.HexColor("#6B7280"),
    )

    flow = []
    flow.append(Paragraph("STUDENT PERFORMANCE REPORT", title_style))
    flow.append(Paragraph("Professional Progress Summary", subtitle_style))
    flow.append(HRFlowable(width="100%", thickness=1.2, color=colors.HexColor("#2E75B6")))
    flow.append(Spacer(1, 8))

    flow.append(_section("Section 1: Student Details", section_style))
    flow.append(_line("Student Name", student_name, line_style))
    flow.append(_line("Parent Name", parent_name, line_style))
    flow.append(Spacer(1, 6))
    flow.append(HRFlowable(width="100%", thickness=0.7, color=colors.HexColor("#CBD5E1")))

    flow.append(_section("Section 2: Academic Details", section_style))
    flow.append(_line("Subject", subject, line_style))
    flow.append(_line("Topic", topic, line_style))
    flow.append(Spacer(1, 6))
    flow.append(HRFlowable(width="100%", thickness=0.7, color=colors.HexColor("#CBD5E1")))

    flow.append(_section("Section 3: Performance", section_style))
    flow.append(_line("Marks / Score", score, line_style))
    flow.append(_line("Task Status", status, line_style))
    flow.append(_line("ML Prediction Result", prediction, line_style))
    flow.append(Spacer(1, 6))
    flow.append(HRFlowable(width="100%", thickness=0.7, color=colors.HexColor("#CBD5E1")))

    flow.append(_section("Section 4: Timestamp", section_style))
    flow.append(_line("Date", date_text, line_style))
    flow.append(_line("Day", day_text, line_style))
    flow.append(_line("Time", time_text, line_style))

    flow.append(Spacer(1, 16))
    flow.append(HRFlowable(width="60%", thickness=0.8, color=colors.HexColor("#9AA4B2"), hAlign="CENTER"))
    flow.append(Spacer(1, 6))
    flow.append(Paragraph("Generated by AI Study Planner", footer_style))

    doc.build(flow)
    return file_path
