import streamlit as st
import time
import streamlit.components.v1 as components  # ✅ ADDED

from auth import (
    _render_login,
    _render_parent_registration,
    _render_student_registration,
)
from database import (
    add_ml_prediction,
    create_tables,
    get_subjects,
    get_notes,
    get_tests,
    get_ml_predictions,
    get_student_by_user_id,
    seed_dummy_data,
)
from email_service import send_email, send_email_with_attachment
from ml_model import predict_completion_with_confidence
from parent_dashboard import render_parent_dashboard
from report_generator import generate_report
from student_dashboard import render_student_dashboard
from i18n import tr


REFRESH_SECONDS = 3
INACTIVE_SECONDS = 20
EMAIL_THRESHOLD_SECONDS = 30
EMAIL_COOLDOWN_SECONDS = 180


st.set_page_config(page_title="MentorixAI", layout="wide")

if "language" not in st.session_state:
    st.session_state.language = "en"

# Use a switch-style toggle for fast language changes.
if "language_kn" not in st.session_state:
    st.session_state.language_kn = st.session_state.language == "kn"

st.sidebar.markdown(f"**{tr('language', 'Language')}**")
st.sidebar.toggle("Kannada", key="language_kn")
st.session_state.language = "kn" if st.session_state.language_kn else "en"


def apply_light_theme():
    st.markdown(
        """
        <style>
        * { box-sizing: border-box; }
        
        :root {
            --primary: #7A1E3A;
            --secondary: #A33A5E;
            --bg: #FFFFFF;
            --text: #2D3748;
            --muted: #718096;
        }

        html, body {
            background: #FFFFFF !important;
            color: #2D3748 !important;
            font-size: 19px !important;
        }

        .stApp, [data-testid="stAppViewContainer"], [data-testid="stMainBlockContainer"] {
            background: #FFFFFF !important;
            color: #2D3748 !important;
        }

        .stMarkdown p,
        .stCaption,
        .stText,
        label,
        .stRadio label,
        .stCheckbox label {
            font-size: 1.15rem !important;
        }

        .stTextInput input,
        .stNumberInput input,
        .stDateInput input,
        .stSelectbox div[data-baseweb="select"] > div {
            font-size: 1.12rem !important;
        }

        h1 { font-size: 2.6rem !important; }
        h2 { font-size: 2.15rem !important; }
        h3 { font-size: 1.75rem !important; }

        [data-testid="stHeader"] {
            background: #FFFFFF !important;
            border-bottom: 1px solid #EFD5DE !important;
        }

        [data-testid="stSidebar"] {
            background: #FFFFFF !important;
            border-right: 1px solid #EFD5DE !important;
        }

        .brand-header {
            background: #FFFFFF;
            border: 1px solid #EFD5DE;
            border-radius: 16px;
            padding: 14px 18px;
            margin-bottom: 14px;
            box-shadow: 0 8px 22px rgba(122, 30, 58, 0.09);
        }

        .brand-row {
            display: flex;
            align-items: center;
            gap: 14px;
        }

        .brand-logo {
            width: 62px;
            height: 62px;
            flex: 0 0 auto;
            filter: drop-shadow(0 4px 12px rgba(122, 30, 58, 0.25));
        }

        .brand-title {
            margin: 0;
            font-size: 48px;
            line-height: 1;
            font-weight: 900;
            color: var(--primary);
            letter-spacing: 0.2px;
        }

        .brand-tagline {
            margin: 6px 0 0 0;
            font-size: 20px;
            color: #374151;
        }

        .section-card {
            background: #ffffff;
            border: 1px solid #EFD5DE;
            border-radius: 16px;
            padding: 14px;
            box-shadow: 0 8px 18px rgba(122, 30, 58, 0.08);
        }

        .stButton > button {
            background: var(--primary);
            color: #ffffff;
            border-radius: 14px;
            border: none;
            font-weight: 700;
            transition: all 0.25s ease;
            min-height: 52px;
            font-size: 1.18rem;
        }

        .stButton > button:hover {
            background: #61172E;
            transform: translateY(-2px);
            box-shadow: 0 10px 22px rgba(122, 30, 58, 0.24);
        }

        .home-wrapper {
            margin-top: 6px;
            max-width: 1240px;
            margin-left: auto;
            margin-right: auto;
        }

        .home-hero {
            background: linear-gradient(145deg, #FFF5F8 0%, #FDE7EF 100%);
            border-radius: 22px;
            padding: 12px;
            color: #1F2937;
            border: 1px solid #EFD5DE;
            box-shadow: 0 16px 30px rgba(122, 30, 58, 0.18);
            overflow: hidden;
            margin-bottom: 16px;
        }

        .landing-hero-grid {
            display: grid;
            grid-template-columns: 1fr;
            gap: 0;
            align-items: stretch;
        }

        .landing-visual {
            border-radius: 16px;
            overflow: hidden;
            min-height: 64vh;
            border: 1px solid #EFD5DE;
            box-shadow: 0 12px 24px rgba(122, 30, 58, 0.16);
            background: #FFF9F3;
        }

        .landing-visual img {
            width: 100%;
            height: 100%;
            object-fit: cover;
            display: block;
        }

        .live-image {
            width: 100%;
            height: 100%;
            object-fit: cover;
            display: block;
            transform: scale(1.02);
            filter: contrast(1.03) saturate(1.05);
        }

        .landing-info {
            width: min(96%, 980px);
            margin: 12px auto 4px auto;
            padding: 18px 20px;
            display: flex;
            flex-direction: column;
            justify-content: center;
            align-items: center;
            gap: 12px;
            text-align: center;
            background: rgba(255, 255, 255, 0.72);
            border: 1px solid #E9CBD8;
            border-radius: 18px;
            backdrop-filter: blur(6px);
            -webkit-backdrop-filter: blur(6px);
            box-shadow: 0 10px 20px rgba(122, 30, 58, 0.14);
        }

        .landing-brand {
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 8px;
            color: var(--primary);
            font-weight: 900;
            font-size: 48px;
            letter-spacing: 0.2px;
        }

        .landing-badge {
            width: 52px;
            height: 52px;
            border-radius: 16px;
            background: #F7E8EE;
            display: grid;
            place-items: center;
            font-size: 26px;
            flex: 0 0 auto;
        }

        .landing-message {
            color: #1F2937;
            font-size: 32px;
            line-height: 1.35;
            font-weight: 800;
            letter-spacing: 0;
        }

        .landing-submessage {
            color: #4B5563;
            font-size: 24px;
            line-height: 1.45;
        }

        .screen-image {
            border-radius: 16px;
            overflow: hidden;
            min-height: 54vh;
            border: 1px solid #EFD5DE;
            box-shadow: 0 12px 24px rgba(122, 30, 58, 0.16);
            background: #FFF9F3;
        }

        .screen-image img {
            width: 100%;
            height: 100%;
            object-fit: cover;
            display: block;
        }

        .role-title {
            text-align: center;
            color: var(--primary);
            font-size: 38px;
            font-weight: 900;
            margin-top: 10px;
        }

        .role-message {
            text-align: center;
            color: #4B5563;
            font-size: 24px;
            font-weight: 600;
            margin: 8px 0 20px 0;
        }

        .hero-cta-wrap {
            max-width: 360px;
            margin: 16px auto 6px auto;
        }

        .hero-cta-title {
            text-align: center;
            color: #111827;
            font-size: 1.3rem;
            font-weight: 700;
            margin: 4px 0 10px 0;
        }

        .home-footer {
            margin-top: 14px;
            background: #FFFFFF;
            border-radius: 14px;
            padding: 12px 16px;
            color: var(--primary);
            text-align: center;
            font-weight: 700;
            border: 1px solid #EFD5DE;
        }

        .role-overlay-copy {
            position: relative;
            margin-top: 14px;
            z-index: 3;
            width: min(90%, 900px);
            margin-left: auto;
            margin-right: auto;
            text-align: center;
            background: rgba(255, 255, 255, 0.72);
            border: 1px solid #E9CBD8;
            border-radius: 18px;
            padding: 12px 16px;
            backdrop-filter: blur(6px);
            -webkit-backdrop-filter: blur(6px);
        }

        .role-overlay-copy .role-title {
            color: var(--primary);
            margin-top: 0;
        }

        .role-overlay-copy .role-message {
            color: #4B5563;
            margin: 4px 0 0 0;
        }

        @media (max-width: 900px) {
            .landing-brand { font-size: 36px; }
            .landing-message { font-size: 20px; }
            .landing-submessage { font-size: 18px; }
            .landing-visual { min-height: 44vh; }
            .screen-image { min-height: 46vh; }
            .landing-info { padding: 16px; }
            .role-overlay-copy { margin-top: 10px; }
        }

        .auth-header {
            position: fixed;
            top: 12px;
            right: 14px;
            display: flex;
            gap: 10px;
            z-index: 999;
        }

        .auth-header button {
            padding: 10px 18px;
            border-radius: 10px;
            border: none;
            font-weight: 700;
            font-size: 14px;
            cursor: pointer;
            transition: all 0.2s ease;
            white-space: nowrap;
        }

        .auth-btn-login {
            background: var(--primary);
            color: #ffffff;
        }

        .auth-btn-login:hover {
            background: #61172E;
            transform: translateY(-1px);
        }

        .auth-btn-register {
            background: #ffffff;
            color: var(--primary);
            border: 2px solid var(--primary);
        }

        .auth-btn-register:hover {
            background: #FAF3F6;
            transform: translateY(-1px);
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_brand_banner():
    st.markdown(
        """
        <div class="brand-header">
            <div class="brand-row">
                <div class="brand-logo" aria-hidden="true">
                    <svg viewBox="0 0 180 180" width="68" height="68" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="MentorixAI logo">
                        <defs>
                            <linearGradient id="mgrad" x1="0" y1="0" x2="1" y2="1">
                                <stop offset="0%" stop-color="#7A1E3A"/>
                                <stop offset="100%" stop-color="#A33A5E"/>
                            </linearGradient>
                        </defs>
                        <circle cx="90" cy="90" r="78" fill="#ffffff" stroke="url(#mgrad)" stroke-width="10"/>
                        <path d="M44 94c12-24 29-36 46-36s34 12 46 36c-12 24-29 36-46 36s-34-12-46-36Z" fill="none" stroke="url(#mgrad)" stroke-width="8"/>
                        <circle cx="90" cy="94" r="18" fill="#FAF3F6"/>
                        <rect x="80" y="102" width="8" height="16" rx="2" fill="#7A1E3A"/>
                        <rect x="92" y="96" width="8" height="22" rx="2" fill="#8F2D52"/>
                        <rect x="104" y="88" width="8" height="30" rx="2" fill="#B14B6F"/>
                    </svg>
                </div>
                <div>
                    <h1 class="brand-title">MentorixAI</h1>
                    <p class="brand-tagline">Smart Monitoring. Smart Learning.</p>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_auth_header():
    if st.session_state.user is not None:
        return
    
    col1, col2, col3, col4 = st.columns([1, 1, 0.5, 0.5])
    with col3:
        if st.button(f"🔐 {tr('login', 'Login')}", key="top_login_btn", use_container_width=True):
            st.session_state.auth_mode = "login"
            st.rerun()
    with col4:
        if st.button(f"✨ {tr('register', 'Register')}", key="top_register_btn", use_container_width=True):
            st.session_state.auth_mode = "register_choice"
            st.rerun()


def render_homepage():
    st.markdown('<div class="home-wrapper">', unsafe_allow_html=True)

    st.markdown('<div class="home-hero">', unsafe_allow_html=True)
    st.markdown(
        """
        <div class="landing-visual">
            <img class="live-image" src="https://images.unsplash.com/photo-1523240795612-9a054b0db644?auto=format&fit=crop&w=1800&q=80" alt="Student studying" />
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown(
        f"""
        <div class="landing-info">
            <div class="landing-brand">
                <div class="landing-badge">🎓</div>
                <div>MentorixAI</div>
            </div>
            <div class="landing-message">{tr('welcome_to', 'Welcome to MentorixAI')}</div>
            <div class="landing-submessage">{tr('tagline', 'Smart Monitoring. Smart Learning.')}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown('</div>', unsafe_allow_html=True)

    st.markdown(f'<div class="hero-cta-title">{tr("start_journey", "Start your AI-powered study journey")}</div>', unsafe_allow_html=True)
    c1, c2, c3 = st.columns([2.8, 1.6, 1.6])
    with c2:
        if st.button(f"🚀 {tr('get_started', 'Get Started')}", key="home_get_started"):
            st.session_state.auth_mode = "role_select"
            st.rerun()

    st.markdown(
        """
        <div class="home-footer">
            MentorixAI © 2026 | Intelligent Study Planning for Student Success
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown('</div>', unsafe_allow_html=True)


def render_role_selection_page():
    st.markdown('<div class="home-wrapper">', unsafe_allow_html=True)
    st.markdown('<div class="home-hero">', unsafe_allow_html=True)
    st.markdown(
        """
        <div class="screen-image">
            <img class="live-image" src="https://images.unsplash.com/photo-1522202176988-66273c2fd55f?auto=format&fit=crop&w=1800&q=80" alt="Students learning" />
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown('</div>', unsafe_allow_html=True)
    st.markdown(
        f"""
        <div class="role-overlay-copy">
            <div class="role-title">{tr('choose_path', 'Choose Your Path')}</div>
            <div class="role-message">{tr('choose_role_message', 'Choose your role to continue your personalized learning journey')}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col1, col2, col3 = st.columns([1, 1, 1])
    with col1:
        if st.button(f"🎓 {tr('student', 'Student')}", key="role_student", use_container_width=True):
            st.session_state.auth_mode = "student_auth"
            st.rerun()
    with col2:
        if st.button(f"👨‍👩‍👧 {tr('parent', 'Parent')}", key="role_parent", use_container_width=True):
            st.session_state.auth_mode = "parent_auth"
            st.rerun()
    with col3:
        if st.button(f"← {tr('back', 'Back')}", key="role_back", use_container_width=True):
            st.session_state.auth_mode = "home"
            st.rerun()

    st.markdown('</div>', unsafe_allow_html=True)


def render_role_auth_page(role):
    title = tr("student_auth_title", "Student Login / Registration") if role == "student" else tr("parent_auth_title", "Parent Login / Registration")
    st.markdown('<div class="section-card">', unsafe_allow_html=True)
    col_back, col_space = st.columns([1, 5])
    with col_back:
        if st.button(f"← {tr('back', 'Back')}", key=f"back_to_role_{role}"):
            st.session_state.auth_mode = "role_select"
            st.rerun()

    st.subheader(title)
    tab_login, tab_register = st.tabs([tr("tab_login", "Login"), tr("tab_register", "Register")])

    with tab_login:
        user = _render_login(role)
        if user:
            st.session_state.user = user
            st.rerun()

    with tab_register:
        if role == "student":
            _render_student_registration()
        else:
            _render_parent_registration()

    st.markdown('</div>', unsafe_allow_html=True)


if "user" not in st.session_state:
    st.session_state.user = None

if "auth_mode" not in st.session_state:
    st.session_state.auth_mode = "home"

if "start_time" not in st.session_state:
    st.session_state.start_time = None
if "last_activity" not in st.session_state:
    st.session_state.last_activity = None
if "interaction_count" not in st.session_state:
    st.session_state.interaction_count = 0
if "monitor_topic" not in st.session_state:
    st.session_state.monitor_topic = ""
if "monitoring_active" not in st.session_state:
    st.session_state.monitoring_active = False
if "monitor_last_email_ts" not in st.session_state:
    st.session_state.monitor_last_email_ts = 0.0
if "monitor_last_saved_bucket" not in st.session_state:
    st.session_state.monitor_last_saved_bucket = -1
if "monitor_last_report_email_ts" not in st.session_state:
    st.session_state.monitor_last_report_email_ts = 0.0


# ---------------- FUNCTIONS ----------------
def _mark_interaction():
    st.session_state.last_activity = time.time()
    st.session_state.interaction_count += 1


def _on_topic_change():
    topic = st.session_state.get("monitor_topic_input", "").strip()
    if not topic:
        return

    now = time.time()
    if st.session_state.monitor_topic != topic:
        st.session_state.start_time = now
        st.session_state.monitor_last_saved_bucket = -1

    st.session_state.monitor_topic = topic
    st.session_state.last_activity = now
    st.session_state.monitoring_active = True
    st.session_state.interaction_count += 1


def _collect_report_data(student, prediction, time_spent_minutes, quiz_attempt, latest_score, reason):
    subjects = get_subjects(student["id"])
    notes = get_notes(student["id"])
    tests = get_tests(student["id"])
    ml_rows = get_ml_predictions(student["id"])

    topics = list(set(
        [row.get("subject", "") for row in notes] +
        [row.get("topic", "") for row in ml_rows]
    ))

    weak_topics = []
    for test in tests:
        if int(test.get("score", 0)) < 40:
            weak_topics.append(test.get("subject", "General"))

    normalized_score_10 = round(min(10.0, float(latest_score) / 10.0), 2)

    ml_status, ml_confidence = predict_completion_with_confidence(
        float(time_spent_minutes) * 60.0,
        int(quiz_attempt),
        normalized_score_10,
    )

    return {
        "student_name": student.get("name", "Student"),
        "parent_email": student.get("parent_email", ""),
        "subjects": subjects,
        "topics_studied": topics,
        "time_spent_minutes": round(time_spent_minutes, 2),
        "ml_prediction": ml_status,
        "ml_confidence": round(ml_confidence, 4),
        "final_status": prediction,
        "reason": reason,
    }


def _try_send_report(student, prediction, time_spent_seconds, time_spent_minutes, quiz_attempt, latest_score, reason):
    report_data = _collect_report_data(
        student,
        prediction,
        time_spent_minutes,
        quiz_attempt,
        latest_score,
        reason,
    )

    report_path = generate_report(report_data)

    sent, msg = send_email_with_attachment(
        student.get("parent_email", ""),
        "MentorixAI Report",
        f"Status: {prediction}",
        report_path,
    )

    if sent:
        st.success("Report sent")
    else:
        st.warning(msg)


apply_light_theme()
render_brand_banner()
create_tables()
seed_dummy_data()

# ---------------- UI ----------------
if st.session_state.user is None:
    if st.session_state.auth_mode == "home":
        render_homepage()
    elif st.session_state.auth_mode == "role_select":
        render_role_selection_page()
    elif st.session_state.auth_mode == "student_auth":
        render_role_auth_page("student")
    elif st.session_state.auth_mode == "parent_auth":
        render_role_auth_page("parent")
    else:
        render_homepage()
else:
    user = st.session_state.user

    st.sidebar.success(f"{tr('logged_in_as', 'Logged in as')} {user['username']} ({user['role']})")

    # ---------------- STUDENT ----------------
    if user["role"] == "student":
        if "selected_feature" not in st.session_state:
            st.session_state.selected_feature = None

        page = st.sidebar.radio(tr("navigation", "Navigation"), [tr("student_dashboard", "Student Dashboard")])

        st.sidebar.markdown(f"### {tr('features', 'Features')}")
        if st.sidebar.button(f"📤 {tr('upload_notes', 'Upload Notes')}", use_container_width=True, key="side_btn_upload"):
            st.session_state.selected_feature = "upload"
            st.rerun()
        if st.sidebar.button(f"🤖 {tr('ai_notes', 'AI Notes')}", use_container_width=True, key="side_btn_ai"):
            st.session_state.selected_feature = "ai_notes"
            st.rerun()
        if st.sidebar.button(f"❓ {tr('quiz_generator', 'Quiz Generator')}", use_container_width=True, key="side_btn_quiz"):
            st.session_state.selected_feature = "quiz"
            st.rerun()
        if st.sidebar.button(f"📅 {tr('study_schedule', 'Study Schedule')}", use_container_width=True, key="side_btn_schedule"):
            st.session_state.selected_feature = "schedule"
            st.rerun()
        if st.sidebar.button(f"⚡ {tr('ml_prediction', 'ML Prediction')}", use_container_width=True, key="side_btn_ml"):
            st.session_state.selected_feature = "ml_prediction"
            st.rerun()

        st.sidebar.markdown("---")
        if st.sidebar.button(tr("sign_out", "Sign Out"), use_container_width=True, key="sidebar_student_signout"):
            st.session_state.selected_feature = None
            st.session_state.user = None
            st.rerun()

        if page == tr("student_dashboard", "Student Dashboard"):
            st.markdown('<div class="section-card">', unsafe_allow_html=True)

            render_student_dashboard(user)

            st.markdown("</div>", unsafe_allow_html=True)

    # ---------------- PARENT ----------------
    else:
        page = st.sidebar.radio(tr("navigation", "Navigation"), [tr("parent_dashboard", "Parent Dashboard")])

        if st.sidebar.button(tr("logout", "Logout"), use_container_width=True, key="sidebar_parent_logout"):
            st.session_state.user = None
            st.rerun()

        if page == tr("parent_dashboard", "Parent Dashboard"):
            st.markdown('<div class="section-card">', unsafe_allow_html=True)
            render_parent_dashboard(user)
            st.markdown("</div>", unsafe_allow_html=True)