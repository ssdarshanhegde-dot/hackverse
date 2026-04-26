import os
import sqlite3
from datetime import date, timedelta
from hashlib import sha256
from pathlib import Path

DB_NAME = os.getenv("STUDY_PLANNER_DB_PATH", "study_planner.db")


def _ensure_parent_dir(path_value):
    parent_dir = Path(path_value).expanduser().resolve().parent
    parent_dir.mkdir(parents=True, exist_ok=True)


def get_connection():
    _ensure_parent_dir(DB_NAME)
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def _hash_password(password):
    return sha256(password.encode("utf-8")).hexdigest()


def _get_table_columns(cursor, table_name):
    cursor.execute(f"PRAGMA table_info({table_name})")
    return {row[1] for row in cursor.fetchall()}


def _ensure_column(cursor, table_name, column_name, column_type):
    columns = _get_table_columns(cursor, table_name)
    if column_name not in columns:
        cursor.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_type}")


def _run_legacy_migrations(cursor):
    # users table from old app may not have role.
    _ensure_column(cursor, "users", "role", "TEXT DEFAULT 'student'")
    cursor.execute("UPDATE users SET role='student' WHERE role IS NULL OR TRIM(role)=''")

    # students table from old app may not have user_id.
    _ensure_column(cursor, "students", "user_id", "INTEGER")
    _ensure_column(cursor, "students", "parent_user_id", "INTEGER")
    _ensure_column(cursor, "students", "dob", "TEXT")
    _ensure_column(cursor, "students", "age", "INTEGER")
    _ensure_column(cursor, "students", "phone", "TEXT")
    _ensure_column(cursor, "students", "parent_name", "TEXT")
    _ensure_column(cursor, "students", "parent_phone", "TEXT")
    _ensure_column(cursor, "students", "profile_photo", "TEXT")

    # parents table from newer app may be missing columns.
    _ensure_column(cursor, "parents", "student_name", "TEXT")
    _ensure_column(cursor, "parents", "phone", "TEXT")
    _ensure_column(cursor, "parents", "profile_photo", "TEXT")

    # tests table may have topic/created_at instead of subject/date.
    _ensure_column(cursor, "tests", "subject", "TEXT")
    _ensure_column(cursor, "tests", "date", "TEXT")

    # schedule table: smart timetable/session metrics.
    _ensure_column(cursor, "schedule", "subject", "TEXT")
    _ensure_column(cursor, "schedule", "start_time", "TEXT")
    _ensure_column(cursor, "schedule", "end_time", "TEXT")
    _ensure_column(cursor, "schedule", "actual_login_time", "TEXT")
    _ensure_column(cursor, "schedule", "session_start_time", "TEXT")
    _ensure_column(cursor, "schedule", "session_end_time", "TEXT")
    _ensure_column(cursor, "schedule", "total_time", "INTEGER DEFAULT 0")
    _ensure_column(cursor, "schedule", "active_time", "INTEGER DEFAULT 0")
    _ensure_column(cursor, "schedule", "quiz_attempted", "INTEGER DEFAULT 0")
    _ensure_column(cursor, "schedule", "quiz_score", "INTEGER DEFAULT 0")
    _ensure_column(cursor, "schedule", "violations", "INTEGER DEFAULT 0")
    _ensure_column(cursor, "schedule", "engagement_score", "REAL DEFAULT 0")
    _ensure_column(cursor, "schedule", "ml_prediction", "TEXT")
    _ensure_column(cursor, "schedule", "ml_confidence", "REAL DEFAULT 0")
    _ensure_column(cursor, "schedule", "trust_score", "REAL DEFAULT 1")
    _ensure_column(cursor, "schedule", "final_status", "TEXT")

    tests_columns = _get_table_columns(cursor, "tests")
    if "topic" in tests_columns:
        cursor.execute("UPDATE tests SET subject=topic WHERE (subject IS NULL OR TRIM(subject)='')")
    if "created_at" in tests_columns:
        cursor.execute("UPDATE tests SET date=created_at WHERE (date IS NULL OR TRIM(date)='')")

    cursor.execute("UPDATE tests SET subject='General' WHERE subject IS NULL OR TRIM(subject)=''")
    cursor.execute("UPDATE tests SET date=DATE('now') WHERE date IS NULL OR TRIM(date)=''")


def create_tables():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('student', 'parent'))
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            parent_user_id INTEGER,
            name TEXT NOT NULL,
            dob TEXT,
            age INTEGER,
            phone TEXT,
            parent_name TEXT,
            parent_email TEXT NOT NULL,
            parent_phone TEXT,
            profile_photo TEXT,
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (parent_user_id) REFERENCES users(id)
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS parents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER UNIQUE NOT NULL,
            name TEXT NOT NULL,
            student_name TEXT,
            email TEXT UNIQUE NOT NULL,
            phone TEXT,
            profile_photo TEXT,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS subjects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            subject_name TEXT NOT NULL,
            FOREIGN KEY (student_id) REFERENCES students(id)
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            subject TEXT NOT NULL,
            content TEXT NOT NULL,
            FOREIGN KEY (student_id) REFERENCES students(id)
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS tests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            subject TEXT NOT NULL,
            score INTEGER NOT NULL,
            completed INTEGER NOT NULL,
            date TEXT NOT NULL,
            FOREIGN KEY (student_id) REFERENCES students(id)
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS schedule (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            task TEXT NOT NULL,
            status TEXT NOT NULL,
            date TEXT NOT NULL,
            subject TEXT,
            start_time TEXT,
            end_time TEXT,
            actual_login_time TEXT,
            session_start_time TEXT,
            session_end_time TEXT,
            total_time INTEGER DEFAULT 0,
            active_time INTEGER DEFAULT 0,
            quiz_attempted INTEGER DEFAULT 0,
            quiz_score INTEGER DEFAULT 0,
            violations INTEGER DEFAULT 0,
            engagement_score REAL DEFAULT 0,
            ml_prediction TEXT,
            ml_confidence REAL DEFAULT 0,
            trust_score REAL DEFAULT 1,
            final_status TEXT,
            FOREIGN KEY (student_id) REFERENCES students(id)
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS ml_predictions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            topic TEXT NOT NULL,
            time_spent INTEGER NOT NULL,
            quiz_attempt INTEGER NOT NULL,
            score INTEGER NOT NULL,
            prediction TEXT NOT NULL,
            date TEXT NOT NULL,
            FOREIGN KEY (student_id) REFERENCES students(id)
        )
        """
    )

    _run_legacy_migrations(cursor)

    conn.commit()
    conn.close()


def register_user(username, password, role):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
            (username.strip(), _hash_password(password), role),
        )
        conn.commit()
        return True, "Registration successful"
    except sqlite3.IntegrityError:
        return False, "Username already exists"
    finally:
        conn.close()


def register_student_account(
    email,
    password,
    student_name,
    dob,
    age,
    phone,
    parent_name,
    parent_email,
    parent_phone,
    profile_photo_path,
):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT id FROM users WHERE LOWER(username)=LOWER(?)",
            (email.strip(),),
        )
        if cursor.fetchone():
            return False, "Email already registered"

        cursor.execute(
            "INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
            (email.strip(), _hash_password(password), "student"),
        )
        user_id = cursor.lastrowid

        cursor.execute(
            "SELECT id FROM users WHERE LOWER(username)=LOWER(?) AND role='parent'",
            (parent_email.strip(),),
        )
        parent_user = cursor.fetchone()
        parent_user_id = parent_user[0] if parent_user else None

        cursor.execute(
            """
            INSERT INTO students (
                user_id, parent_user_id, name, dob, age, phone,
                parent_name, parent_email, parent_phone, profile_photo
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                parent_user_id,
                student_name.strip(),
                str(dob),
                int(age),
                phone.strip(),
                parent_name.strip(),
                parent_email.strip(),
                parent_phone.strip(),
                profile_photo_path.strip() if profile_photo_path else "",
            ),
        )

        conn.commit()
        return True, "Student registration successful"
    except sqlite3.IntegrityError:
        return False, "Email already registered"
    finally:
        conn.close()


def register_parent_account(email, password, parent_name, student_name, phone, profile_photo_path):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT id FROM users WHERE LOWER(username)=LOWER(?)",
            (email.strip(),),
        )
        if cursor.fetchone():
            return False, "Email already registered"

        cursor.execute(
            "INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
            (email.strip(), _hash_password(password), "parent"),
        )
        user_id = cursor.lastrowid

        cursor.execute(
            """
            INSERT INTO parents (user_id, name, student_name, email, phone, profile_photo)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                parent_name.strip(),
                student_name.strip(),
                email.strip(),
                phone.strip(),
                profile_photo_path.strip() if profile_photo_path else "",
            ),
        )

        cursor.execute(
            """
            UPDATE students
            SET parent_user_id=?,
                parent_name=CASE WHEN parent_name IS NULL OR TRIM(parent_name)='' THEN ? ELSE parent_name END,
                parent_phone=CASE WHEN parent_phone IS NULL OR TRIM(parent_phone)='' THEN ? ELSE parent_phone END
            WHERE LOWER(parent_email)=LOWER(?)
            """,
            (user_id, parent_name.strip(), phone.strip(), email.strip()),
        )

        conn.commit()
        return True, "Parent registration successful"
    except sqlite3.IntegrityError:
        return False, "Email already registered"
    finally:
        conn.close()


def login_user(username, password):
    conn = get_connection()
    cursor = conn.cursor()
    hashed_password = _hash_password(password)
    cursor.execute(
        "SELECT id, username, role FROM users WHERE username=? AND password=?",
        (username.strip(), hashed_password),
    )
    row = cursor.fetchone()

    # Compatibility: support users from very old DB where passwords were stored in plain text.
    if row is None:
        cursor.execute(
            "SELECT id, username, role FROM users WHERE username=? AND password=?",
            (username.strip(), password),
        )
        row = cursor.fetchone()
        if row is not None:
            cursor.execute(
                "UPDATE users SET password=? WHERE id=?",
                (hashed_password, row["id"]),
            )
            conn.commit()

    conn.close()
    return dict(row) if row else None


def get_parent_user_by_username(username):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, username, role FROM users WHERE LOWER(username)=LOWER(?) AND role='parent'",
        (username.strip(),),
    )
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def get_parent_usernames():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT username FROM users WHERE role='parent' ORDER BY username")
    rows = cursor.fetchall()
    conn.close()
    return [row[0] for row in rows]


def get_user_by_id(user_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, username, role FROM users WHERE id=?", (user_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def get_parent_by_user_id(user_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM parents WHERE user_id=?", (user_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def add_student_profile(
    user_id,
    name,
    parent_email,
    dob="",
    age=0,
    phone="",
    parent_name="",
    parent_phone="",
    profile_photo="",
):
    safe_name = (name or "").strip()
    safe_parent_email = (parent_email or "").strip()
    safe_dob = str(dob or "").strip()
    safe_phone = (phone or "").strip()
    safe_parent_name = (parent_name or "").strip()
    safe_parent_phone = (parent_phone or "").strip()
    safe_profile_photo = (profile_photo or "").strip()

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT id FROM users WHERE LOWER(username)=LOWER(?) AND role='parent'",
        (safe_parent_email,),
    )
    parent_user = cursor.fetchone()
    parent_user_id = parent_user[0] if parent_user else None

    cursor.execute("SELECT id FROM students WHERE user_id=?", (user_id,))
    existing = cursor.fetchone()
    if existing:
        cursor.execute(
            """
            UPDATE students
            SET name=?, parent_email=?, parent_user_id=?,
                dob=COALESCE(NULLIF(?, ''), dob),
                age=CASE WHEN ? > 0 THEN ? ELSE age END,
                phone=COALESCE(NULLIF(?, ''), phone),
                parent_name=COALESCE(NULLIF(?, ''), parent_name),
                parent_phone=COALESCE(NULLIF(?, ''), parent_phone),
                profile_photo=COALESCE(NULLIF(?, ''), profile_photo)
            WHERE user_id=?
            """,
            (
                safe_name,
                safe_parent_email,
                parent_user_id,
                safe_dob,
                int(age or 0),
                int(age or 0),
                safe_phone,
                safe_parent_name,
                safe_parent_phone,
                safe_profile_photo,
                user_id,
            ),
        )
        student_id = existing[0]
    else:
        cursor.execute(
            """
            INSERT INTO students (
                user_id, parent_user_id, name, dob, age, phone,
                parent_name, parent_email, parent_phone, profile_photo
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                parent_user_id,
                safe_name,
                safe_dob,
                int(age or 0),
                safe_phone,
                safe_parent_name,
                safe_parent_email,
                safe_parent_phone,
                safe_profile_photo,
            ),
        )
        student_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return student_id


def get_student_by_user_id(user_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM students WHERE user_id=?", (user_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def get_students_by_parent(parent_username):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT id FROM users WHERE LOWER(username)=LOWER(?) AND role='parent'",
        (parent_username.strip(),),
    )
    parent_row = cursor.fetchone()

    if parent_row:
        cursor.execute(
            "SELECT * FROM students WHERE parent_user_id=? OR LOWER(parent_email)=LOWER(?) ORDER BY id DESC",
            (parent_row[0], parent_username.strip()),
        )
    else:
        cursor.execute(
            "SELECT * FROM students WHERE LOWER(parent_email)=LOWER(?) ORDER BY id DESC",
            (parent_username.strip(),),
        )

    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def add_subject(student_id, subject_name):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO subjects (student_id, subject_name) VALUES (?, ?)",
        (student_id, subject_name.strip()),
    )
    conn.commit()
    conn.close()


def add_subjects(student_id, subjects):
    for subject in subjects:
        if subject and subject.strip():
            add_subject(student_id, subject)


def get_subjects(student_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT subject_name
        FROM subjects
        WHERE student_id=?
        GROUP BY LOWER(subject_name)
        ORDER BY MIN(id)
        """,
        (student_id,),
    )
    rows = cursor.fetchall()
    conn.close()
    return [row[0] for row in rows]


def add_note(student_id, subject, content):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO notes (student_id, subject, content) VALUES (?, ?, ?)",
        (student_id, subject.strip(), content.strip()),
    )
    conn.commit()
    conn.close()


def get_notes(student_id, subject=None):
    conn = get_connection()
    cursor = conn.cursor()
    if subject:
        cursor.execute(
            "SELECT * FROM notes WHERE student_id=? AND subject=? ORDER BY id DESC",
            (student_id, subject),
        )
    else:
        cursor.execute("SELECT * FROM notes WHERE student_id=? ORDER BY id DESC", (student_id,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def add_test_result(student_id, subject, score, completed):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO tests (student_id, subject, score, completed, date) VALUES (?, ?, ?, ?, ?)",
        (student_id, subject, int(score), int(bool(completed)), date.today().isoformat()),
    )
    conn.commit()
    conn.close()


def add_ml_prediction(student_id, topic, time_spent, quiz_attempt, score, prediction):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO ml_predictions (student_id, topic, time_spent, quiz_attempt, score, prediction, date)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            student_id,
            topic,
            int(time_spent),
            int(quiz_attempt),
            int(score),
            prediction,
            date.today().isoformat(),
        ),
    )
    conn.commit()
    conn.close()


def get_ml_predictions(student_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM ml_predictions WHERE student_id=? ORDER BY id DESC",
        (student_id,),
    )
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_tests(student_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM tests WHERE student_id=? ORDER BY id DESC", (student_id,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def add_schedule_task(student_id, task, day):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO schedule (student_id, task, status, date) VALUES (?, ?, ?, ?)",
        (student_id, task, "pending", day),
    )
    conn.commit()
    conn.close()


def replace_schedule(student_id, tasks):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM schedule WHERE student_id=?", (student_id,))

    for task in tasks:
        cursor.execute(
            """
            INSERT INTO schedule (
                student_id, task, status, date, subject, start_time, end_time,
                total_time, active_time, quiz_attempted, quiz_score,
                violations, engagement_score, trust_score, final_status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                student_id,
                task.get("Task", "Study Session"),
                "pending",
                task.get("Date", date.today().isoformat()),
                task.get("Subject", "General"),
                task.get("StartTime", ""),
                task.get("EndTime", ""),
                0,
                0,
                0,
                0,
                0,
                0.0,
                1.0,
                "Pending",
            ),
        )

    conn.commit()
    conn.close()


def get_schedule(student_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM schedule WHERE student_id=? ORDER BY date, id", (student_id,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def update_schedule_status(schedule_id, status):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE schedule SET status=? WHERE id=?", (status, schedule_id))
    conn.commit()
    conn.close()


def get_schedule_task_by_id(schedule_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM schedule WHERE id=?", (schedule_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def update_schedule_task_metrics(
    schedule_id,
    status=None,
    actual_login_time=None,
    session_start_time=None,
    session_end_time=None,
    total_time=None,
    active_time=None,
    quiz_attempted=None,
    quiz_score=None,
    violations=None,
    engagement_score=None,
    ml_prediction=None,
    ml_confidence=None,
    trust_score=None,
    final_status=None,
):
    conn = get_connection()
    cursor = conn.cursor()

    updates = []
    params = []

    def add_update(column, value):
        updates.append(f"{column}=?")
        params.append(value)

    if status is not None:
        add_update("status", status)
    if actual_login_time is not None:
        add_update("actual_login_time", actual_login_time)
    if session_start_time is not None:
        add_update("session_start_time", session_start_time)
    if session_end_time is not None:
        add_update("session_end_time", session_end_time)
    if total_time is not None:
        add_update("total_time", int(total_time))
    if active_time is not None:
        add_update("active_time", int(active_time))
    if quiz_attempted is not None:
        add_update("quiz_attempted", int(quiz_attempted))
    if quiz_score is not None:
        add_update("quiz_score", int(quiz_score))
    if violations is not None:
        add_update("violations", int(violations))
    if engagement_score is not None:
        add_update("engagement_score", float(engagement_score))
    if ml_prediction is not None:
        add_update("ml_prediction", ml_prediction)
    if ml_confidence is not None:
        add_update("ml_confidence", float(ml_confidence))
    if trust_score is not None:
        add_update("trust_score", float(trust_score))
    if final_status is not None:
        add_update("final_status", final_status)

    if not updates:
        conn.close()
        return

    params.append(schedule_id)
    cursor.execute(f"UPDATE schedule SET {', '.join(updates)} WHERE id=?", params)
    conn.commit()
    conn.close()


def mark_pending_tasks_failed(student_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE schedule SET status='failed' WHERE student_id=? AND status='pending'",
        (student_id,),
    )
    changed = cursor.rowcount
    conn.commit()
    conn.close()
    return changed


def get_parent_alerts(student_id, low_score_threshold=40):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT subject, score, completed, date FROM tests WHERE student_id=? ORDER BY id DESC",
        (student_id,),
    )
    tests = [dict(row) for row in cursor.fetchall()]

    cursor.execute(
        "SELECT task, status, date FROM schedule WHERE student_id=? ORDER BY id DESC",
        (student_id,),
    )
    tasks = [dict(row) for row in cursor.fetchall()]
    conn.close()

    alerts = []
    for test in tests:
        if int(test["completed"]) == 0:
            alerts.append(f"Missed quiz: {test['subject']} on {test['date']}")
        if int(test["score"]) < low_score_threshold:
            alerts.append(f"Low score {test['score']} in {test['subject']} on {test['date']}")

    for task in tasks:
        if task["status"] == "failed":
            alerts.append(f"Task failed: {task['task']} ({task['date']})")

    return alerts


def seed_dummy_data():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) FROM users")
    if cursor.fetchone()[0] > 0:
        conn.close()
        return

    cursor.execute(
        "INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
        ("student_demo", _hash_password("1234"), "student"),
    )
    student_user_id = cursor.lastrowid

    cursor.execute(
        "INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
        ("parent_demo@example.com", _hash_password("1234"), "parent"),
    )

    cursor.execute(
        "SELECT id FROM users WHERE username=?",
        ("parent_demo@example.com",),
    )
    parent_user_id = cursor.fetchone()[0]

    cursor.execute(
        "INSERT INTO students (user_id, parent_user_id, name, parent_email) VALUES (?, ?, ?, ?)",
        (student_user_id, parent_user_id, "Demo Student", "parent_demo@example.com"),
    )
    student_id = cursor.lastrowid

    for subject in ["Physics", "Biology", "Mathematics"]:
        cursor.execute(
            "INSERT INTO subjects (student_id, subject_name) VALUES (?, ?)",
            (student_id, subject),
        )
        cursor.execute(
            "INSERT INTO notes (student_id, subject, content) VALUES (?, ?, ?)",
            (
                student_id,
                subject,
                f"Sample notes for {subject}: fundamentals, formulas, and examples.",
            ),
        )

    cursor.execute(
        "INSERT INTO tests (student_id, subject, score, completed, date) VALUES (?, ?, ?, ?, ?)",
        (student_id, "Physics", 35, 1, date.today().isoformat()),
    )
    cursor.execute(
        "INSERT INTO tests (student_id, subject, score, completed, date) VALUES (?, ?, ?, ?, ?)",
        (student_id, "Biology", 78, 1, date.today().isoformat()),
    )
    cursor.execute(
        "INSERT INTO tests (student_id, subject, score, completed, date) VALUES (?, ?, ?, ?, ?)",
        (student_id, "Mathematics", 0, 0, date.today().isoformat()),
    )

    for day_index, task in enumerate(["Revise Physics", "Biology Quiz Practice", "Math Problem Set"]):
        task_day = (date.today() + timedelta(days=day_index)).isoformat()
        cursor.execute(
            "INSERT INTO schedule (student_id, task, status, date) VALUES (?, ?, ?, ?)",
            (student_id, task, "pending", task_day),
        )

    conn.commit()
    conn.close()