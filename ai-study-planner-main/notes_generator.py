import re
from textwrap import shorten


def _extract_sentences(raw_text):
    text = str(raw_text or "").replace("\r", "\n")
    lines = [" ".join(line.split()).strip("-• ") for line in text.split("\n") if line.strip()]
    sentences = []
    for line in lines:
        for part in re.split(r"(?<=[.!?])\s+", line):
            sentence = " ".join(part.split()).strip()
            if len(sentence) >= 20:
                sentences.append(sentence)
    return sentences


def _topic_sentences(topic, sentences):
    topic_tokens = [token for token in re.split(r"\W+", topic.lower()) if len(token) > 2]
    related = []
    for sentence in sentences:
        lowered = sentence.lower()
        if topic.lower() in lowered:
            related.append(sentence)
            continue
        if topic_tokens and any(token in lowered for token in topic_tokens):
            related.append(sentence)
    return related


def _compact(sentence, width=160):
    return shorten(" ".join(str(sentence).split()), width=width, placeholder="...")


def _normalize_topics(topics):
    cleaned = []
    seen = set()
    for topic in topics:
        if not topic:
            continue
        value = " ".join(str(topic).split()).strip("-•: ")
        if len(value) < 3:
            continue
        key = value.lower()
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(value)
    return cleaned


def generate_short_note(topic, source_text=None, fallback_sentences=None):
    topic = " ".join(str(topic).split()).strip()
    if not topic:
        return ""

    source_sentences = _extract_sentences(source_text) if source_text else []
    if source_sentences:
        related = _topic_sentences(topic, source_sentences)
    else:
        related = []

    if not related and fallback_sentences:
        related = list(fallback_sentences)

    definition = _compact(related[0]) if related else f"{topic} is an important concept from your notes."
    points = []
    for sentence in related[1:5]:
        compact = _compact(sentence)
        if compact not in points:
            points.append(compact)

    while len(points) < 3:
        points.append(f"Revise one key point of {topic} from your uploaded notes.")

    return "\n".join(
        [
            f"Definition: {definition}",
            "Key Points:",
            f"- {points[0]}",
            f"- {points[1]}",
            f"- {points[2]}",
            f"Summary: Revise {topic} using these points from your uploaded notes.",
        ]
    )


def generate_notes_for_topics(topics, source_text=None):
    topic_list = _normalize_topics(topics)
    fallback_sentences = _extract_sentences(source_text)[:6] if source_text else []
    return {
        topic: generate_short_note(topic, source_text=source_text, fallback_sentences=fallback_sentences)
        for topic in topic_list
    }


def generate_notes_from_content(raw_text, max_topics=8):
    lines = [line.strip("-• ") for line in str(raw_text).splitlines() if len(line.strip()) > 3]
    topics = _normalize_topics(lines[:max_topics])
    return generate_notes_for_topics(topics, source_text=raw_text)