import numpy as np
from sklearn.linear_model import LogisticRegression


# Features: [time_spent_seconds, quiz_attempted(0/1), score_out_of_10]
# Labels: 1 = Completed, 0 = Not Completed
X = np.array(
    [
        [120, 0, 2.0],
        [180, 0, 3.0],
        [240, 0, 2.5],
        [300, 0, 4.0],
        [360, 0, 5.0],
        [420, 0, 5.5],
        [480, 1, 4.5],
        [540, 1, 5.8],
        [590, 1, 5.9],
        [600, 1, 6.0],
        [630, 1, 6.5],
        [660, 1, 7.0],
        [720, 1, 7.5],
        [780, 1, 8.0],
        [840, 1, 8.5],
        [900, 1, 9.0],
        [960, 1, 9.2],
        [1020, 1, 9.5],
    ],
    dtype=float,
)

y = np.array([0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1], dtype=int)

_model = LogisticRegression(random_state=42, max_iter=500)
_model.fit(X, y)


# Simple duration-only model: [total_time_spent_seconds] -> completed/not completed
_duration_X = np.array(
    [
        [1200],
        [1800],
        [2400],
        [3000],
        [3600],
        [4200],
        [4800],
        [5400],
        [6000],
        [6600],
        [7000],
        [7200],
        [7500],
        [7800],
        [8400],
        [9000],
    ],
    dtype=float,
)
_duration_y = np.array([0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1], dtype=int)
_duration_model = LogisticRegression(random_state=42, max_iter=500)
_duration_model.fit(_duration_X, _duration_y)


def predict_completion_with_confidence(time_spent, quiz_attempted, score):
    """Return ML prediction label and confidence (0-1)."""
    features = np.array([[float(time_spent), float(quiz_attempted), float(score)]], dtype=float)
    pred = int(_model.predict(features)[0])
    probs = _model.predict_proba(features)[0]
    confidence = float(probs[pred])
    status = "Completed" if pred == 1 else "Not Completed"
    return status, confidence


def evaluate_task_completion(time_spent, quiz_attempted, score, violations):
    """Strict hybrid rule logic for final completion status.

    Completed only if ALL are true:
    - time_spent >= 600 seconds
    - score >= 6 (out of 10)
    - quiz_attempted == 1 (all 10 attempted)
    - violations < 3
    """
    checks = {
        "time_ok": float(time_spent) >= 600,
        "score_ok": float(score) >= 6.0,
        "attempt_ok": int(quiz_attempted) == 1,
        "violation_ok": int(violations) < 3,
    }
    final_status = "Completed" if all(checks.values()) else "Not Completed"
    return final_status, checks


def predict_duration_completion_with_confidence(total_time_spent):
    """Simple duration-based prediction.

    Input:
    - total_time_spent in seconds

    Output:
    - status: Completed / Not Completed
    - confidence: probability of predicted class
    """
    features = np.array([[float(total_time_spent)]], dtype=float)
    pred = int(_duration_model.predict(features)[0])
    probs = _duration_model.predict_proba(features)[0]
    confidence = float(probs[pred])
    status = "Completed" if pred == 1 else "Not Completed"
    return status, confidence


# Backward-compatible existing API used in other modules.
def predict_completion(time_spent, quiz_attempt, score):
    status, _confidence = predict_completion_with_confidence(time_spent, quiz_attempt, score)
    return status
