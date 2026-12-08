from typing import List, Dict, Any


class Chunk:
    def __init__(self, content: str, chunk_index: int, token_count: int, metadata: Dict[str, Any]):
        self.content = content
        self.chunk_index = chunk_index
        self.token_count = token_count
        self.metadata = metadata

    def to_dict(self) -> Dict[str, Any]:
        return {
            "content": self.content,
            "chunk_index": self.chunk_index,
            "token_count": self.token_count,
            "metadata": self.metadata,
        }


class SemanticChunker:
    def __init__(
        self,
        chunk_size_tokens: int = 400,
        chunk_overlap_tokens: int = 50,
        chars_per_token: int = 4,
    ):
        self.chunk_size_chars = chunk_size_tokens * chars_per_token
        self.overlap_chars = chunk_overlap_tokens * chars_per_token
        self.chars_per_token = chars_per_token

    def chunk_document(
        self,
        text: str,
        document_title: str = "",
        extra_metadata: Dict[str, Any] = None,
    ) -> List[Chunk]:
        """Split text into semantically cohesive, overlapping chunks."""
        extra_metadata = extra_metadata or {}
        if not text or not text.strip():
            return []

        # Split into natural paragraphs / sections
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
        raw_blocks: List[str] = []

        # If a single paragraph exceeds chunk size, split by sentences
        for para in paragraphs:
            if len(para) <= self.chunk_size_chars:
                raw_blocks.append(para)
            else:
                sentences = [s.strip() for s in para.replace(".\n", ". ").split(". ") if s.strip()]
                current_block = ""
                for sent in sentences:
                    if len(current_block) + len(sent) + 2 <= self.chunk_size_chars:
                        current_block = (current_block + ". " + sent).strip(". ")
                    else:
                        if current_block:
                            raw_blocks.append(current_block + ".")
                        current_block = sent
                if current_block:
                    raw_blocks.append(current_block + ("." if not current_block.endswith(".") else ""))

        # Assemble blocks into windowed chunks with overlap
        chunks: List[Chunk] = []
        current_chunk_text = ""
        current_heading = ""
        chunk_idx = 0

        for block in raw_blocks:
            # Check if block is a heading (Markdown heading or uppercase title)
            if block.startswith("#") or (len(block) < 60 and block.isupper()):
                current_heading = block.lstrip("#").strip()

            if not current_chunk_text:
                current_chunk_text = block
            elif len(current_chunk_text) + len(block) + 2 <= self.chunk_size_chars:
                current_chunk_text += "\n\n" + block
            else:
                # Store current chunk
                tokens = max(1, len(current_chunk_text) // self.chars_per_token)
                meta = {
                    **extra_metadata,
                    "document_title": document_title,
                    "heading": current_heading,
                }
                chunks.append(Chunk(current_chunk_text, chunk_idx, tokens, meta))
                chunk_idx += 1

                # Calculate overlap carry-forward
                if len(current_chunk_text) > self.overlap_chars:
                    overlap_snippet = current_chunk_text[-self.overlap_chars:]
                    # Try to break at a newline or space
                    split_idx = max(overlap_snippet.rfind("\n"), overlap_snippet.rfind(" "))
                    if split_idx != -1:
                        overlap_snippet = overlap_snippet[split_idx:].strip()
                    current_chunk_text = overlap_snippet + "\n\n" + block
                else:
                    current_chunk_text = block

        if current_chunk_text:
            tokens = max(1, len(current_chunk_text) // self.chars_per_token)
            meta = {
                **extra_metadata,
                "document_title": document_title,
                "heading": current_heading,
            }
            chunks.append(Chunk(current_chunk_text, chunk_idx, tokens, meta))

        return chunks
