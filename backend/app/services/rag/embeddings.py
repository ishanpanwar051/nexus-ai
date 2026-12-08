import hashlib
import json
import math
import random
from typing import List, Optional
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from app.core.config import settings
from app.core.logging import logger
from app.core.redis import get_cache


class EmbeddingService:
    def __init__(self):
        self.dimension = settings.EMBEDDING_DIMENSION
        self.model = settings.EMBEDDING_MODEL

    @staticmethod
    def _hash_text(text: str) -> str:
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    def _deterministic_mock_embedding(self, text: str) -> List[float]:
        """Generate high-fidelity, deterministic normalized unit vector for offline/testing."""
        h = hashlib.sha256(text.encode("utf-8")).digest()
        # Seed pseudo-random generator with text hash
        seed = int.from_bytes(h[:8], byteorder="big")
        rng = random.Random(seed)
        
        # Also give extra weight to word tokens to capture basic keyword similarity
        words = set(re_words for re_words in text.lower().split() if len(re_words) > 3)
        
        vec = [rng.gauss(0.0, 1.0) for _ in range(self.dimension)]
        for w in words:
            w_seed = int.from_bytes(hashlib.md5(w.encode()).digest()[:4], "big")
            w_idx = w_seed % self.dimension
            vec[w_idx] += 2.5

        # L2 Normalize
        norm = math.sqrt(sum(x * x for x in vec)) or 1.0
        return [round(x / norm, 6) for x in vec]

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def _call_openai_embeddings(self, texts: List[str]) -> List[List[float]]:
        api_key = settings.LLM_API_KEY or settings.OPENAI_API_KEY
        url = "https://api.openai.com/v1/embeddings"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "input": texts,
            "encoding_format": "float",
        }
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
            return [item["embedding"] for item in data["data"]]

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def _call_gemini_embeddings(self, texts: List[str]) -> List[List[float]]:
        api_key = settings.LLM_API_KEY or settings.GEMINI_API_KEY
        url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-embedding-001:embedContent"
        results: List[List[float]] = []
        async with httpx.AsyncClient(timeout=30.0) as client:
            for text in texts:
                payload = {
                    "model": "models/gemini-embedding-001",
                    "content": {"parts": [{"text": text}]},
                    "outputDimensionality": self.dimension,
                }
                resp = await client.post(
                    url,
                    json=payload,
                    headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
                )
                resp.raise_for_status()
                data = resp.json()
                results.append(data["embedding"]["values"])
        return results

    async def get_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Batch embedding generation with caching and fallback."""
        if not texts:
            return []

        cache = await get_cache()
        embeddings: List[Optional[List[float]]] = [None] * len(texts)
        uncached_indices: List[int] = []
        uncached_texts: List[str] = []

        # Check cache
        for idx, text in enumerate(texts):
            thash = self._hash_text(text)
            cache_key = f"embed:{self.model}:{thash}"
            cached_val = await cache.get(cache_key)
            if cached_val:
                try:
                    embeddings[idx] = json.loads(cached_val)
                except Exception:
                    uncached_indices.append(idx)
                    uncached_texts.append(text)
            else:
                uncached_indices.append(idx)
                uncached_texts.append(text)

        # Generate embeddings for uncached texts
        if uncached_texts:
            provider = (settings.LLM_PROVIDER or "openai").strip().lower()
            gemini_key = settings.LLM_API_KEY or settings.GEMINI_API_KEY
            openai_key = settings.LLM_API_KEY or settings.OPENAI_API_KEY
            has_gemini = bool(gemini_key and not gemini_key.startswith(("mock", "your_")))
            has_openai = bool(openai_key and not openai_key.startswith(("mock", "your_")))

            if settings.USE_MOCK_LLM or (provider == "gemini" and not has_gemini) or (provider != "gemini" and not has_openai):
                new_embeddings = [self._deterministic_mock_embedding(t) for t in uncached_texts]
            elif provider == "gemini":
                try:
                    new_embeddings = await self._call_gemini_embeddings(uncached_texts)
                except Exception as e:
                    logger.warning("Gemini Embedding API failed, falling back to mock provider.", error=str(e))
                    new_embeddings = [self._deterministic_mock_embedding(t) for t in uncached_texts]
            else:
                try:
                    new_embeddings = await self._call_openai_embeddings(uncached_texts)
                except Exception as e:
                    logger.warning("OpenAI Embedding API failed, falling back to mock provider.", error=str(e))
                    new_embeddings = [self._deterministic_mock_embedding(t) for t in uncached_texts]

            # Populate cache and results
            for idx_in_uncached, original_idx in enumerate(uncached_indices):
                emb = new_embeddings[idx_in_uncached]
                embeddings[original_idx] = emb
                thash = self._hash_text(texts[original_idx])
                cache_key = f"embed:{self.model}:{thash}"
                await cache.set(cache_key, json.dumps(emb), ex=86400 * 7)  # 7-day TTL

        return [e for e in embeddings if e is not None]

    async def get_embedding(self, text: str) -> List[float]:
        res = await self.get_embeddings([text])
        return res[0]


embedding_service = EmbeddingService()
