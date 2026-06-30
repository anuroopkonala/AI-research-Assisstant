import re
from schemas.scraped_document import ScrapedDocument
from schemas.knowledge import DocumentChunk
from utils.hash_utils import generate_hash


def chunk_document(
    doc: ScrapedDocument,
    target_words: int = 350,
    overlap_words: int = 50,
) -> list[DocumentChunk]:
    """
    Split a ScrapedDocument into overlapping semantic chunks.
    Respects paragraph boundaries (\n\n) and markdown headings (## ).
    """
    text = doc.content.strip()
    if not text:
        return []

    # Split by double newlines or section headings
    paragraphs = re.split(r'\n\s*\n', text)
    
    chunks: list[DocumentChunk] = []
    current_words: list[str] = []
    current_section = doc.title
    chunk_index = 0

    for para in paragraphs:
        para = para.strip()
        if not para:
            continue

        # Check if para is a section heading (e.g., ## Introduction)
        if para.startswith("#"):
            current_section = para.lstrip("#").strip()

        para_words = para.split()

        # If adding this paragraph exceeds target_words and we already have words, yield a chunk
        if len(current_words) + len(para_words) > target_words and current_words:
            chunk_content = " ".join(current_words)
            chunk_id = generate_hash(f"{doc.url}_{chunk_index}_{chunk_content[:50]}")
            
            chunks.append(
                DocumentChunk(
                    chunk_id=chunk_id,
                    document_url=doc.url,
                    document_title=doc.title,
                    source=doc.source,
                    content=chunk_content,
                    word_count=len(current_words),
                    chunk_index=chunk_index,
                    metadata={
                        "quality_score": getattr(doc, "quality_score", 0.0),
                        "section": current_section,
                    }
                )
            )
            chunk_index += 1

            # Retain overlap words for context continuity
            if overlap_words < len(current_words):
                current_words = current_words[-overlap_words:]
            else:
                current_words = []

        current_words.extend(para_words)

    # Yield remaining words as final chunk if non-empty
    if current_words and len(current_words) >= 20:  # Ignore tiny trailing snippets
        chunk_content = " ".join(current_words)
        chunk_id = generate_hash(f"{doc.url}_{chunk_index}_{chunk_content[:50]}")
        chunks.append(
            DocumentChunk(
                chunk_id=chunk_id,
                document_url=doc.url,
                document_title=doc.title,
                source=doc.source,
                content=chunk_content,
                word_count=len(current_words),
                chunk_index=chunk_index,
                metadata={
                    "quality_score": getattr(doc, "quality_score", 0.0),
                    "section": current_section,
                }
            )
        )

    return chunks
