import psycopg
from fastembed import TextEmbedding
from pgvector import Vector
from pgvector.psycopg import register_vector

from config import DATABASE_URL
from ingest import chunk, load_jds

MODEL_NAME = "BAAI/bge-small-en-v1.5"
_embedding_model: TextEmbedding | None = None


def embed_texts(texts: list[str]) -> list[list[float]]:
    # Reuse one local model instead of loading it for every text.
    global _embedding_model
    if _embedding_model is None:
        _embedding_model = TextEmbedding(model_name=MODEL_NAME)
    return [embedding.tolist() for embedding in _embedding_model.embed(texts)]


def connect_db():
    if not DATABASE_URL:
        raise ValueError("DATABASE_URL is missing. Add it to your .env file.")

    connection = psycopg.connect(DATABASE_URL)
    # Register lists of numbers as pgvector values for this connection.
    register_vector(connection)
    with connection.cursor() as cursor:
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS jd_chunks (
                id serial primary key,
                source text,
                chunk text,
                embedding vector(384)
            )
            """
        )
    connection.commit()
    return connection


def index_jds() -> int:
    jd_chunks = [
        (jd["source"], text_chunk)
        for jd in load_jds()
        for text_chunk in chunk(jd["text"])
    ]

    with connect_db() as connection:
        with connection.cursor() as cursor:
            # Only fill an empty index so app startup never removes stored chunks.
            cursor.execute("LOCK TABLE jd_chunks IN EXCLUSIVE MODE")
            cursor.execute("SELECT count(*) FROM jd_chunks")
            existing_count = cursor.fetchone()[0]
            if existing_count:
                return existing_count

            embeddings = embed_texts([text for _, text in jd_chunks]) if jd_chunks else []
            cursor.executemany(
                "INSERT INTO jd_chunks (source, chunk, embedding) VALUES (%s, %s, %s)",
                [
                    (source, text, Vector(embedding))
                    for (source, text), embedding in zip(jd_chunks, embeddings)
                ],
            )
    return len(jd_chunks)


def search(query: str, k: int = 3) -> list[dict[str, str]]:
    query_embedding = embed_texts([query])[0]
    with connect_db() as connection:
        with connection.cursor() as cursor:
            # Cosine distance puts the most similar chunks first.
            cursor.execute(
                """
                SELECT source, chunk
                FROM jd_chunks
                ORDER BY embedding <=> %s
                LIMIT %s
                """,
                (Vector(query_embedding), k),
            )
            return [
                {"source": source, "chunk": text}
                for source, text in cursor.fetchall()
            ]


if __name__ == "__main__":
    stored_count = index_jds()
    print(f"Stored {stored_count} chunks.")
    results = search("what should a fresher know about RAG and vector databases")
    for result in results:
        print(f"{result['source']} | {result['chunk'][:160]}")
