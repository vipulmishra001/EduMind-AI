"""Coordinates upload ingestion, retrieval, and grounded answer generation."""

import os
import re

from rag.document_processor import chunk_pages, extract_document
from rag.embeddings import embed_documents, embed_query
from rag.vector_store import VectorStore
from services.ai_service import AIServiceError, generate_with_gemini, get_config

ALLOWED_EXTENSIONS = {"pdf", "txt"}
MAX_UPLOADED_TEXT_CHARS = 30000


class RAGServiceError(Exception):
    """Friendly RAG-specific error."""


def _sanitize_filename(raw_name):
    base = os.path.basename((raw_name or "").strip())
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._")
    return cleaned


def _max_file_bytes():
    try:
        mb = int(get_config("MAX_UPLOAD_SIZE_MB", "10") or "10")
    except ValueError:
        mb = 10
    return mb * 1024 * 1024


class StudySession:
    """Per-session document store and FAISS index (safe for multi-user Streamlit & Flask)."""

    def __init__(self):
        self.store = VectorStore()
        self.document = None

    def get_document(self):
        return self.document

    def get_status(self):
        if self.document is None:
            return None
        return {
            "filename": self.document["filename"],
            "pages": self.document["pages"],
            "chunks": self.document["chunks"],
            "char_count": self.document["char_count"],
        }

    def clear(self):
        self.store.clear()
        self.document = None

    def get_relevant_context(self, query, top_k=4):
        if self.store.index is None or not query or not query.strip():
            return ""
        try:
            chunks = self.store.search(embed_query(query), top_k=top_k)
        except Exception:
            return ""
        return "\n\n".join(f"[Source: {chunk['filename']}, page {chunk['page']}]\n{chunk['text']}" for chunk in chunks)

    def process_bytes(self, raw_filename, file_bytes):
        filename = _sanitize_filename(raw_filename)
        extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        if not filename or extension not in ALLOWED_EXTENSIONS:
            raise RAGServiceError("Please upload a PDF or TXT study file.")
        if not file_bytes:
            raise RAGServiceError("Your study material appears to be empty.")
        if len(file_bytes) > _max_file_bytes():
            raise RAGServiceError("That file is too large. Please upload a file smaller than 10 MB.")
        try:
            pages = extract_document(file_bytes, filename)
        except ValueError as exc:
            raise RAGServiceError(str(exc)) from exc
        chunks = chunk_pages(pages, filename)
        if not chunks:
            raise RAGServiceError("Your study material appears to be empty.")
        full_text = "\n\n".join(f"[Page {page}]\n{text}" for text, page in pages if text.strip())
        try:
            embeddings = embed_documents([chunk["text"] for chunk in chunks])
            self.store.clear_and_add(embeddings, chunks)
        except Exception as exc:
            if isinstance(exc, (RAGServiceError, AIServiceError)):
                raise
            raise RAGServiceError("The study material could not be indexed. Please try again.") from exc
        self.document = {
            "filename": filename,
            "pages": len(pages),
            "chunks": len(chunks),
            "char_count": len(full_text),
            "full_text": full_text,
        }
        return self.get_status()

    def ask(self, question):
        if self.store.index is None:
            raise RAGServiceError("Please upload study material before asking a question.")
        try:
            chunks = self.store.search(embed_query(question), top_k=4)
        except AIServiceError:
            raise
        except Exception as exc:
            raise RAGServiceError("Relevant study material could not be retrieved. Please try again.") from exc
        if not chunks:
            raise RAGServiceError("No relevant study material was found. Please upload your notes again.")
        context = "\n\n".join(f"[Source: {chunk['filename']}, page {chunk['page']}]\n{chunk['text']}" for chunk in chunks)
        prompt = f"""Study material context:\n{context}\n\nQuestion:\n{question}\n\nAnswer based only on the provided study material."""
        answer = generate_with_gemini(
            prompt,
            "You are a study assistant. Answer only using the supplied study material. Do not invent facts. "
            "If the answer is not supported by the context, clearly say it was not found in the provided study material. "
            "Use concise, student-friendly language.",
            1500,
            0.2,
        )
        sources, seen = [], set()
        for chunk in chunks:
            key = (chunk["filename"], chunk["page"])
            if key not in seen:
                sources.append({"filename": chunk["filename"], "page": chunk["page"]})
                seen.add(key)
        return {"answer": answer, "sources": sources}


_default_session = StudySession()
store = _default_session.store


def get_current_document():
    return _default_session.get_document()


def get_document_status():
    return _default_session.get_status()


def clear_document():
    _default_session.clear()


def get_relevant_context(query, top_k=4):
    return _default_session.get_relevant_context(query, top_k=top_k)


def process_upload(uploaded_file):
    return _default_session.process_bytes(uploaded_file.filename, uploaded_file.read())


def ask_question(question):
    return _default_session.ask(question)
