import random
import re
from collections import Counter
from textwrap import shorten


STOPWORDS = {
    "the", "and", "for", "with", "from", "that", "this", "into", "your", "about", "have", "has",
    "had", "are", "was", "were", "been", "their", "there", "than", "then", "when", "where", "which",
    "what", "will", "would", "should", "could", "can", "may", "might", "using", "used", "use", "between",
    "under", "over", "after", "before", "during", "through", "into", "each", "such", "also", "only", "very",
}


def generate_quiz_question(subject, source_text, topics):
    pool = []
    for topic in topics[:10]:
        pool.extend(
            [
                {
                    "question": f"Define {topic} in your own words.",
                    "keywords": topic.lower().split()[:2] or [topic.lower()],
                },
                {
                    "question": f"Write two key points of {topic} in {subject}.",
                    "keywords": ["key", "point", topic.lower().split()[0]],
                },
                {
                    "question": f"Give one example related to {topic}.",
                    "keywords": ["example", topic.lower().split()[0]],
                },
            ]
        )

    if not pool:
        words = [w.strip(".,") for w in source_text.split() if len(w) > 4]
        seed = random.choice(words) if words else subject
        pool = [
            {
                "question": f"Explain the concept of {seed} in {subject}.",
                "keywords": [seed.lower(), subject.lower()],
            }
        ]

    return random.choice(pool)


def score_quiz_answer(answer, keywords):
    if not answer or not answer.strip():
        return 0, False

    answer_text = answer.lower()
    hit_count = sum(1 for keyword in keywords if keyword in answer_text)

    # Mix keyword match and response length for a simple offline score.
    length_bonus = min(len(answer.split()) * 2, 40)
    keyword_score = min(hit_count * 20, 60)
    score = min(keyword_score + length_bonus, 100)
    return score, True


def _build_mcq_options(topic, subject, pool):
    correct_answer = f"{topic}: A key concept in {subject}"
    distractors = []

    fallback_distractors = [
        f"{topic}: A completely unrelated idea",
        f"{topic}: A numerical formula only",
        f"{topic}: A historical event",
        f"{topic}: A random example",
    ]

    candidate_pool = [item for item in pool if item and item.lower() != topic.lower()]
    random.shuffle(candidate_pool)

    for candidate in candidate_pool:
        distractor = f"{candidate}: A key concept in {subject}"
        if distractor != correct_answer and distractor not in distractors:
            distractors.append(distractor)
        if len(distractors) == 3:
            break

    for item in fallback_distractors:
        if len(distractors) == 3:
            break
        if item not in distractors:
            distractors.append(item)

    options = [correct_answer] + distractors[:3]
    random.shuffle(options)
    return options, correct_answer


def generate_10_mcq_questions(subject, source_text, topics):
    """Backward-compatible wrapper that returns a flat list of 10 MCQs."""
    grouped = generate_mcqs_by_topic(
        subject=subject,
        source_text=source_text,
        topics=topics,
        questions_per_topic=5,
    )
    flat = flatten_mcqs(grouped)
    if len(flat) >= 10:
        return flat[:10]
    if not flat:
        return []
    while len(flat) < 10:
        flat.append(dict(flat[len(flat) % len(flat)]))
    return flat


def _normalize_topics(topics):
    cleaned = []
    seen = set()
    for topic in topics or []:
        value = " ".join(str(topic or "").split()).strip("-•:. ")
        if len(value) < 3:
            continue
        key = value.lower()
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(value)
    return cleaned


def _extract_sentences(source_text):
    text = str(source_text or "")
    text = text.replace("\r", "\n")
    lines = [line.strip() for line in text.split("\n") if line.strip()]

    sentences = []
    for line in lines:
        for part in re.split(r"(?<=[.!?])\s+", line):
            sentence = " ".join(part.split()).strip("-• ")
            if len(sentence) >= 20:
                sentences.append(sentence)
    return sentences


def _topic_sentences(topic, sentences):
    topic_parts = [p for p in re.split(r"\W+", topic.lower()) if len(p) > 2]
    related = []
    for sentence in sentences:
        lowered = sentence.lower()
        if topic.lower() in lowered:
            related.append(sentence)
            continue
        if topic_parts and any(part in lowered for part in topic_parts):
            related.append(sentence)
    return related


def _safe_statement(text, max_len=150):
    return shorten(" ".join(str(text).split()), width=max_len, placeholder="...")


def _summarize_sentence(sentence, topic="", max_len=150):
    text = _safe_statement(sentence, max_len=max_len)
    if topic:
        text = re.sub(rf"^{re.escape(topic)}\s*[:\-]\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"^(according to|from|in|on) your notes[,\s:]*", "", text, flags=re.IGNORECASE)
    return text.strip() or _safe_statement(sentence, max_len=max_len)


def _make_summary_question(topic):
    return f"Which statement best summarizes the notes about {topic}?"


def _make_evidence_question(topic):
    return f"Which statement from your uploaded notes about {topic} is correct?"


def _make_keyword_question(topic, sentence, answer_token):
    pattern = re.compile(rf"\b{re.escape(answer_token)}\b", re.IGNORECASE)
    blanked = pattern.sub("_____", sentence, count=1)
    return f"Which key term completes the note-based statement about {topic}? {_safe_statement(blanked, max_len=180)}"


def _make_application_question(topic, sentence, difficulty="Medium"):
    summary = _summarize_sentence(sentence, topic)
    if difficulty == "Easy":
        return f"A student is reviewing {topic}. Which classroom example best matches the idea in the notes?"
    if difficulty == "Medium":
        return f"A student sees a new situation related to {topic}. Which option best applies the idea from the notes?"
    return f"A student must use the idea of {topic} in a new problem. Which option best applies the notes most accurately?"


def _difficulty_for_mode(question_mode, is_challenge=False):
    if is_challenge:
        return "Hard"
    if question_mode == 0:
        return "Easy"
    if question_mode in {1, 2}:
        return "Medium"
    return "Hard"


def _build_application_options(topic, evidence, related_pool, global_pool, keyword_pool, sentence_hint=None):
    hint = sentence_hint or evidence
    correct = _summarize_sentence(hint, topic)
    distractor_pool = [_summarize_sentence(item, topic) for item in related_pool if item != hint]
    distractor_pool.extend(_summarize_sentence(item, topic) for item in global_pool if item != hint)
    distractor_pool.extend(keyword_pool)
    options, correct = _build_options(correct, distractor_pool)
    return options, correct


def _split_reason_clause(sentence):
    match = re.search(r"\bbecause\b", sentence, flags=re.IGNORECASE)
    if not match:
        return None, None
    before = sentence[:match.start()].strip(" -:,.")
    after = sentence[match.end():].strip(" -:,.")
    if not before or not after:
        return None, None
    return before, after


def _pick_key_term(tokens, topic, keyword_frequency=None):
    topic_words = {part.lower() for part in re.split(r"\W+", topic) if len(part) > 2}
    candidates = [token for token in tokens if token.lower() not in topic_words]
    if not candidates:
        candidates = list(tokens)
    if not candidates:
        return ""

    def sort_key(token):
        freq = keyword_frequency.get(token.lower(), 0) if keyword_frequency else 0
        return (freq, len(token), token.lower())

    return max(candidates, key=sort_key)


def _build_options(correct_sentence, distractor_pool):
    correct = _safe_statement(correct_sentence)
    distractors = []

    pool = [item for item in distractor_pool if item and _safe_statement(item) != correct]
    random.shuffle(pool)
    for item in pool:
        candidate = _safe_statement(item)
        if candidate not in distractors:
            distractors.append(candidate)
        if len(distractors) == 3:
            break

    while len(distractors) < 3:
        fallback = "This statement is not supported by the uploaded notes."
        if fallback not in distractors:
            distractors.append(fallback)

    options = [correct] + distractors[:3]
    random.shuffle(options)
    return options, correct


def _candidate_keywords(sentence):
    words = re.findall(r"[A-Za-z][A-Za-z0-9-]*", sentence)
    candidates = []
    for word in words:
        lowered = word.lower()
        if lowered in STOPWORDS:
            continue
        if len(word) < 4:
            continue
        candidates.append(word)
    return candidates


def _make_cloze_question(topic, sentence, answer_token):
    pattern = re.compile(rf"\b{re.escape(answer_token)}\b", re.IGNORECASE)
    blanked = pattern.sub("_____", sentence, count=1)
    prompt = f"From your notes on {topic}, complete the missing term: {_safe_statement(blanked, max_len=180)}"
    return prompt


def _build_word_options(correct, sentence, keyword_pool):
    sentence_words = {w.lower() for w in re.findall(r"[A-Za-z][A-Za-z0-9-]*", sentence)}
    distractors = []
    for candidate in keyword_pool:
        if candidate.lower() == correct.lower():
            continue
        if candidate.lower() in sentence_words:
            continue
        if candidate not in distractors:
            distractors.append(candidate)
        if len(distractors) == 3:
            break

    if len(distractors) < 3:
        generic = ["None", "Always", "Never", "Optional", "Random"]
        for item in generic:
            if item.lower() != correct.lower() and item not in distractors:
                distractors.append(item)
            if len(distractors) == 3:
                break

    options = [correct] + distractors[:3]
    random.shuffle(options)
    return options


def generate_mcqs_by_topic(subject, source_text, topics, questions_per_topic=5, max_topics=8):
    """
    Generate note-based MCQ questions that focus on understanding,
    key details, and evidence from the uploaded content.
    """
    per_topic = max(5, min(10, int(questions_per_topic)))
    sentences = _extract_sentences(source_text)

    normalized_topics = _normalize_topics(topics)
    if not normalized_topics:
        fallback_topics = []
        for sentence in sentences[:max_topics]:
            words = [w for w in re.split(r"\W+", sentence) if len(w) > 4]
            if words:
                fallback_topics.append(words[0].title())
        normalized_topics = _normalize_topics(fallback_topics)

    normalized_topics = normalized_topics[:max_topics]

    grouped = {
        "subject": subject,
        "format": "mcq",
        "questions_per_topic": per_topic,
        "topics": [],
        "challenge_questions": [],
    }

    global_sentence_pool = sentences[:]
    if not global_sentence_pool:
        global_sentence_pool = [f"{subject} is an important subject from the uploaded notes."]

    keyword_pool = []
    for sentence in global_sentence_pool:
        keyword_pool.extend(_candidate_keywords(sentence))
    keyword_pool = list(dict.fromkeys(keyword_pool))
    keyword_frequency = Counter(token.lower() for token in keyword_pool)

    for topic in normalized_topics:
        related = _topic_sentences(topic, sentences)
        if not related:
            related = global_sentence_pool[:]

        topic_questions = []
        for q_index in range(per_topic):
            evidence = related[q_index % len(related)]
            question_mode = q_index % 5
            difficulty = _difficulty_for_mode(question_mode)

            if question_mode == 0:
                question_text = _make_application_question(topic, evidence, difficulty="Easy")
                options, correct = _build_application_options(topic, evidence, related, global_sentence_pool, keyword_pool)
            elif question_mode == 1:
                question_text = _make_application_question(topic, evidence, difficulty="Medium")
                options, correct = _build_application_options(topic, evidence, related, global_sentence_pool, keyword_pool)
            elif question_mode == 2:
                reason_before, reason_after = _split_reason_clause(evidence)
                if reason_before and reason_after:
                    question_text = f"A student notices {reason_before}. What is the best application of the idea from your notes?"
                    options, correct = _build_application_options(topic, evidence, related, global_sentence_pool, keyword_pool, sentence_hint=reason_after)
                else:
                    question_text = f"A student needs to use {topic} to solve a new situation. Which option best fits the notes?"
                    options, correct = _build_application_options(topic, evidence, related, global_sentence_pool, keyword_pool)
            else:
                connection_source = related[(q_index + 1) % len(related)] if related else evidence
                question_text = f"If a student changes one detail in a situation, which outcome would still fit the idea of {topic} from the notes?"
                options, correct = _build_application_options(
                    topic,
                    evidence,
                    related,
                    global_sentence_pool,
                    keyword_pool,
                    sentence_hint=connection_source,
                )

            if question_mode == 4:
                difficulty = "Hard"

            if question_mode == 4:
                question_text = f"If a student changes one detail in a situation, which outcome would still fit the idea of {topic} from the notes?"
            elif question_mode == 3:
                answer_token = _pick_key_term(_candidate_keywords(evidence), topic, keyword_frequency)
                if not answer_token:
                    answer_token = _pick_key_term(keyword_pool, topic, keyword_frequency) or topic.split()[0]
                question_text = f"A student is applying {topic} in a new problem. Which key idea from the notes is most relevant?"
                options = _build_word_options(answer_token, evidence, keyword_pool)
                correct = answer_token
            else:
                difficulty = _difficulty_for_mode(question_mode)

            correct_option = ["A", "B", "C", "D"][options.index(correct)]
            topic_questions.append(
                {
                    "question": question_text,
                    "options": options,
                    "correct_answer": correct,
                    "correct_option": correct_option,
                    "topic": topic,
                    "source_evidence": evidence,
                    "difficulty": difficulty,
                    "question_type": "Application",
                }
            )

        grouped["topics"].append({"topic": topic, "questions": topic_questions})

    challenge_seeds = list(normalized_topics)
    if len(challenge_seeds) < 3:
        for sentence in global_sentence_pool:
            words = [word for word in re.split(r"\W+", sentence) if len(word) > 4]
            if not words:
                continue
            fallback_topic = words[0].title()
            if fallback_topic not in challenge_seeds:
                challenge_seeds.append(fallback_topic)
            if len(challenge_seeds) >= 3:
                break
    if not challenge_seeds:
        challenge_seeds = [subject]

    challenge_seeds = challenge_seeds[:5]
    while len(challenge_seeds) < 3:
        challenge_seeds.append(subject)

    for challenge_index, topic in enumerate(challenge_seeds):
        related = _topic_sentences(topic, sentences)
        evidence = related[challenge_index % len(related)] if related else global_sentence_pool[challenge_index % len(global_sentence_pool)]
        answer_text = _summarize_sentence(evidence, topic)
        question_text = _make_application_question(topic, evidence, difficulty="Hard")

        option_pool = [_summarize_sentence(item, topic) for item in global_sentence_pool if item != evidence]
        option_pool.extend(_summarize_sentence(item, topic) for item in related if item != evidence)
        options, correct = _build_options(answer_text, option_pool)

        grouped["challenge_questions"].append(
            {
                "question": question_text,
                "options": options,
                "correct_answer": correct,
                "correct_option": ["A", "B", "C", "D"][options.index(correct)],
                "topic": topic,
                "source_evidence": evidence,
                "difficulty": "Hard",
                "is_challenge": True,
                "question_type": "Exercise",
            }
        )

    return grouped


def flatten_mcqs(grouped_mcqs):
    flat = []
    for topic_block in grouped_mcqs.get("topics", []):
        for question in topic_block.get("questions", []):
            flat.append(question)
    for question in grouped_mcqs.get("challenge_questions", []):
        flat.append(question)
    return flat


def select_quiz_questions(grouped_mcqs, limit=5):
    main_questions = []
    for topic_block in grouped_mcqs.get("topics", []):
        main_questions.extend(topic_block.get("questions", []))

    exercise_questions = list(grouped_mcqs.get("challenge_questions", []))
    selected = []
    main_index = 0
    exercise_index = 0

    while len(selected) < limit and (main_index < len(main_questions) or exercise_index < len(exercise_questions)):
        if main_index < len(main_questions):
            selected.append(main_questions[main_index])
            main_index += 1
        if len(selected) >= limit:
            break
        if exercise_index < len(exercise_questions):
            selected.append(exercise_questions[exercise_index])
            exercise_index += 1

    return selected[:limit]


def mcqs_to_table_rows(grouped_mcqs):
    rows = []
    for topic_block in grouped_mcqs.get("topics", []):
        topic = topic_block.get("topic", "")
        for idx, question in enumerate(topic_block.get("questions", []), start=1):
            options = question.get("options", ["", "", "", ""])
            padded = options + [""] * max(0, 4 - len(options))
            rows.append(
                {
                    "Topic": topic,
                    "Question No": idx,
                    "Question": question.get("question", ""),
                    "Difficulty": question.get("difficulty", "Medium"),
                    "Question Type": question.get("question_type", "Application"),
                    "Option A": padded[0],
                    "Option B": padded[1],
                    "Option C": padded[2],
                    "Option D": padded[3],
                    "Correct Option": question.get("correct_option", ""),
                    "Correct Answer": question.get("correct_answer", ""),
                }
            )
    for idx, question in enumerate(grouped_mcqs.get("challenge_questions", []), start=1):
        options = question.get("options", ["", "", "", ""])
        padded = options + [""] * max(0, 4 - len(options))
        rows.append(
            {
                "Topic": question.get("topic", ""),
                "Question No": idx,
                "Question": question.get("question", ""),
                "Difficulty": question.get("difficulty", "Hard"),
                "Question Type": question.get("question_type", "Exercise"),
                "Option A": padded[0],
                "Option B": padded[1],
                "Option C": padded[2],
                "Option D": padded[3],
                "Correct Option": question.get("correct_option", ""),
                "Correct Answer": question.get("correct_answer", ""),
            }
        )
    return rows
