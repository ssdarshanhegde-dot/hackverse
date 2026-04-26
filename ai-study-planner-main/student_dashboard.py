import time
import json
import os
import shutil
import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from uuid import uuid4
from urllib import error, parse, request

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from streamlit.errors import StreamlitSecretNotFoundError

from database import (
    add_ml_prediction,
    add_note,
    add_student_profile,
    add_subject,
    add_test_result,
    get_ml_predictions,
    get_parent_usernames,
    get_notes,
    get_schedule,
    get_schedule_task_by_id,
    get_student_by_user_id,
    get_subjects,
    get_tests,
    mark_pending_tasks_failed,
    replace_schedule,
    update_schedule_task_metrics,
)
from email_service import (
    send_email,
    send_email_via_node_api,
    send_email_with_attachment,
    send_parent_alert_email,
)
from ml_model import predict_duration_completion_with_confidence
from notes_generator import generate_notes_for_topics
from quiz_generator import generate_mcqs_by_topic, select_quiz_questions
from report_generator import generate_report
from scheduler import create_timetable_from_hours
from syllabus_parser import extract_text_from_upload, extract_topics_from_text


LOW_SCORE_THRESHOLD = 40
INACTIVITY_SECONDS = 45
REFRESH_SECONDS = 3
IDLE_THRESHOLD_SECONDS = 30
QUIZ_TIME_LIMIT_SECONDS = 900
EMAIL_THRESHOLD_SECONDS = 30
EMAIL_COOLDOWN_SECONDS = 180
MISSED_WINDOW_SECONDS = 300
UPLOADS_DIR = Path(os.getenv("UPLOADS_DIR", "uploads"))
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
MONITORING_JS_PATH = Path(__file__).with_name("monitoring.js")
NODE_BACKEND_DIR = Path(__file__).resolve().parent / "node_backend"


def _touch_activity():
    st.session_state.last_active_ts = time.time()


def _save_profile_photo(uploaded_file):
    if uploaded_file is None:
        return ""

    suffix = Path(uploaded_file.name).suffix.lower()
    if suffix not in {".png", ".jpg", ".jpeg", ".webp"}:
        return ""

    filename = f"student_{uuid4().hex}{suffix}"
    target = UPLOADS_DIR / filename
    with open(target, "wb") as handle:
        handle.write(uploaded_file.getbuffer())
    return str(target.resolve())


def _resolve_photo_path(path_value):
    value = str(path_value or "").strip()
    if not value:
        return None

    candidate = Path(value)
    if candidate.is_file():
        return candidate

    if not candidate.is_absolute():
        repo_candidate = Path(__file__).resolve().parent / candidate
        if repo_candidate.is_file():
            return repo_candidate

        uploads_candidate = UPLOADS_DIR / candidate.name
        if uploads_candidate.is_file():
            return uploads_candidate

    return None


def _get_node_base_url():
    session_url = st.session_state.get("node_email_api_url")
    if session_url:
        return str(session_url).rstrip("/")

    secret_url = None
    try:
        secret_url = st.secrets.get("NODE_EMAIL_API_URL", None)
    except StreamlitSecretNotFoundError:
        secret_url = None

    if secret_url:
        return str(secret_url).rstrip("/")

    env_url = os.getenv("NODE_EMAIL_API_URL")
    if env_url:
        return str(env_url).rstrip("/")

    return "http://localhost:5000"


def _is_render_environment():
    return bool(
        os.getenv("RENDER")
        or os.getenv("RENDER_SERVICE_ID")
        or os.getenv("RENDER_EXTERNAL_HOSTNAME")
    )


def _is_local_node_url(url_value):
    normalized = str(url_value or "").rstrip("/").lower()
    return normalized in {"http://localhost:5000", "http://127.0.0.1:5000"}


def _node_backend_is_healthy():
    health_url = f"{_get_node_base_url().rstrip('/')}/health"
    try:
        with request.urlopen(health_url, timeout=2) as resp:
            return int(getattr(resp, "status", 200)) == 200
    except Exception:
        return False


def _start_local_node_backend():
    if not NODE_BACKEND_DIR.exists():
        return False

    npm_exe = shutil.which("npm")
    node_exe = shutil.which("node")

    try:
        if npm_exe:
            subprocess.Popen(
                [npm_exe, "start"],
                cwd=str(NODE_BACKEND_DIR),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                shell=False,
            )
            return True

        if node_exe:
            subprocess.Popen(
                [node_exe, "server.js"],
                cwd=str(NODE_BACKEND_DIR),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                shell=False,
            )
            return True
    except Exception:
        return False

    return False


def _ensure_monitor_backend_running():
    if _node_backend_is_healthy():
        return True

    configured_url = _get_node_base_url()
    if _is_render_environment() or not _is_local_node_url(configured_url):
        return False

    if st.session_state.get("monitor_backend_bootstrap_attempted"):
        return False

    st.session_state.monitor_backend_bootstrap_attempted = True
    if not _start_local_node_backend():
        return False

    for _ in range(10):
        if _node_backend_is_healthy():
            return True
        time.sleep(0.5)

    return False


def _node_request(path, payload=None, method="GET"):
    base_url = _get_node_base_url().rstrip("/")
    full_url = f"{base_url}{path}"
    data = None
    headers = {}

    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"

    req = request.Request(full_url, data=data, headers=headers, method=method)
    try:
        with request.urlopen(req, timeout=5) as resp:
            body = resp.read().decode("utf-8", errors="ignore")
            return True, json.loads(body) if body else {}
    except error.HTTPError as exc:
        try:
            detail = exc.read().decode("utf-8", errors="ignore")
            return False, json.loads(detail) if detail else {"message": str(exc)}
        except Exception:
            return False, {"message": str(exc)}
    except Exception as exc:
        return False, {"message": str(exc)}


def _create_monitor_session(student, subject):
    session_id = st.session_state.get("monitor_session_id")
    if not session_id:
        session_id = uuid4().hex
        st.session_state.monitor_session_id = session_id

    st.session_state.monitor_subject = subject
    _node_request(
        "/monitor-reset",
        {
            "session_id": session_id,
            "student_name": student.get("name", "Student"),
            "subject": subject,
            "parent_email": student.get("parent_email", ""),
        },
        method="POST",
    )
    return session_id


def _load_monitoring_script(session_id, student, subject):
    if not MONITORING_JS_PATH.exists():
        return ""

    script = MONITORING_JS_PATH.read_text(encoding="utf-8")
    return (
        script.replace("__SESSION_ID__", session_id)
        .replace("__NODE_URL__", _get_node_base_url())
        .replace("__STUDENT_NAME__", student.get("name", "Student"))
        .replace("__SUBJECT__", subject)
        .replace("__PARENT_EMAIL__", student.get("parent_email", ""))
    )


def _render_monitoring_tracker(session_id, student, subject):
    script = _load_monitoring_script(session_id, student, subject)
    if script:
        components.html(f"<script>{script}</script>", height=0)


def _get_monitor_state(session_id):
    ok, payload = _node_request(f"/monitor-state?session_id={parse.quote(session_id)}")
    if ok:
        return payload.get("state", {})
    return {}


def _calculate_engagement(active_time_seconds, total_time_seconds, violations):
    active_ratio = 0.0
    if total_time_seconds > 0:
        active_ratio = max(0.0, min(1.0, float(active_time_seconds) / float(total_time_seconds)))
    engagement = active_ratio - (float(violations) * 0.2)
    return round(max(-1.0, engagement), 4)


def _engagement_band(engagement_score):
    if engagement_score >= 0.7:
        return "High Engagement"
    if engagement_score >= 0.4:
        return "Moderate Engagement"
    return "Low Engagement"


def _fmt_hhmmss(total_seconds):
    total_seconds = int(max(0, total_seconds))
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    seconds = total_seconds % 60
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def _fmt_ampm(time_value):
    if not time_value:
        return ""
    try:
        dt = datetime.strptime(time_value, "%H:%M")
        return dt.strftime("%I:%M %p")
    except ValueError:
        return str(time_value)


def _slot_duration_seconds(row):
    slot_start = _parse_schedule_dt(row.get("date", ""), row.get("start_time", ""))
    slot_end = _parse_schedule_dt(row.get("date", ""), row.get("end_time", ""))
    if slot_start and slot_end and slot_end <= slot_start:
        slot_end = slot_end + timedelta(days=1)
    if slot_start and slot_end:
        return max(0, int((slot_end - slot_start).total_seconds()))
    return 0


def _evaluate_slot(active_time, total_time, violations):
    total = max(1, int(total_time))
    active = max(0, int(active_time))
    violation_count = max(0, int(violations))
    status = "Completed" if (active >= int(0.7 * total) and violation_count < 3) else "Not Completed"
    engagement = _calculate_engagement(active, total, violation_count)
    return status, engagement


def _compute_overall_slot_status(rows):
    study_rows = [
        row for row in rows if (row.get("subject") or "").strip().lower() != "break"
    ]
    total_slots = len(study_rows)
    completed_slots = sum(1 for row in study_rows if (row.get("status") or "") == "Completed")
    done_states = {"Completed", "Not Completed"}
    all_finished = all((row.get("status") or "") in done_states for row in study_rows) if study_rows else False
    overall_final = "Completed" if total_slots > 0 and completed_slots >= int((0.8 * total_slots) + 0.9999) else "Not Completed"

    total_active = sum(int(row.get("active_time", 0) or 0) for row in study_rows)
    total_violations = sum(int(row.get("violations", 0) or 0) for row in study_rows)
    subjects = list(dict.fromkeys([row.get("subject", "General") for row in study_rows]))

    return {
        "total_slots": total_slots,
        "completed_slots": completed_slots,
        "all_finished": all_finished,
        "overall_final": overall_final,
        "total_active": total_active,
        "total_violations": total_violations,
        "subjects": subjects,
    }


def _send_parent_alert(student, overall, selected_task, confidence, engagement_score):
    subjects_text = ", ".join(overall["subjects"]) if overall["subjects"] else "General"
    report_path = generate_report(
        student.get("name", "Student"),
        student.get("parent_email", ""),
        subjects_text,
        "Study Verification Summary",
        overall["completed_slots"],
        "Not Completed",
        "Not Completed",
        student_id=student.get("id"),
    )

    message = (
        f"Hello Parent,\n\n"
        f"Student Name: {student.get('name', 'Student')}\n"
        f"Subject(s): {subjects_text}\n"
        f"Total Slots: {overall['total_slots']}\n"
        f"Completed Slots: {overall['completed_slots']}\n"
        f"Active Time: {_fmt_hhmmss(overall['total_active'])}\n"
        f"Violations: {overall['total_violations']}\n"
        f"Final Status: Not Completed\n\n"
        f"Study session did not pass final evaluation."
    )

    sent, msg = send_email_with_attachment(
        student.get("parent_email", ""),
        "MentorixAI - Study Verification Alert",
        message,
        report_path,
    )
    if sent:
        return True, "Parent alert email sent"

    return False, msg


def _style_status_table(df):
    def row_style(row):
        styles = ["" for _ in row.index]
        if "Status" in row.index:
            if row["Status"] == "Completed":
                styles[list(row.index).index("Status")] = "background-color: #1f6f43; color: white;"
            elif row["Status"] == "Not Completed":
                styles[list(row.index).index("Status")] = "background-color: #8b1e2d; color: white;"
        if "Final" in row.index:
            if row["Final"] == "Completed":
                styles[list(row.index).index("Final")] = "background-color: #1f6f43; color: white;"
            elif row["Final"] == "Not Completed":
                styles[list(row.index).index("Final")] = "background-color: #8b1e2d; color: white;"
        return styles

    return df.style.apply(row_style, axis=1)


def _slot_runtime_duration_seconds(row, test_mode):
    if test_mode:
        return 5 if (row.get("subject") or "").strip().lower() == "break" else 30
    return _slot_duration_seconds(row)


def _build_slot_timeline(rows, test_mode):
    timeline = []
    cursor = 0
    for row in rows:
        duration = _slot_runtime_duration_seconds(row, test_mode)
        timeline.append(
            {
                "row": row,
                "duration": duration,
                "start": cursor,
                "end": cursor + duration,
                "is_break": (row.get("subject") or "").strip().lower() == "break",
            }
        )
        cursor += duration
    return timeline


def _finalize_slot_status(slot_metrics):
    if not slot_metrics.get("started"):
        return "Not Completed"
    if int(slot_metrics.get("total_time", 0)) <= 0 or int(slot_metrics.get("active_time", 0)) <= 0:
        return "Not Completed"
    status, _eng = _evaluate_slot(
        int(slot_metrics.get("active_time", 0)),
        int(slot_metrics.get("total_time", 0)),
        int(slot_metrics.get("violations", 0)),
    )
    return status


def _parse_schedule_dt(date_str, time_str):
    if not date_str or not time_str:
        return None
    try:
        return datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
    except ValueError:
        return None


def _strict_study_verification(task_row, total_time, active_time, quiz_attempted, score_out_of_10, violations):
    schedule_dt = _parse_schedule_dt(task_row.get("date", ""), task_row.get("start_time", ""))
    actual_login_raw = (task_row.get("actual_login_time") or "").strip()
    actual_login_dt = None
    if actual_login_raw:
        try:
            actual_login_dt = datetime.fromisoformat(actual_login_raw)
        except ValueError:
            actual_login_dt = None

    login_on_time = False
    if schedule_dt and actual_login_dt:
        login_on_time = actual_login_dt <= (schedule_dt + timedelta(seconds=MISSED_WINDOW_SECONDS))

    active_ratio_ok = (float(active_time) / float(total_time)) >= 0.7 if total_time > 0 else False
    checks = {
        "login_on_time": login_on_time,
        "active_ratio_ok": active_ratio_ok,
        "quiz_attempted": int(quiz_attempted) == 1,
        "score_ok": float(score_out_of_10) >= 6.0,
        "violation_ok": int(violations) < 3,
    }
    final_status = "Studied" if all(checks.values()) else "Not Studied"
    return final_status, checks


def _maybe_mark_missed_sessions(student):
    # Premature slot evaluation is disabled.
    # Slots remain pending until an actual tracked session runs.
    _ = student
    return False


def _render_profile_header(student):
    c1, c2 = st.columns([1, 4])
    with c1:
        photo_path = _resolve_photo_path(student.get("profile_photo", ""))
        if photo_path:
            st.image(str(photo_path), width=150)
        else:
            st.markdown(
                """
                <div style="width:150px;height:150px;border-radius:50%;background:#23344d;display:flex;align-items:center;justify-content:center;font-size:48px;">
                    👤
                </div>
                """,
                unsafe_allow_html=True,
            )
    with c2:
        st.write(f"Welcome, {student.get('name', 'Student')}")


def _check_inactivity(student):
    now = time.time()
    last = st.session_state.get("last_active_ts", now)
    inactive_for = now - last

    if inactive_for > INACTIVITY_SECONDS:
        st.warning(
            "Inactivity detected. Pending tasks are marked as failed for monitoring simulation."
        )
        failed_count = mark_pending_tasks_failed(student["id"])
        if failed_count > 0:
            send_parent_alert_email(
                student["parent_email"],
                student["name"],
                "Schedule",
                "Task not completed",
                None,
            )


def _render_profile(user):
    student = get_student_by_user_id(user["id"])

    if student:
        _render_profile_header(student)
        return student

    parent_usernames = get_parent_usernames()
    if parent_usernames:
        st.caption("Registered parent usernames: " + ", ".join(parent_usernames))

    with st.form("profile_form"):
        default_name = student["name"] if student else ""
        default_dob = student.get("dob") if student else ""
        default_age = int(student.get("age", 15) or 15) if student else 15
        default_phone = student.get("phone", "") if student else ""
        default_parent_name = student.get("parent_name", "") if student else ""
        default_parent = student["parent_email"] if student else ""
        default_parent_phone = student.get("parent_phone", "") if student else ""
        name = st.text_input("Student Name", value=default_name)
        dob = st.text_input("Date of Birth (YYYY-MM-DD)", value=str(default_dob or ""))
        age = st.number_input("Age", min_value=5, max_value=100, value=default_age, step=1)
        phone = st.text_input("Phone Number", value=default_phone)
        parent_name = st.text_input("Parent Name", value=default_parent_name)
        parent_email = st.text_input(
            "Parent Username/Email (must match parent login username)",
            value=default_parent,
        )
        parent_phone = st.text_input("Parent Phone Number", value=default_parent_phone)
        profile_photo = st.file_uploader(
            "Profile Photo",
            type=["png", "jpg", "jpeg", "webp"],
            key="student_profile_update",
        )
        subject_text = st.text_area("Subjects (comma separated)")
        submitted = st.form_submit_button("Save / Edit Profile")

    if submitted:
        if not name.strip() or not parent_email.strip():
            st.error("Name and parent email are required")
        else:
            saved_photo = _save_profile_photo(profile_photo)
            student_id = add_student_profile(
                user["id"],
                name,
                parent_email,
                dob=dob,
                age=age,
                phone=phone,
                parent_name=parent_name,
                parent_phone=parent_phone,
                profile_photo=saved_photo,
            )
            subjects = [s.strip() for s in subject_text.split(",") if s.strip()]
            for subject in subjects:
                add_subject(student_id, subject)
            st.success("Profile saved")
            _touch_activity()
            st.rerun()

    return get_student_by_user_id(user["id"])


def _render_notes_upload(student):
    st.subheader("📤 Upload Notes")
    subjects = get_subjects(student["id"])
    selected_subject = st.selectbox(
        "Select Subject for Note Storage",
        subjects if subjects else ["General"],
        key="notes_subject",
    )
    uploaded_file = st.file_uploader("Upload PDF or TXT notes", type=["pdf", "txt"])

    if uploaded_file is not None and st.button("Store Uploaded Notes"):
        text = extract_text_from_upload(uploaded_file)
        if not text.strip():
            st.error("Could not extract content from file")
            return []
        add_note(student["id"], selected_subject, text)
        st.success("Notes stored in database")
        _touch_activity()

    notes_rows = get_notes(student["id"])
    if notes_rows:
        with st.expander("View Stored Notes"):
            for row in notes_rows[:10]:
                st.markdown(f"**{row['subject']}**")
                st.write(row["content"][:500] + ("..." if len(row["content"]) > 500 else ""))
    return notes_rows


def _render_ai_notes_generator(notes_rows):
    st.subheader("🤖 AI Notes Generator")
    note_subjects = []
    for row in notes_rows:
        subject_name = str(row.get("subject", "")).strip()
        if subject_name and subject_name not in note_subjects:
            note_subjects.append(subject_name)

    selected_subject = st.selectbox(
        "Select Subject for Simplified Notes",
        note_subjects if note_subjects else ["General"],
        key="ai_notes_subject",
    )

    selected_rows = [
        row for row in notes_rows if str(row.get("subject", "")).strip().lower() == selected_subject.lower()
    ]
    combined_text = "\n".join([row["content"] for row in selected_rows[:8]])
    topics = extract_topics_from_text(combined_text)

    if st.button("Generate Simplified Notes"):
        notes_map = generate_notes_for_topics(topics[:8], source_text=combined_text)
        if not notes_map:
            st.info("No topics found to generate notes")
        for topic, content in notes_map.items():
            with st.expander(topic):
                st.text(content)
        _touch_activity()
    return topics


def _render_quiz(student, notes_rows):
    st.subheader("❓ Quiz Generator")

    subjects = get_subjects(student["id"])
    subject = st.selectbox("Quiz Subject", subjects if subjects else ["General"], key="quiz_subject")

    subject_notes = [
        row for row in notes_rows if str(row.get("subject", "")).strip().lower() == subject.lower()
    ]
    source_text = "\n".join([row["content"] for row in subject_notes[:8]])
    quiz_topics = extract_topics_from_text(source_text)

    if not quiz_topics:
        st.warning("No clear topics found in notes for this subject. Upload richer notes or choose a different subject.")
        return

    if "active_quiz_set" not in st.session_state:
        st.session_state.active_quiz_set = None
    if "active_quiz_meta" not in st.session_state:
        st.session_state.active_quiz_meta = {}

    if st.button("Generate MCQ Quiz from Uploaded Notes"):
        grouped = generate_mcqs_by_topic(
            subject=subject,
            source_text=source_text,
            topics=quiz_topics,
            questions_per_topic=5,
        )
        flat_questions = select_quiz_questions(grouped, limit=5)
        st.session_state.active_quiz_set = flat_questions
        st.session_state.active_quiz_meta = grouped
        # Clear previous answers when a new quiz set is generated.
        for idx in range(300):
            st.session_state.pop(f"quiz_q_{idx}", None)
        _touch_activity()

    if st.session_state.active_quiz_set:
        grouped = st.session_state.active_quiz_meta or {}
        total_questions = len(st.session_state.active_quiz_set)

        st.caption("Five-question quiz generated from uploaded notes. Each question has 4 options and a clearly marked correct answer.")
        topic_names = [topic_block.get("topic", "") for topic_block in grouped.get("topics", []) if topic_block.get("topic")]
        if topic_names:
            st.markdown("**Topics covered:** " + ", ".join(topic_names[:6]) + ("..." if len(topic_names) > 6 else ""))

        with st.form("quiz_mcq_form"):
            for idx, question in enumerate(st.session_state.active_quiz_set):
                difficulty = question.get("difficulty", "Medium")
                question_type = question.get("question_type", "Application")
                st.markdown(f"**{idx + 1}. [{difficulty}] [{question_type}] {question['question']}**")
                st.radio(
                    "Choose one option",
                    question["options"],
                    key=f"quiz_q_{idx}",
                    index=None,
                )

            submitted = st.form_submit_button("Submit Quiz")

        if submitted:
            unanswered = [
                idx + 1 for idx in range(total_questions) if st.session_state.get(f"quiz_q_{idx}") is None
            ]
            if unanswered:
                st.error("Please answer all generated questions before submitting.")
                return

            correct_count = 0
            for idx, question in enumerate(st.session_state.active_quiz_set):
                selected = st.session_state.get(f"quiz_q_{idx}")
                if selected == question["correct_answer"]:
                    correct_count += 1

            score = int(round((correct_count / max(1, total_questions)) * 100))
            completed = score >= 60
            add_test_result(student["id"], subject, score, completed)
            st.success(f"Submitted. Score: {correct_count}/{total_questions} ({score}%)")
            _touch_activity()

            task_status = "Completed" if completed else "Not Completed"
            quiz_topics = [q["topic"] for q in st.session_state.active_quiz_set]
            unique_topics = list(dict.fromkeys(quiz_topics))
            quiz_topic = ", ".join(unique_topics[:3])
            if len(unique_topics) > 3:
                quiz_topic += "..."
            prediction = "Completed" if completed else "Not Completed"

            try:
                report_path = generate_report(
                    student["name"],
                    student["parent_email"],
                    subject,
                    quiz_topic,
                    score,
                    task_status,
                    prediction,
                    student_id=student["id"],
                )
                st.info("PDF report generated and saved locally")

                sent, email_msg = send_email_with_attachment(
                    student["parent_email"],
                    "MentorixAI - Student Performance Report",
                    (
                        f"Hello Parent,\n\nQuiz submitted by {student['name']}.\n"
                        f"Subject: {subject}\nTopic(s): {quiz_topic}\n"
                        f"Score: {correct_count}/{total_questions} ({score}%)\nTask Status: {task_status}\n"
                        "Please find the attached student report."
                    ),
                    report_path,
                )
                if sent:
                    st.success("PDF report emailed to parent")
                else:
                    st.warning(f"Report email not sent: {email_msg}")
            except Exception as exc:
                st.error(f"Could not generate PDF report: {exc}")


def _math_topics_by_grade(grade):
    if grade <= 2:
        return ["Addition", "Subtraction", "Counting", "Shapes"]
    if grade <= 4:
        return ["Multiplication", "Division", "Fractions", "Word Problems"]
    if grade <= 6:
        return ["Decimals", "Factors", "Area and Perimeter", "Percentages"]
    if grade <= 8:
        return ["Algebra", "Linear Equations", "Ratio and Proportion", "Geometry"]
    return ["Quadratic Expressions", "Polynomials", "Trigonometry Basics", "Statistics"]


def _generate_personalized_content(grade, subject):
    subject_clean = str(subject or "").strip()
    subject_lower = subject_clean.lower()

    if subject_lower == "math":
        topics = _math_topics_by_grade(int(grade))
        questions = [
            f"Q1: Solve: {grade * 2} + {grade + 3} = ?",
            f"Q2: Find the difference: {grade * 8} - {grade + 7} = ?",
            f"Q3: Multiply: {grade + 2} × {grade + 1}",
            f"Q4: Divide: {(grade + 4) * 6} ÷ 6",
            f"Q5: {topics[0]} practice: Write one real-life example for this topic.",
            f"Q6: {topics[1]}: Solve a simple problem and show steps.",
            f"Q7: {topics[2]}: Solve one medium-level question from your textbook.",
            f"Q8: {topics[3]}: Explain the method in 2 lines.",
            f"Q9: Challenge: Create and solve one word problem using {topics[0]}.",
            f"Q10: Challenge: Combine {topics[1]} and {topics[2]} in one problem.",
        ]
        answers = [
            f"A1: {grade * 2 + grade + 3}",
            f"A2: {grade * 8 - (grade + 7)}",
            f"A3: {(grade + 2) * (grade + 1)}",
            f"A4: {grade + 4}",
            "A5-A10: Teacher-reviewed (open-ended/subjective practice).",
        ]
        return "\n".join(questions + ["", "Answers:"] + answers)

    if subject_lower == "biology":
        items = [
            (
                "Question 1:",
                "Instructions: Draw and label the human heart.",
                "Expected Answer: Right atrium, left atrium, right ventricle, left ventricle, aorta, pulmonary artery.",
            ),
            (
                "Question 2:",
                "Instructions: Draw and label a plant cell.",
                "Expected Answer: Cell wall, cell membrane, nucleus, chloroplast, vacuole, cytoplasm.",
            ),
            (
                "Question 3:",
                "Instructions: Sketch the digestive system and label major organs.",
                "Expected Answer: Mouth, esophagus, stomach, small intestine, large intestine, liver, pancreas.",
            ),
            (
                "Question 4:",
                "Instructions: Draw the structure of a neuron and label parts.",
                "Expected Answer: Dendrites, cell body, axon, myelin sheath, axon terminal.",
            ),
            (
                "Question 5:",
                "Instructions: Draw and label the stages of photosynthesis flow (diagrammatic).",
                "Expected Answer: Sunlight + CO2 + water -> glucose + oxygen (with chloroplast role).",
            ),
        ]
        lines = []
        for q, instr, exp in items:
            lines.extend([q, instr, exp, ""])
        return "\n".join(lines).strip()

    qa_lines = []
    for i in range(1, 11):
        if i in {1, 4, 7, 10}:
            qa_lines.extend(
                [
                    f"Q{i}: (MCQ) Which statement best explains a key concept in {subject_clean} for Grade {grade}?",
                    "A) Option 1  B) Option 2  C) Option 3  D) Option 4",
                    "Answer: B",
                    "",
                ]
            )
        elif i in {2, 5, 8}:
            qa_lines.extend(
                [
                    f"Q{i}: (Short Answer) Explain one important idea from {subject_clean} in 2-3 lines.",
                    f"Answer: A clear, grade-{grade} appropriate explanation with one example.",
                    "",
                ]
            )
        else:
            qa_lines.extend(
                [
                    f"Q{i}: (Fill in the blanks) In {subject_clean}, ______ helps us understand ______.",
                    f"Answer: Key term, related concept (grade {grade} level).",
                    "",
                ]
            )

    return "\n".join(qa_lines).strip()


def _render_grade_content_feature(student):
    st.subheader("🎓 Grade-Wise Learning Content")
    st.caption("Generate personalized learning content for all grades (1-10) based on subject type.")

    subjects = get_subjects(student["id"])
    grade = st.selectbox("Select Grade", list(range(1, 11)), key="content_grade")
    subject = st.selectbox(
        "Select Subject",
        subjects if subjects else ["Math", "Biology", "Science", "History", "English"],
        key="content_subject",
    )

    if "generated_learning_content" not in st.session_state:
        st.session_state.generated_learning_content = ""

    if st.button("Generate Content", use_container_width=True):
        st.session_state.generated_learning_content = _generate_personalized_content(grade, subject)

    if st.session_state.generated_learning_content:
        st.text_area(
            "Personalized Content",
            value=st.session_state.generated_learning_content,
            height=520,
            key="content_output",
        )


def _render_schedule(student):
    st.subheader("📅 Intelligent Timetable Generator")
    subjects = get_subjects(student["id"])
    if not subjects:
        subjects = ["Math", "Science", "English"]

    st.caption("Choose study duration, AM/PM start time, and subject difficulty to generate 30-minute study slots with 5-minute breaks.")
    selected_subjects = st.multiselect(
        "Subjects",
        options=subjects,
        default=subjects[: min(3, len(subjects))],
        key="timetable_subjects",
    )

    difficulty_map = {}
    for subject in selected_subjects:
        difficulty_map[subject] = st.radio(
            f"Difficulty - {subject}",
            ["Easy", "Medium", "Hard"],
            horizontal=True,
            key=f"difficulty_{subject}",
        )

    col1, col2 = st.columns(2)
    with col1:
        duration_minutes = st.selectbox(
            "Study Duration",
            options=list(range(5, 301, 5)),
            index=(120 // 5) - 1,
            key="timetable_duration_minutes",
            format_func=lambda mins: (
                f"{mins} mins"
                if mins < 60
                else (f"{mins // 60} hour" if mins == 60 else f"{mins // 60} hours")
                if mins % 60 == 0
                else f"{mins // 60}h {mins % 60}m"
            ),
        )
    with col2:
        time_options = [f"{hour:02d}:{minute:02d}" for hour in range(24) for minute in range(0, 60, 5)]
        start_time_24 = st.selectbox(
            "Start Time (AM/PM)",
            options=time_options,
            index=time_options.index("09:00") if "09:00" in time_options else 0,
            key="timetable_start_ampm",
            format_func=lambda value: datetime.strptime(value, "%H:%M").strftime("%I:%M %p"),
        )

    total_minutes = int(duration_minutes)
    total_study_slots = max(1, total_minutes // 30)
    total_break_slots = max(0, total_study_slots - 1)
    st.write(
        f"Total minutes: {total_minutes} | Study slots: {total_study_slots} x 30m | Breaks: {total_break_slots} x 5m"
    )

    if st.button("Generate AI Timetable", use_container_width=True):
        if not selected_subjects:
            st.error("Please select at least one subject.")
        else:
            subject_configs = [
                {"subject": sub, "difficulty": difficulty_map.get(sub, "Medium")}
                for sub in selected_subjects
            ]
            tasks = create_timetable_from_hours(
                subject_configs,
                start_time_24,
                float(duration_minutes) / 60.0,
            )
            replace_schedule(student["id"], tasks)
            st.success("Intelligent timetable generated and saved.")
            _touch_activity()
            st.rerun()

    changed = _maybe_mark_missed_sessions(student)
    if changed:
        st.info("One or more sessions were marked as missed after the 5-minute window.")

    rows = get_schedule(student["id"])
    if not rows:
        st.info("No timetable yet. Generate your daily timetable above.")
        return

    now = datetime.now()
    for row in rows:
        if (row.get("subject") or "").strip().lower() == "break":
            continue
        status = (row.get("status") or "pending").lower()
        if status != "pending":
            continue
        scheduled_dt = _parse_schedule_dt(row.get("date", ""), row.get("start_time", ""))
        if not scheduled_dt:
            continue
        if scheduled_dt <= now <= (scheduled_dt + timedelta(seconds=MISSED_WINDOW_SECONDS)):
            st.warning(
                f"Your study session is starting: {row.get('subject', 'General')} ({row.get('start_time', '')}-{row.get('end_time', '')})."
            )

    display_rows = []
    total_study_seconds = 0
    for row in rows:
        is_break = (row.get("subject") or "").strip().lower() == "break"
        slot_seconds = _slot_duration_seconds(row)
        if not is_break:
            total_study_seconds += max(0, slot_seconds)

        display_rows.append(
            {
                "Slot ID": row.get("id"),
                "Slot": "Break" if is_break else row.get("subject", "General"),
                "Scheduled": f"{_fmt_ampm(row.get('start_time', ''))} - {_fmt_ampm(row.get('end_time', ''))}",
                "Type": "Break" if is_break else "Study",
                "Status": row.get("status", "pending") if not is_break else "-",
                "Final": row.get("final_status", "Pending"),
                "Duration": _fmt_hhmmss(slot_seconds),
                "Active/Total": f"{_fmt_hhmmss(int(row.get('active_time', 0)))} / {_fmt_hhmmss(int(row.get('total_time', 0)))}",
                "Violations": int(row.get("violations", 0)),
                "Engagement": float(row.get("engagement_score", 0.0)),
            }
        )
    display_df = pd.DataFrame(display_rows)
    st.dataframe(_style_status_table(display_df), use_container_width=True)

    overall = _compute_overall_slot_status(rows)
    final_label = "Completed" if overall["overall_final"] == "Completed" else "Not Completed"
    st.write(f"Total study duration: {_fmt_hhmmss(total_study_seconds)}")
    st.write(f"Completed slots: {overall['completed_slots']} / {overall['total_slots']}")
    st.write(f"Final result: {final_label}")


def _render_ml_prediction(student):
    st.subheader("⚡ Study Verification Monitoring")
    st.caption("Real-time slot tracking with delayed evaluation (pending -> completed/not completed)")

    _ensure_monitor_backend_running()

    if "monitor_auto_refresh" not in st.session_state:
        st.session_state.monitor_auto_refresh = True
    if "monitor_session_id" not in st.session_state:
        st.session_state.monitor_session_id = None
    if "session_flow_state" not in st.session_state:
        st.session_state.session_flow_state = "not_started"
    if "session_started_at" not in st.session_state:
        st.session_state.session_started_at = 0.0
    if "slot_metrics" not in st.session_state:
        st.session_state.slot_metrics = {}
    if "monitor_prev_totals" not in st.session_state:
        st.session_state.monitor_prev_totals = {"total": 0, "active": 0, "violations": 0}
    if "monitor_email_sent" not in st.session_state:
        st.session_state.monitor_email_sent = False
    if "test_mode_slots" not in st.session_state:
        st.session_state.test_mode_slots = False
    if "end_requested" not in st.session_state:
        st.session_state.end_requested = False
    if "local_monitor_total" not in st.session_state:
        st.session_state.local_monitor_total = 0
    if "local_monitor_active" not in st.session_state:
        st.session_state.local_monitor_active = 0
    if "local_monitor_last_tick" not in st.session_state:
        st.session_state.local_monitor_last_tick = None
    if "monitor_backend_offline" not in st.session_state:
        st.session_state.monitor_backend_offline = False

    schedule_rows = get_schedule(student["id"])
    if not schedule_rows:
        st.info("Generate timetable first in Study Schedule.")
        return

    session_state = st.session_state.session_flow_state
    st.write(f"Session state: {session_state}")
    st.toggle("Test mode (30 min -> 30 sec, 5 min -> 5 sec)", key="test_mode_slots")

    rows_sorted = sorted(schedule_rows, key=lambda row: (row.get("date", ""), row.get("start_time", ""), row.get("id", 0)))
    timeline = _build_slot_timeline(rows_sorted, bool(st.session_state.test_mode_slots))
    total_timeline_seconds = timeline[-1]["end"] if timeline else 0

    # Initialize slot metrics store from current rows.
    for row in rows_sorted:
        row_id = int(row["id"])
        if row_id not in st.session_state.slot_metrics:
            st.session_state.slot_metrics[row_id] = {
                "active_time": int(row.get("active_time", 0) or 0),
                "total_time": int(row.get("total_time", 0) or 0),
                "violations": int(row.get("violations", 0) or 0),
                "status": row.get("status", "pending") if (row.get("subject") or "").strip().lower() != "break" else "-",
                "started": False,
            }

    c1, c2 = st.columns(2)
    with c1:
        if st.button("Start Study", use_container_width=True, disabled=session_state == "running"):
            st.session_state.session_flow_state = "running"
            st.session_state.session_started_at = time.time()
            st.session_state.monitor_prev_totals = {"total": 0, "active": 0, "violations": 0}
            st.session_state.monitor_email_sent = False
            st.session_state.end_requested = False
            st.session_state.monitor_auto_refresh = True
            st.session_state.local_monitor_total = 0
            st.session_state.local_monitor_active = 0
            st.session_state.local_monitor_last_tick = time.time()
            st.session_state.monitor_backend_offline = False

            first_subject = "General"
            for row in rows_sorted:
                if (row.get("subject") or "").strip().lower() != "break":
                    first_subject = row.get("subject", "General")
                    break
            st.session_state.monitor_session_id = _create_monitor_session(student, first_subject)

            # Fresh start: clear per-slot runtime metrics so previous run values do not leak.
            st.session_state.slot_metrics = {}

            for row in rows_sorted:
                if (row.get("subject") or "").strip().lower() == "break":
                    continue
                update_schedule_task_metrics(row["id"], status="pending", final_status="Pending")

            _touch_activity()
            st.rerun()

    with c2:
        if st.button("End Study", use_container_width=True, disabled=session_state != "running"):
            # Force one last sync from monitor data before final evaluation.
            st.session_state.end_requested = True

    if st.session_state.session_flow_state == "running" and st.session_state.monitor_session_id:
        _render_monitoring_tracker(st.session_state.monitor_session_id, student, "Timetable Session")

        monitor_state = _get_monitor_state(st.session_state.monitor_session_id)
        if monitor_state:
            cur_total = int(monitor_state.get("total_time", 0))
            cur_active = int(monitor_state.get("active_time", 0))
            cur_violations = int(monitor_state.get("violations", 0))
            last_event = str(monitor_state.get("last_event", ""))
            st.session_state.monitor_backend_offline = False
            st.session_state.local_monitor_total = cur_total
            st.session_state.local_monitor_active = cur_active
            st.session_state.local_monitor_last_tick = time.time()
        else:
            now_tick = time.time()
            last_tick = st.session_state.local_monitor_last_tick or now_tick
            delta = max(0, int(now_tick - last_tick))
            st.session_state.local_monitor_last_tick = now_tick
            st.session_state.local_monitor_total += delta
            st.session_state.local_monitor_active += delta
            cur_total = int(st.session_state.local_monitor_total)
            cur_active = int(st.session_state.local_monitor_active)
            cur_violations = int(st.session_state.monitor_prev_totals.get("violations", 0))
            last_event = "local_fallback"
            st.session_state.monitor_backend_offline = True
            st.warning("Live monitor backend is offline. Using local timer fallback for active/total time.")

        prev = st.session_state.monitor_prev_totals
        delta_total = max(0, cur_total - int(prev.get("total", 0)))
        delta_active = max(0, cur_active - int(prev.get("active", 0)))
        delta_viol = max(0, cur_violations - int(prev.get("violations", 0)))
        st.session_state.monitor_prev_totals = {
            "total": cur_total,
            "active": cur_active,
            "violations": cur_violations,
        }

        elapsed = max(0, int(time.time() - st.session_state.session_started_at))
        remaining = max(0, total_timeline_seconds - elapsed)
        st.info(f"Session elapsed: {_fmt_hhmmss(elapsed)} | Remaining: {_fmt_hhmmss(remaining)}")
        current_slot = None
        for slot in timeline:
            if slot["start"] <= elapsed < slot["end"]:
                current_slot = slot
                break

        slot_for_update = current_slot
        if slot_for_update is None and timeline:
            # If End Study is clicked at/after boundary, attribute the final delta
            # to the last elapsed slot so we don't lose active-time updates.
            past_slots = [slot for slot in timeline if slot["start"] < elapsed]
            if past_slots:
                slot_for_update = past_slots[-1]

        if current_slot:
            slot_label = "Break" if current_slot["is_break"] else current_slot["row"].get("subject", "Study")
            slot_remaining = max(0, current_slot["end"] - elapsed)
            st.write(f"Current slot: {slot_label} | Slot remaining: {_fmt_hhmmss(slot_remaining)}")

        if slot_for_update:
            row = slot_for_update["row"]
            row_id = int(row["id"])
            metrics = st.session_state.slot_metrics[row_id]
            metrics["started"] = True
            # Total time is deterministic elapsed within slot.
            metrics["total_time"] = min(slot_for_update["duration"], max(0, elapsed - slot_for_update["start"]))
            if not slot_for_update["is_break"]:
                metrics["active_time"] += delta_active
                metrics["violations"] += delta_viol

        if slot_for_update:
            slot_metrics = st.session_state.slot_metrics[int(slot_for_update["row"]["id"])]
            if not slot_for_update["is_break"]:
                required_active = max(1, int(0.7 * int(slot_for_update["duration"])))
                progress_ratio = min(1.0, float(slot_metrics["active_time"]) / float(required_active))
                st.progress(progress_ratio, text=(
                    f"Slot completion progress: {int(progress_ratio * 100)}% "
                    f"(active {int(slot_metrics['active_time'])}s / required {required_active}s)"
                ))
                c_v1, c_v2 = st.columns(2)
                c_v1.metric("Current Slot Violations", int(slot_metrics["violations"]))
                c_v2.metric("Session Violations", int(cur_violations))
            else:
                st.info("Break slot active. Study progress pauses during break.")

        if delta_viol > 0:
            st.error("Tab switch/minimize detected. Violation count increased.")
        if last_event in {"tab_switch", "tab_switch_visibility", "tab_switch_poll", "tab_switch_iframe_doc", "tab_switch_parent_doc"}:
            st.warning("⚠️ Do not switch tabs during study session")

        # Evaluate only finished study slots, and only after they actually started with non-zero data.
        for slot in timeline:
            if slot["is_break"] or elapsed < slot["end"]:
                continue
            row = slot["row"]
            row_id = int(row["id"])
            metrics = st.session_state.slot_metrics[row_id]
            if metrics.get("status") in {"Completed", "Not Completed"}:
                continue

            metrics["total_time"] = slot["duration"]
            if metrics.get("started") and metrics["total_time"] > 0 and metrics["active_time"] > 0:
                metrics["status"] = _finalize_slot_status(metrics)

        # Persist live row data to DB.
        for slot in timeline:
            row = slot["row"]
            row_id = int(row["id"])
            metrics = st.session_state.slot_metrics[row_id]
            if slot["is_break"]:
                update_schedule_task_metrics(
                    row_id,
                    total_time=int(metrics["total_time"]),
                    active_time=0,
                    violations=0,
                    engagement_score=0.0,
                )
            else:
                engagement = _calculate_engagement(
                    int(metrics["active_time"]),
                    max(1, int(metrics["total_time"])),
                    int(metrics["violations"]),
                )
                update_schedule_task_metrics(
                    row_id,
                    total_time=int(metrics["total_time"]),
                    active_time=int(metrics["active_time"]),
                    violations=int(metrics["violations"]),
                    engagement_score=engagement,
                    status=metrics.get("status", "pending"),
                )

        if elapsed >= total_timeline_seconds and total_timeline_seconds > 0:
            st.session_state.session_flow_state = "completed"

        if st.session_state.end_requested:
            st.session_state.end_requested = False
            st.session_state.session_flow_state = "completed"

    # Finalize evaluation only when session state is completed.
    if st.session_state.session_flow_state == "completed":
        for slot in timeline:
            if slot["is_break"]:
                continue
            row = slot["row"]
            row_id = int(row["id"])
            metrics = st.session_state.slot_metrics[row_id]
            if metrics.get("status") in {"Completed", "Not Completed"}:
                continue

            if metrics.get("started") and metrics["total_time"] > 0 and metrics["active_time"] > 0:
                metrics["status"] = _finalize_slot_status(metrics)
            else:
                metrics["status"] = "Not Completed"

            engagement = _calculate_engagement(
                int(metrics["active_time"]),
                max(1, int(metrics["total_time"])),
                int(metrics["violations"]),
            )
            update_schedule_task_metrics(
                row_id,
                total_time=int(metrics["total_time"]),
                active_time=int(metrics["active_time"]),
                violations=int(metrics["violations"]),
                engagement_score=engagement,
                status=metrics["status"],
            )

        fresh_rows = get_schedule(student["id"])
        overall = _compute_overall_slot_status(fresh_rows)
        final_all = overall["overall_final"]
        for row in fresh_rows:
            if (row.get("subject") or "").strip().lower() == "break":
                continue
            update_schedule_task_metrics(row["id"], final_status=final_all)

        if final_all == "Not Completed" and not st.session_state.monitor_email_sent:
            sent, msg = _send_parent_alert(student, overall, fresh_rows[0] if fresh_rows else {}, 0.0, 0.0)
            st.session_state.monitor_email_sent = True
            if sent:
                st.warning(msg)
            else:
                st.error(f"Parent alert failed: {msg}")

    # Build dynamic table view from latest session metrics, preserving pending until slot finish.
    current_rows = get_schedule(student["id"])
    display_rows = []
    for row in sorted(current_rows, key=lambda r: (r.get("date", ""), r.get("start_time", ""), r.get("id", 0))):
        is_break = (row.get("subject") or "").strip().lower() == "break"
        row_id = int(row["id"])
        metrics = st.session_state.slot_metrics.get(
            row_id,
            {
                "active_time": int(row.get("active_time", 0) or 0),
                "total_time": int(row.get("total_time", 0) or 0),
                "violations": int(row.get("violations", 0) or 0),
                "status": row.get("status", "pending"),
            },
        )

        slot_status = "-" if is_break else metrics.get("status", row.get("status", "pending"))
        engagement = 0.0 if is_break else _calculate_engagement(
            int(metrics.get("active_time", 0)),
            max(1, int(metrics.get("total_time", 0))),
            int(metrics.get("violations", 0)),
        )

        display_rows.append(
            {
                "Slot ID": row.get("id"),
                "Slot": "Break" if is_break else row.get("subject", "General"),
                "Scheduled": f"{_fmt_ampm(row.get('start_time', ''))} - {_fmt_ampm(row.get('end_time', ''))}",
                "Type": "Break" if is_break else "Study",
                "Status": slot_status,
                "Final": row.get("final_status", "Pending"),
                "Duration": _fmt_hhmmss(_slot_runtime_duration_seconds(row, bool(st.session_state.test_mode_slots))),
                "Active/Total": f"{_fmt_hhmmss(int(metrics.get('active_time', 0)))} / {_fmt_hhmmss(int(metrics.get('total_time', 0)))}",
                "Violations": int(metrics.get("violations", 0)),
                "Engagement": round(float(engagement), 4),
            }
        )

    st.dataframe(_style_status_table(pd.DataFrame(display_rows)), use_container_width=True)

    overall_now = _compute_overall_slot_status(get_schedule(student["id"]))
    final_text = "Completed" if overall_now["overall_final"] == "Completed" else "Not Completed"
    st.write(f"Total study duration: {_fmt_hhmmss(sum(_slot_runtime_duration_seconds(row, bool(st.session_state.test_mode_slots)) for row in rows_sorted if (row.get('subject') or '').strip().lower() != 'break'))}")
    st.write(f"Completed slots: {overall_now['completed_slots']} / {overall_now['total_slots']}")
    st.write(f"Final result: {final_text}")

    col_refresh_1, col_refresh_2 = st.columns(2)
    with col_refresh_1:
        st.toggle("Auto refresh monitoring", key="monitor_auto_refresh")
    with col_refresh_2:
        if st.button("Refresh Monitoring Now", use_container_width=True):
            st.rerun()

    if st.session_state.session_flow_state == "running" and st.session_state.monitor_auto_refresh:
        st.caption(f"Auto-refreshing every {REFRESH_SECONDS} seconds")
        time.sleep(REFRESH_SECONDS)
        st.rerun()
    elif st.session_state.session_flow_state == "running":
        st.caption("Auto refresh is OFF. Turn it ON to see active time update live.")


def render_student_dashboard(user):
    st.header("Student Dashboard")
    if st.button("I am active"):
        _touch_activity()

    student = _render_profile(user)
    if not student:
        st.info("Please save profile to continue")
        return

    _check_inactivity(student)

    # Initialize session state for feature selection
    if "selected_feature" not in st.session_state:
        st.session_state.selected_feature = None

    st.markdown("---")

    # Show selected feature or profile
    if st.session_state.selected_feature is None:
        st.info("Select a feature above to get started")
    elif st.session_state.selected_feature == "upload":
        notes_rows = _render_notes_upload(student)
        if st.button("← Back to Features"):
            st.session_state.selected_feature = None
            st.rerun()
    elif st.session_state.selected_feature == "ai_notes":
        # Get notes for AI generator
        notes_rows = get_notes(student["id"])
        if notes_rows:
            topics = _render_ai_notes_generator(notes_rows)
        else:
            st.warning("Please upload notes first in the 'Upload Notes' section")
        if st.button("← Back to Features"):
            st.session_state.selected_feature = None
            st.rerun()
    elif st.session_state.selected_feature == "quiz":
        notes_rows = get_notes(student["id"])
        if notes_rows:
            _render_quiz(student, notes_rows)
        else:
            st.warning("Please upload notes first in the 'Upload Notes' section")
        if st.button("← Back to Features"):
            st.session_state.selected_feature = None
            st.rerun()
    elif st.session_state.selected_feature == "schedule":
        _render_schedule(student)
        if st.button("← Back to Features"):
            st.session_state.selected_feature = None
            st.rerun()
    elif st.session_state.selected_feature == "ml_prediction":
        _render_ml_prediction(student)
        if st.button("← Back to Features"):
            st.session_state.selected_feature = None
            st.rerun()
    elif st.session_state.selected_feature == "grade_content":
        # Keep backward compatibility if an old session still has this value.
        st.session_state.selected_feature = None
        st.rerun()

