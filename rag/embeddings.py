"""Gemini embedding helpers shared by document ingestion and search."""

import logging
import numpy as np
from google.genai import types

from services.ai_service import AIServiceError, get_config, get_gemini_client

logger = logging.getLogger(__name__)
EMBED_BATCH_SIZE = 50


def embed_texts(texts, task_type):
    try:
        client = get_gemini_client()
        embedding_model = get_config("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001") or "gemini-embedding-001"
        vectors = []
        for start in range(0, len(texts), EMBED_BATCH_SIZE):
            batch = texts[start:start + EMBED_BATCH_SIZE]
            response = client.models.embed_content(
                model=embedding_model, contents=batch,
                config=types.EmbedContentConfig(task_type=task_type),
            )
            batch_vectors = [embedding.values for embedding in response.embeddings]
            if len(batch_vectors) != len(batch):
                raise ValueError("Embedding count did not match input count")
            vectors.extend(batch_vectors)
        return np.asarray(vectors, dtype="float32")
    except AIServiceError:
        raise
    except Exception as exc:
        logger.exception("Embedding request failed: %s", type(exc).__name__)
        raise AIServiceError("Study material embeddings could not be created. Please try again.") from exc


def embed_documents(texts):
    return embed_texts(texts, "RETRIEVAL_DOCUMENT")


def embed_query(question):
    return embed_texts([question], "RETRIEVAL_QUERY")[0]
