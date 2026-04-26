from datetime import date, datetime, timedelta
import math


def create_schedule_tasks(subjects, start_date=None):
    """Backward-compatible weekly schedule helper."""
    if start_date is None:
        start_date = date.today()

    schedule = []
    for index, subject in enumerate(subjects, start=1):
        current_day = start_date + timedelta(days=index - 1)
        schedule.append(
            {
                "Day": f"Day {index}",
                "Date": current_day.isoformat(),
                "Task": f"Study and revise {subject}",
                "Subject": subject,
                "StartTime": "",
                "EndTime": "",
            }
        )
    return schedule


def create_daily_timetable(subjects, start_time, end_time, schedule_date=None):
    """Create a same-day timetable with per-subject time slots.

    start_time/end_time format: HH:MM (24-hour)
    """
    cleaned_subjects = [s.strip() for s in subjects if s and s.strip()]
    if not cleaned_subjects:
        return []

    base_date = schedule_date or date.today().isoformat()
    start_dt = datetime.strptime(f"{base_date} {start_time}", "%Y-%m-%d %H:%M")
    end_dt = datetime.strptime(f"{base_date} {end_time}", "%Y-%m-%d %H:%M")

    if end_dt <= start_dt:
        end_dt = end_dt + timedelta(days=1)

    total_minutes = int((end_dt - start_dt).total_seconds() // 60)
    minutes_per_subject = max(15, total_minutes // len(cleaned_subjects))

    timetable = []
    slot_start = start_dt
    for index, subject in enumerate(cleaned_subjects):
        if index == len(cleaned_subjects) - 1:
            slot_end = end_dt
        else:
            slot_end = slot_start + timedelta(minutes=minutes_per_subject)

        timetable.append(
            {
                "Day": "Today",
                "Date": slot_start.date().isoformat(),
                "Task": f"Study and revise {subject}",
                "Subject": subject,
                "StartTime": slot_start.strftime("%H:%M"),
                "EndTime": slot_end.strftime("%H:%M"),
            }
        )
        slot_start = slot_end

    return timetable


def create_intelligent_timetable(subject_configs, start_time, end_time, schedule_date=None):
    """Generate subject-wise timetable using difficulty-aware allocation.

    subject_configs: list of dicts -> {"subject": "Math", "difficulty": "Hard"}
    Allocation weights:
    - Hard: 40
    - Medium: 35
    - Easy: 25
    Break rule:
    - after every 30 minutes of study, add 5-minute break slot.
    """
    cleaned = []
    for item in subject_configs:
        subject = (item.get("subject") or "").strip()
        difficulty = (item.get("difficulty") or "Medium").strip().title()
        if subject:
            cleaned.append({"subject": subject, "difficulty": difficulty})

    if not cleaned:
        return []

    base_date = schedule_date or date.today().isoformat()
    start_dt = datetime.strptime(f"{base_date} {start_time}", "%Y-%m-%d %H:%M")
    end_dt = datetime.strptime(f"{base_date} {end_time}", "%Y-%m-%d %H:%M")
    if end_dt <= start_dt:
        end_dt = end_dt + timedelta(days=1)

    total_available_minutes = int((end_dt - start_dt).total_seconds() // 60)
    if total_available_minutes < 30:
        return []

    weights = {"Hard": 40, "Medium": 35, "Easy": 25}
    total_weight = sum(weights.get(item["difficulty"], 35) for item in cleaned)

    allocation = []
    assigned = 0
    for idx, item in enumerate(cleaned):
        if idx == len(cleaned) - 1:
            minutes = max(15, total_available_minutes - assigned)
        else:
            ratio = weights.get(item["difficulty"], 35) / float(total_weight)
            minutes = max(15, int(round(total_available_minutes * ratio)))
            assigned += minutes
        allocation.append({**item, "allocated_minutes": minutes})

    timetable = []
    cursor = start_dt
    study_streak = 0
    for item in allocation:
        remaining = int(item["allocated_minutes"])

        while remaining > 0 and cursor < end_dt:
            chunk = min(30, remaining)
            slot_end = min(cursor + timedelta(minutes=chunk), end_dt)
            actual_chunk = int((slot_end - cursor).total_seconds() // 60)
            if actual_chunk <= 0:
                break

            timetable.append(
                {
                    "Day": "Today",
                    "Date": cursor.date().isoformat(),
                    "Task": f"Study {item['subject']} ({item['difficulty']})",
                    "Subject": item["subject"],
                    "StartTime": cursor.strftime("%H:%M"),
                    "EndTime": slot_end.strftime("%H:%M"),
                    "Difficulty": item["difficulty"],
                    "IsBreak": False,
                }
            )

            cursor = slot_end
            remaining -= actual_chunk
            study_streak += actual_chunk

            # Insert 5-minute break after every 30 minutes of study, if time remains.
            while study_streak >= 30 and cursor < end_dt:
                break_end = min(cursor + timedelta(minutes=5), end_dt)
                if break_end <= cursor:
                    break
                timetable.append(
                    {
                        "Day": "Today",
                        "Date": cursor.date().isoformat(),
                        "Task": "Break",
                        "Subject": "Break",
                        "StartTime": cursor.strftime("%H:%M"),
                        "EndTime": break_end.strftime("%H:%M"),
                        "Difficulty": "-",
                        "IsBreak": True,
                    }
                )
                cursor = break_end
                study_streak -= 30

    return timetable


def _allocate_subject_slots(subject_configs, total_study_slots):
    weights = {"Hard": 3, "Medium": 2, "Easy": 1}
    normalized = []
    for item in subject_configs:
        subject = (item.get("subject") or "").strip()
        difficulty = (item.get("difficulty") or "Medium").strip().title()
        if subject:
            normalized.append({"subject": subject, "difficulty": difficulty})

    if not normalized or total_study_slots <= 0:
        return []

    total_weight = sum(weights.get(item["difficulty"], 2) for item in normalized)
    allocated = []
    assigned = 0

    for idx, item in enumerate(normalized):
        if idx == len(normalized) - 1:
            count = max(0, total_study_slots - assigned)
        else:
            ratio = weights.get(item["difficulty"], 2) / float(total_weight)
            count = int(math.floor(total_study_slots * ratio))
            assigned += count
        allocated.append({**item, "slots": count})

    # Ensure each selected subject appears at least once when possible.
    if total_study_slots >= len(normalized):
        for item in allocated:
            if item["slots"] == 0:
                donor = max(allocated, key=lambda row: row["slots"])
                if donor["slots"] > 1:
                    donor["slots"] -= 1
                    item["slots"] = 1

    sequence = []
    for item in allocated:
        sequence.extend([item] * item["slots"])

    if not sequence:
        sequence = [{"subject": normalized[0]["subject"], "difficulty": normalized[0]["difficulty"]}] * total_study_slots

    return sequence[:total_study_slots]


def create_timetable_from_hours(subject_configs, start_time, study_hours, schedule_date=None):
    """Generate timetable from study hours with 30-minute slots and 5-minute breaks.

    Inputs:
    - subject_configs: [{"subject": str, "difficulty": "Easy|Medium|Hard"}, ...]
    - start_time: HH:MM in 24-hour format
    - study_hours: numeric hours (e.g. 2, 3, 4)
    """
    if study_hours <= 0:
        return []

    total_minutes = int(round(float(study_hours) * 60))
    total_study_slots = max(1, int(math.ceil(total_minutes / 30.0)))

    subject_sequence = _allocate_subject_slots(subject_configs, total_study_slots)
    base_date = schedule_date or date.today().isoformat()
    cursor = datetime.strptime(f"{base_date} {start_time}", "%Y-%m-%d %H:%M")

    rows = []
    remaining_minutes = total_minutes
    for idx in range(total_study_slots):
        subject_info = subject_sequence[idx] if idx < len(subject_sequence) else {"subject": "General", "difficulty": "Medium"}
        slot_minutes = min(30, remaining_minutes)

        study_start = cursor
        study_end = study_start + timedelta(minutes=slot_minutes)
        rows.append(
            {
                "Day": "Today",
                "Date": study_start.date().isoformat(),
                "Task": f"Study {subject_info['subject']} ({subject_info['difficulty']})",
                "Subject": subject_info["subject"],
                "StartTime": study_start.strftime("%H:%M"),
                "EndTime": study_end.strftime("%H:%M"),
                "Difficulty": subject_info["difficulty"],
                "IsBreak": False,
                "DurationMinutes": slot_minutes,
            }
        )
        cursor = study_end
        remaining_minutes = max(0, remaining_minutes - slot_minutes)

        # Break after each study slot except the final one.
        if idx < total_study_slots - 1 and remaining_minutes > 0:
            break_start = cursor
            break_end = break_start + timedelta(minutes=5)
            rows.append(
                {
                    "Day": "Today",
                    "Date": break_start.date().isoformat(),
                    "Task": "Break",
                    "Subject": "Break",
                    "StartTime": break_start.strftime("%H:%M"),
                    "EndTime": break_end.strftime("%H:%M"),
                    "Difficulty": "-",
                    "IsBreak": True,
                    "DurationMinutes": 5,
                }
            )
            cursor = break_end

    return rows