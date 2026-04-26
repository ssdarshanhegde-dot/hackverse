import random


def generate_test(topic):
    questions = [
        f"Define {topic} in 2 to 3 lines.",
        f"Write three key points of {topic}.",
        f"Give one practical or exam-oriented example of {topic}.",
        f"Why is {topic} important in this subject?",
        f"Differentiate {topic} from a related concept you know.",
    ]

    return {
        "question": random.choice(questions),
        "answer": "Model answer will vary by topic",
    }


def score_answer(answer_text):
    if not answer_text or not answer_text.strip():
        return 0, False

    words = len(answer_text.strip().split())
    if words < 6:
        return 40, True
    if words < 20:
        return 70, True
    return 90, True