from sentence_transformers import SentenceTransformer


MODEL_NAME = "all-MiniLM-L6-v2"


class EmbeddingGenerator:

    def __init__(self):
        self.model = SentenceTransformer(MODEL_NAME)

    def generate_embedding(self, text: str):
        if not text or not text.strip():
            raise ValueError("Text cannot be empty")

        embedding = self.model.encode(text)

        return embedding.tolist()

    def generate_embeddings(self, texts: list[str]):
        if not texts:
            return []

        embeddings = self.model.encode(texts)

        return embeddings.tolist()