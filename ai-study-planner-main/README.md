# MentorixAI

MentorixAI is split into a Streamlit frontend, a Python service layer, and a Node backend for email and live monitoring.

## Layout

### Frontend
- `app.py` - Streamlit entrypoint
- `auth.py` - login and registration UI
- `student_dashboard.py` - student features and monitoring UI
- `parent_dashboard.py` - parent analytics UI

### Backend services
- `database.py` - SQLite access and persistence
- `email_service.py` - SMTP and Node email integration
- `ml_model.py` - prediction helpers
- `report_generator.py` - PDF report generation
- `scheduler.py` - timetable generation
- `quiz_generator.py` - quiz generation
- `notes_generator.py` - study notes generation
- `syllabus_parser.py` - note/topic extraction

### Node backend
- `node_backend/server.js` - email API and monitoring API

## Run locally

1. Start the Node backend:
   - `cd node_backend`
   - `npm start`
2. Start the Streamlit app from the project root:
   - `streamlit run app.py`

## Deploy on Render

- Create one web service for the Streamlit frontend.
- Create one web service for `node_backend`.
- Set `SMTP_USER` and `SMTP_PASSWORD` on the Node service.
- Set `NODE_EMAIL_API_URL` on the Streamlit service to the Node service URL.
- Use persistent paths for `STUDY_PLANNER_DB_PATH`, `UPLOADS_DIR`, and `REPORTS_DIR`.
