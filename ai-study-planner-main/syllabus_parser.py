import pdfplumber


def extract_text_from_upload(uploaded_file):
    if uploaded_file is None:
        return ""

    file_name = uploaded_file.name.lower()
    if file_name.endswith(".pdf"):
        text = ""
        with pdfplumber.open(uploaded_file) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
        return text

    if file_name.endswith(".txt"):
        return uploaded_file.read().decode("utf-8", errors="ignore")

    return ""


def extract_topics_from_text(text):
    if text is None:
        return []

    text = str(text)

    raw_lines = []
    for line in text.split("\n"):
        cleaned = " ".join(line.split()).strip("-•: ")
        if len(cleaned) >= 3:
            raw_lines.append(cleaned)

    topics = []
    seen = set()
    separators = [",", ";", " | ", " - "]

    for line in raw_lines:
        chunks = [line]
        for sep in separators:
            expanded = []
            for chunk in chunks:
                expanded.extend(chunk.split(sep))
            chunks = expanded

        for chunk in chunks:
            item = " ".join(chunk.split()).strip("-•:.")
            if len(item) < 3:
                continue
            key = item.lower()
            if key in seen:
                continue
            seen.add(key)
            topics.append(item)

    return topics


def extract_topics(uploaded_file):
    return extract_topics_from_text(extract_text_from_upload(uploaded_file))