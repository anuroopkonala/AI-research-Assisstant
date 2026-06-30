from typing import Any, Dict
from pydantic import BaseModel, Field


class DocumentChunk(BaseModel):
    chunk_id: str = Field(
        description="Unique identifier for the chunk (hash of URL + index + content)"
    )
    document_url: str = Field(
        description="Original source URL"
    )
    document_title: str = Field(
        description="Title of original document"
    )
    source: str = Field(
        description="Source domain (e.g. bbc.com)"
    )
    content: str = Field(
        description="Chunk text content"
    )
    word_count: int = Field(
        description="Word count of chunk"
    )
    chunk_index: int = Field(
        description="Sequential index of chunk within its parent document"
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Additional metadata (quality score, section heading, etc.)"
    )


class KnowledgeBaseStats(BaseModel):
    total_documents_processed: int
    total_chunks_generated: int
    duplicate_chunks_removed: int
    final_chunks_indexed: int
    unique_sources: int
