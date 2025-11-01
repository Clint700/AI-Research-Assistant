import os
import io
from typing import List, Dict, Any
import numpy as np
from dotenv import load_dotenv
from openai import OpenAI
from pypdf import PdfReader

load_dotenv()
client = OpenAI()
EMBED_MODEL = os.getenv("EMBED_MODEL", "text-embedding-3-small")

class PaperStore:
    def __init__(self):
        self.chunks: List[Dict[str, Any]] = []  # each: {id, filename, text, embedding(np.array)}

    def add_pdf(self, file, filename: str):
        # file is a BytesIO-like uploaded file
        reader = PdfReader(io.BytesIO(file.read()))
        full_text = []
        for page in reader.pages:
            txt = page.extract_text() or ""
            full_text.append(txt)
        text = "\n".join(full_text)
        # chunk
        chunks = self._simple_chunk(text, chunk_size=900)
        # embed
        embeds = self._embed_texts(chunks)
        for chunk_text, emb in zip(chunks, embeds):
            self.chunks.append({
                "filename": filename,
                "text": chunk_text,
                "embedding": np.array(emb, dtype=np.float32),
            })

    def _simple_chunk(self, text: str, chunk_size: int = 900) -> List[str]:
        words = text.split()
        chunks = []
        cur = []
        for w in words:
            cur.append(w)
            if len(cur) >= chunk_size:
                chunks.append(" ".join(cur))
                cur = []
        if cur:
            chunks.append(" ".join(cur))
        return chunks

    def _embed_texts(self, texts: List[str]) -> List[List[float]]:
        resp = client.embeddings.create(model=EMBED_MODEL, input=texts)
        return [d.embedding for d in resp.data]

    def is_empty(self) -> bool:
        return len(self.chunks) == 0

    def search(self, query: str, k: int = 5) -> List[Dict[str, Any]]:
        if self.is_empty():
            return []
        q_emb = client.embeddings.create(model=EMBED_MODEL, input=[query]).data[0].embedding
        q = np.array(q_emb, dtype=np.float32)
        # cosine similarity
        all_embs = np.array([c["embedding"] for c in self.chunks])
        all_norm = all_embs / (np.linalg.norm(all_embs, axis=1, keepdims=True) + 1e-8)
        q_norm = q / (np.linalg.norm(q) + 1e-8)
        sims = all_norm @ q_norm
        idx = np.argsort(-sims)[:k]
        results = []
        for i in idx:
            c = self.chunks[int(i)]
            results.append({
                "filename": c["filename"],
                "text": c["text"],
                "score": float(sims[i]),
            })
        return results

def answer_question(papers: PaperStore, question: str, system_prompt: str, user_template: str) -> str:
    if papers.is_empty():
        return "No papers uploaded yet. Please upload 1–3 PDFs first."

    top_chunks = papers.search(question, k=6)
    ctx_blocks = []
    for c in top_chunks:
        ctx_blocks.append(f"[{c['filename']}] {c['text'][:1200]}")
    context = "\n\n".join(ctx_blocks)

    client_ = client
    resp = client_.chat.completions.create(
        model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        messages=[
            {"role":"system","content": system_prompt},
            {"role":"user","content": user_template.format(question=question, context=context)},
        ],
        temperature=0.2,
    )
    return resp.choices[0].message.content

def generate_lit_review(papers: PaperStore, system_prompt: str, user_template: str) -> str:
    if papers.is_empty():
        return "No papers uploaded yet. Please upload 1–3 PDFs first."

    # take more chunks for overall view
    # (in a real app you'd cluster/dedupe; here we just take top N by length)
    chunks_sorted = sorted(papers.chunks, key=lambda x: len(x["text"]), reverse=True)[:12]
    ctx_blocks = []
    for c in chunks_sorted:
        ctx_blocks.append(f"[{c['filename']}] {c['text'][:1200]}")
    context = "\n\n".join(ctx_blocks)

    resp = client.chat.completions.create(
        model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        messages=[
            {"role":"system","content": system_prompt},
            {"role":"user","content": user_template.format(context=context)},
        ],
        temperature=0.3,
    )
    return resp.choices[0].message.content