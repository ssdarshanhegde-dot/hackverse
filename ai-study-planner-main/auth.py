import re
import os
from pathlib import Path
from uuid import uuid4
from i18n import tr

import streamlit as st

from database import (
    get_parent_by_user_id,
    get_student_by_user_id,
    login_user,
    register_parent_account,
    register_student_account,
)
from i18n import tr


UPLOADS_DIR = Path(os.getenv("UPLOADS_DIR", "uploads"))
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)


def _is_valid_email(value):
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value.strip()))


def _is_valid_phone(value):
    return bool(re.fullmatch(r"\+?[0-9]{10,15}", value.strip()))


def _save_profile_photo(uploaded_file, prefix):
    if uploaded_file is None:
        return ""

    suffix = Path(uploaded_file.name).suffix.lower()
    if suffix not in {".png", ".jpg", ".jpeg", ".webp"}:
        return ""

    filename = f"{prefix}_{uuid4().hex}{suffix}"
    output_path = UPLOADS_DIR / filename
    with open(output_path, "wb") as handle:
        handle.write(uploaded_file.getbuffer())
    return str(output_path.resolve())


def _render_student_registration():
    st.subheader(tr("student_registration", "Student Registration"))
    with st.form("student_registration_form"):
        student_name = st.text_input(tr("student_name", "Student Name"))
        student_email = st.text_input(tr("student_email", "Student Email (Login ID)"))
        password = st.text_input(tr("password", "Password"), type="password")
        dob = st.date_input(tr("dob", "Date of Birth (DOB)"))
        age = st.number_input(tr("age", "Age"), min_value=5, max_value=100, step=1)
        phone = st.text_input(tr("phone", "Phone Number"))
        parent_name = st.text_input(tr("parent_name", "Parent Name"))
        parent_email = st.text_input(tr("parent_email", "Parent Email"))
        parent_phone = st.text_input(tr("parent_phone", "Parent Phone Number"))
        profile_photo = st.file_uploader(
            tr("profile_photo", "Profile Photo"),
            type=["png", "jpg", "jpeg", "webp"],
            key="student_profile_photo",
        )
        submitted = st.form_submit_button(tr("register_student_btn", "Register Student"))

    if not submitted:
        return

    if not all(
        [
            student_name.strip(),
            student_email.strip(),
            password.strip(),
            phone.strip(),
            parent_name.strip(),
            parent_email.strip(),
            parent_phone.strip(),
        ]
    ):
        st.error("All student registration fields are required")
        return

    if len(password.strip()) < 4:
        st.error("Password must be at least 4 characters")
        return

    if not _is_valid_email(student_email) or not _is_valid_email(parent_email):
        st.error("Please enter valid email addresses")
        return

    if not _is_valid_phone(phone) or not _is_valid_phone(parent_phone):
        st.error("Phone numbers must be 10-15 digits (optional leading +)")
        return

    photo_path = _save_profile_photo(profile_photo, "student")
    ok, msg = register_student_account(
        student_email,
        password,
        student_name,
        dob,
        age,
        phone,
        parent_name,
        parent_email,
        parent_phone,
        photo_path,
    )
    if ok:
        st.success(msg)
    else:
        st.error(msg)


def _render_parent_registration():
    st.subheader(tr("parent_registration", "Parent Registration"))
    with st.form("parent_registration_form"):
        parent_name = st.text_input(tr("parent_name", "Parent Name"))
        student_name = st.text_input(tr("student_name", "Student Name") + " (" + tr("parent", "Parent") + " of)")
        parent_email = st.text_input(tr("parent_email", "Parent Email") + " (Login ID)")
        password = st.text_input(tr("password", "Password"), type="password")
        parent_phone = st.text_input(tr("parent_phone", "Parent Phone Number"))
        profile_photo = st.file_uploader(
            tr("profile_photo", "Profile Photo"),
            type=["png", "jpg", "jpeg", "webp"],
            key="parent_profile_photo",
        )
        submitted = st.form_submit_button(tr("register_parent_btn", "Register Parent"))

    if not submitted:
        return

    if not all(
        [
            parent_name.strip(),
            student_name.strip(),
            parent_email.strip(),
            password.strip(),
            parent_phone.strip(),
        ]
    ):
        st.error("All parent registration fields are required")
        return

    if len(password.strip()) < 4:
        st.error("Password must be at least 4 characters")
        return

    if not _is_valid_email(parent_email):
        st.error("Please enter a valid parent email")
        return

    if not _is_valid_phone(parent_phone):
        st.error("Phone number must be 10-15 digits (optional leading +)")
        return

    photo_path = _save_profile_photo(profile_photo, "parent")
    ok, msg = register_parent_account(
        parent_email,
        password,
        parent_name,
        student_name,
        parent_phone,
        photo_path,
    )
    if ok:
        st.success(msg)
    else:
        st.error(msg)


def _render_login(selected_role):
    role_label = tr("student", "Student") if selected_role == "student" else tr("parent", "Parent")
    st.subheader(f"{role_label} {tr('tab_login', 'Login')}")
    email = st.text_input(tr("email", "Email"), key=f"login_email_{selected_role}")
    password = st.text_input(tr("password", "Password"), type="password", key=f"login_password_{selected_role}")

    if not st.button(tr("tab_login", "Login"), key=f"login_btn_{selected_role}"):
        return None

    user = login_user(email, password)
    if not user:
        st.error(tr("invalid_credentials", "Invalid credentials"))
        return None

    if user["role"] != selected_role:
        st.error(f"This account is a {user['role']} account. Please use the correct login.")
        return None

    if selected_role == "student":
        profile = get_student_by_user_id(user["id"]) or {}
        user["name"] = profile.get("name", "Student")
        user["profile_photo"] = profile.get("profile_photo", "")
    else:
        profile = get_parent_by_user_id(user["id"]) or {}
        user["name"] = profile.get("name", "Parent")
        user["profile_photo"] = profile.get("profile_photo", "")

    st.session_state["user"] = user
    st.success(tr("login_success", "Login successful"))
    return user


def render_auth_sidebar():
    st.sidebar.title("MentorixAI")
    menu = st.sidebar.radio(
        "Authentication",
        ["Student Login", "Parent Login", "Student Register", "Parent Register"],
    )

    if menu == "Student Register":
        _render_student_registration()
        return None

    if menu == "Parent Register":
        _render_parent_registration()
        return None

    selected_role = "student" if menu == "Student Login" else "parent"
    return _render_login(selected_role)
