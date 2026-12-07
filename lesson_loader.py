from pathlib import Path


KNOWLEDGE_DIR = Path(__file__).resolve().parent / "knowledge"


def load_lessons():
    """Read each Markdown lesson as a separate passage."""
    lessons = []

    for path in sorted(KNOWLEDGE_DIR.glob("*.md")):
        text = path.read_text(encoding="utf-8")

        # Each lesson starts on a new line with a level-two heading.
        sections = ("\n" + text).split("\n## ")[1:]

        for section in sections:
            title, _, body = section.partition("\n")

            if not title.strip() or not body.strip():
                raise ValueError(f"Incomplete lesson in {path.name}: {title!r}")

            lessons.append({
                "title": title.strip(),
                "source": path.name,
                "text": body.strip(),
            })

    return lessons


if __name__ == "__main__":
    lessons = load_lessons()
    print(f"Loaded {len(lessons)} lessons")

    for lesson in lessons:
        print(f"- {lesson['title']} [{lesson['source']}]")