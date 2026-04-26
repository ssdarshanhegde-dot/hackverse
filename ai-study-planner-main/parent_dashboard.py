import os
from pathlib import Path
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from database import (
    get_ml_predictions,
    get_parent_alerts,
    get_parent_by_user_id,
    get_schedule,
    get_students_by_parent,
    get_tests,
)
from report_generator import generate_report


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

        uploads_dir = Path(os.getenv("UPLOADS_DIR", "uploads"))
        uploads_candidate = uploads_dir / candidate.name
        if uploads_candidate.is_file():
            return uploads_candidate

    return None


def _style_dark_axes(fig, ax):
    fig.patch.set_facecolor("#1E1E1E")
    ax.set_facecolor("#1E1E1E")
    ax.tick_params(colors="#EAECEF")
    ax.xaxis.label.set_color("#EAECEF")
    ax.yaxis.label.set_color("#EAECEF")
    ax.title.set_color("#EAECEF")
    for spine in ax.spines.values():
        spine.set_color("#3A3F47")
    ax.grid(color="#2D333B", linestyle="--", linewidth=0.7, alpha=0.8)


def _render_student_overview(student):
    st.markdown(f"### Student: {student['name']}")
    st.write(f"Parent Email: {student['parent_email']}")


def _render_parent_profile_header(user):
    parent_profile = get_parent_by_user_id(user["id"]) or {}
    st.markdown("### Profile")
    c1, c2 = st.columns([1, 4])
    with c1:
        photo_path = _resolve_photo_path(parent_profile.get("profile_photo") or user.get("profile_photo"))
        if photo_path:
            st.image(str(photo_path), width=150)
        else:
            st.markdown(
                """
                <div style="width:150px;height:150px;border-radius:50%;background:#2b3d55;display:flex;align-items:center;justify-content:center;font-size:48px;">
                    👤
                </div>
                """,
                unsafe_allow_html=True,
            )
    with c2:
        st.write(f"Welcome, {parent_profile.get('name', user.get('name', 'Parent'))}")
        st.caption(f"Email: {parent_profile.get('email', user.get('username', ''))}")
        st.caption(f"Phone: {parent_profile.get('phone', 'Not set')}")


def _render_tests(student_id):
    st.markdown("#### Quiz Scores")
    tests = get_tests(student_id)
    if not tests:
        st.info("No quiz records yet")
        return pd.DataFrame()

    df = pd.DataFrame(tests)
    st.dataframe(df, use_container_width=True)

    st.download_button(
        "Download Quiz Report (CSV)",
        data=df.to_csv(index=False),
        file_name=f"quiz_report_student_{student_id}.csv",
        mime="text/csv",
    )

    st.markdown("#### Score Trends")
    trend_df = df.sort_values("date")
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.plot(trend_df["date"], trend_df["score"], marker="o", color="#4C8DFF", linewidth=2)
    ax.set_xlabel("Date")
    ax.set_ylabel("Score")
    ax.set_title("Score Trend")
    _style_dark_axes(fig, ax)
    plt.xticks(rotation=45, ha="right")
    plt.tight_layout()
    st.pyplot(fig)

    st.markdown("#### Subject-wise Performance")
    subject_df = df.groupby("subject", as_index=False)["score"].mean()
    fig2, ax2 = plt.subplots(figsize=(8, 4))
    ax2.bar(subject_df["subject"], subject_df["score"], color="#8A63FF")
    ax2.set_xlabel("Subject")
    ax2.set_ylabel("Average Score")
    ax2.set_title("Average Score by Subject")
    _style_dark_axes(fig2, ax2)
    plt.xticks(rotation=45, ha="right")
    plt.tight_layout()
    st.pyplot(fig2)
    return df


def _render_schedule(student_id):
    st.markdown("#### Task Completion Status")
    schedule_rows = get_schedule(student_id)
    if schedule_rows:
        schedule_df = pd.DataFrame(schedule_rows)
        st.dataframe(schedule_df, use_container_width=True)
        st.download_button(
            "Download Schedule Report (CSV)",
            data=schedule_df.to_csv(index=False),
            file_name=f"schedule_report_student_{student_id}.csv",
            mime="text/csv",
        )
        return schedule_df
    else:
        st.info("No schedule records yet")
        return pd.DataFrame()


def _render_alerts(student_id):
    st.markdown("#### Alerts")
    alerts = get_parent_alerts(student_id)
    if not alerts:
        st.success("No critical alerts")
    else:
        for alert in alerts:
            st.warning(alert)
    return alerts


def _download_combined_report(student, tests_df, schedule_df, alerts):
    ml_rows = get_ml_predictions(student["id"])
    latest_ml = ml_rows[0] if ml_rows else {}

    if tests_df.empty:
        subject = "General"
        score = 0
        task_status = "Not Completed"
    else:
        latest_test = tests_df.iloc[0]
        subject = latest_test.get("subject", "General")
        score = int(latest_test.get("score", 0))
        task_status = "Completed" if int(latest_test.get("completed", 0)) == 1 else "Not Completed"

    topic = latest_ml.get("topic", subject)
    prediction = latest_ml.get("prediction", task_status)

    # Add parent dashboard context into topic line while keeping report schema unchanged.
    if alerts:
        topic = f"{topic} | Alerts: {len(alerts)}"

    pdf_path = generate_report(
        student["name"],
        student["parent_email"],
        subject,
        topic,
        score,
        task_status,
        prediction,
        student_id=student["id"],
    )

    with open(pdf_path, "rb") as pdf_file:
        st.download_button(
            "Download Full Parent Report (PDF)",
            data=pdf_file.read(),
            file_name=f"parent_full_report_student_{student['id']}.pdf",
            mime="application/pdf",
        )


def _download_latest_pdf_report(student_id):
    st.markdown("#### Latest PDF Report")
    reports_dir = os.getenv("REPORTS_DIR", "reports")
    if not os.path.isdir(reports_dir):
        st.info("No PDF report generated yet")
        return

    prefix = f"student_report_{student_id}_"
    candidates = [
        os.path.join(reports_dir, name)
        for name in os.listdir(reports_dir)
        if name.startswith(prefix) and name.lower().endswith(".pdf")
    ]

    if not candidates:
        st.info("No PDF report generated yet for this student")
        return

    latest_path = max(candidates, key=os.path.getmtime)
    with open(latest_path, "rb") as pdf_file:
        st.download_button(
            "Download Latest Performance Report (PDF)",
            data=pdf_file.read(),
            file_name=os.path.basename(latest_path),
            mime="application/pdf",
        )


def render_parent_dashboard(user):
    st.header("Parent Dashboard")
    _render_parent_profile_header(user)
    students = get_students_by_parent(user["username"])

    if not students:
        st.info(
            "No student linked to this parent account yet. Ask student to set parent email as this username."
        )
        return

    labels = [f"{student['name']} (ID: {student['id']})" for student in students]
    selected_label = st.selectbox("Select Student", labels)
    selected_student = students[labels.index(selected_label)]

    _render_student_overview(selected_student)
    tests_df = _render_tests(selected_student["id"])
    schedule_df = _render_schedule(selected_student["id"])
    alerts = _render_alerts(selected_student["id"])
    _download_latest_pdf_report(selected_student["id"])
    _download_combined_report(selected_student, tests_df, schedule_df, alerts)
