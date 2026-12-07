from sentence_transformers import SentenceTransformer

from lesson_loader import load_lessons


MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"


def embed_lessons(model, lessons):
    passages = [
        f"{lesson['title']}\n{lesson['text']}"
        for lesson in lessons
    ]
    return model.encode(passages, normalize_embeddings=True)


if __name__ == "__main__":
    lessons = load_lessons()
    model = SentenceTransformer(MODEL_NAME)
    vectors = embed_lessons(model, lessons)

    print(f"Lessons embedded: {len(lessons)}")
    print(f"Embedding shape: {vectors.shape}")