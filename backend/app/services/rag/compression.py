import html
from typing import Any, Dict, List, Tuple

from app.services.security.injection_detector import injection_detector


class ContextCompressor:
    @staticmethod
    def compress_and_format(chunks: List[Dict[str, Any]]) -> Tuple[str, List[Dict[str, Any]]]:
        """Deduplicate sentences, isolate untrusted retrieved text against indirect injection, and build citations."""
        if not chunks:
            return "", []

        seen_sentences = set()
        formatted_blocks = []
        citations = []

        for idx, chunk in enumerate(chunks):
            raw_title = str(chunk.get("document_title", "Document"))
            safe_title_attr = html.escape(raw_title, quote=True)
            chunk_idx = chunk.get("chunk_index", idx)
            content = injection_detector.sanitize_untrusted_text(
                str(chunk.get("content", "")).strip()
            )

            cleaned_sentences = []
            for sentence in content.split(". "):
                clean_s = sentence.strip()
                s_key = clean_s.lower()
                if len(clean_s) > 20:
                    if s_key in seen_sentences:
                        continue
                    seen_sentences.add(s_key)
                cleaned_sentences.append(clean_s)

            chunk_body = ". ".join(cleaned_sentences)
            if not chunk_body:
                continue

            block = f"""<document index="{idx + 1}" title="{safe_title_attr}" chunk_id="{chunk_idx}">
{chunk_body}
</document>"""
            formatted_blocks.append(block)

            citations.append({
                "document_title": raw_title,
                "chunk_index": chunk_idx,
                "source_url": chunk.get("metadata", {}).get("source_url"),
                "snippet": chunk_body[:200] + ("..." if len(chunk_body) > 200 else ""),
            })

        xml_output = "<retrieved_context>\n" + "\n\n".join(formatted_blocks) + "\n</retrieved_context>"
        return xml_output, citations


context_compressor = ContextCompressor()
