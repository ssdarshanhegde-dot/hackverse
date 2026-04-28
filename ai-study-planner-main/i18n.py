

import streamlit as st
import streamlit as st

def tr(key, default=None):
    lang = st.session_state.get("language", "en")
    return key if lang == "en" else "translated"

# -------------------------------
# Language Config
# -------------------------------
SUPPORTED_LANGUAGES = [
    ("English", "en"),
    ("Kannada", "kn"),
]

TRANSLATIONS = {
    "kn": {
        "language": "ಭಾಷೆ",
        "login": "ಲಾಗಿನ್",
        "register": "ನೋಂದಣಿ",
        "student": "ವಿದ್ಯಾರ್ಥಿ",
        "parent": "ಪೋಷಕ",
        "back": "ಹಿಂದೆ",
        "logout": "ಲಾಗ್ ಔಟ್",
        "sign_out": "ಸೈನ್ ಔಟ್",
        "welcome_to": "MentorixAI ಗೆ ಸ್ವಾಗತ",
        "tagline": "ಸ್ಮಾರ್ಟ್ ಮಾನಿಟರಿಂಗ್. ಸ್ಮಾರ್ಟ್ ಲರ್ನಿಂಗ್.",
        "start_journey": "ನಿಮ್ಮ AI ಆಧಾರಿತ ಅಧ್ಯಯನ ಪ್ರಯಾಣವನ್ನು ಪ್ರಾರಂಭಿಸಿ",
        "get_started": "ಪ್ರಾರಂಭಿಸಿ",
        "choose_path": "ನಿಮ್ಮ ದಾರಿಯನ್ನು ಆಯ್ಕೆಮಾಡಿ",
        "choose_role_message": "ನಿಮ್ಮ ವೈಯಕ್ತಿಕ ಕಲಿಕೆಯ ಪ್ರಯಾಣವನ್ನು ಮುಂದುವರಿಸಲು ನಿಮ್ಮ ಪಾತ್ರವನ್ನು ಆಯ್ಕೆಮಾಡಿ",
        "student_auth_title": "ವಿದ್ಯಾರ್ಥಿ ಲಾಗಿನ್ / ನೋಂದಣಿ",
        "parent_auth_title": "ಪೋಷಕ ಲಾಗಿನ್ / ನೋಂದಣಿ",
        "tab_login": "ಲಾಗಿನ್",
        "tab_register": "ನೋಂದಣಿ",
        "logged_in_as": "ಈ ಖಾತೆಯಲ್ಲಿ ಲಾಗಿನ್ ಆಗಿದ್ದೀರಿ",
        "navigation": "ನ್ಯಾವಿಗೇಶನ್",
        "features": "ವೈಶಿಷ್ಟ್ಯಗಳು",
        "upload_notes": "ಕುರಿತುಗಳನ್ನು ಅಪ್ಲೋಡ್ ಮಾಡಿ",
        "ai_notes": "AI ನೋಟ್ಸ್",
        "quiz_generator": "ಕ್ವಿಜ್ ಜನರೇಟರ್",
        "study_schedule": "ಅಧ್ಯಯನ ವೇಳಾಪಟ್ಟಿ",
        "ml_prediction": "ML ಭವಿಷ್ಯವಾಣಿ",
        "student_dashboard": "ವಿದ್ಯಾರ್ಥಿ ಡ್ಯಾಶ್‌ಬೋರ್ಡ್",
        "parent_dashboard": "ಪೋಷಕ ಡ್ಯಾಶ್‌ಬೋರ್ಡ್",
        "select_feature_info": "ಪ್ರಾರಂಭಿಸಲು ಒಂದು ವೈಶಿಷ್ಟ್ಯ ಆಯ್ಕೆಮಾಡಿ",
        "student_registration": "ವಿದ್ಯಾರ್ಥಿ ನೋಂದಣಿ",
        "parent_registration": "ಪೋಷಕ ನೋಂದಣಿ",
        "student_name": "ವಿದ್ಯಾರ್ಥಿಯ ಹೆಸರು",
        "student_email": "ವಿದ್ಯಾರ್ಥಿ ಇಮೇಲ್ (ಲಾಗಿನ್ ID)",
        "password": "ಪಾಸ್ವರ್ಡ್",
        "dob": "ಹುಟ್ಟಿದ ದಿನಾಂಕ (DOB)",
        "age": "ವಯಸ್ಸು",
        "phone": "ಫೋನ್ ಸಂಖ್ಯೆ",
        "parent_name": "ಪೋಷಕರ ಹೆಸರು",
        "parent_email": "ಪೋಷಕರ ಇಮೇಲ್",
        "parent_phone": "ಪೋಷಕರ ಫೋನ್ ಸಂಖ್ಯೆ",
        "profile_photo": "ಪ್ರೊಫೈಲ್ ಫೋಟೋ",
        "register_student_btn": "ವಿದ್ಯಾರ್ಥಿಯಾಗಿ ನೋಂದಣಿ ಮಾಡಿ",
        "register_parent_btn": "ಪೋಷಕರಾಗಿ ನೋಂದಣಿ ಮಾಡಿ",
        "email": "ಇಮೇಲ್",
        "invalid_credentials": "ಅಮಾನ್ಯ ಲಾಗಿನ್ ವಿವರಗಳು",
        "login_success": "ಲಾಗಿನ್ ಯಶಸ್ವಿಯಾಗಿದೆ",
    }
}

# -------------------------------
# Translation Function
# -------------------------------
def tr(key, default=None):
    lang = st.session_state.get("language", "en")

    if lang == "en":
        return default if default else key.replace("_", " ").title()

    return TRANSLATIONS.get(lang, {}).get(
        key,
        default if default else key
    )

# -------------------------------
# Language Helpers
# -------------------------------
def language_options():
    return [code for _label, code in SUPPORTED_LANGUAGES]

def language_label(code):
    for label, lang_code in SUPPORTED_LANGUAGES:
        if lang_code == code:
            return label
    return code

# -------------------------------
# Initialize Session State
# -------------------------------
if "language" not in st.session_state:
    st.session_state.language = "en"

# -------------------------------
# Language Selector UI
# -------------------------------
selected_lang = st.selectbox(
    tr("language", "Language"),
    language_options(),
    format_func=language_label
)

st.session_state.language = selected_lang

# -------------------------------
# Example UI (TEST)
# -------------------------------
st.title(tr("welcome_to", "Welcome to MentorixAI"))
st.write(tr("tagline", "Smart Monitoring. Smart Learning."))

st.subheader(tr("login", "Login"))
st.button(tr("register", "Register"))

st.write(tr("student", "Student"))
st.write(tr("parent", "Parent"))