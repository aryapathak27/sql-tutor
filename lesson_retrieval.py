from sentence_transformers import SentenceTransformer

from lesson_embeddings import MODEL_NAME, embed_lessons
from lesson_loader import load_lessons


def rank_lessons(question, model, lessons, lesson_vectors):
    question_vector = model.encode(question, normalize_embeddings=True)
    scores = lesson_vectors @ question_vector

    ranked = sorted(
        zip(lessons, scores),
        key=lambda item: item[1],
        reverse=True,
    )
    return ranked


if __name__ == "__main__":
    lessons = load_lessons()
    model = SentenceTransformer(MODEL_NAME)
    lesson_vectors = embed_lessons(model, lessons)

    question = "Which products cost more than 500? Show the highest prices first."
    print(f"Question: {question}\n")

    for lesson, score in rank_lessons(question, model, lessons, lesson_vectors):
        print(f"{score:.3f}  {lesson['title']}")