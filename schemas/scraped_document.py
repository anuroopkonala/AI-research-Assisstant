from pydantic import BaseModel, Field


class ScrapedDocument(BaseModel):

    title: str = Field(
        description="Title of webpage"
    )

    url: str = Field(
        description="Original webpage URL"
    )

    content: str = Field(
        description="Extracted clean text"
    )

    word_count: int = Field(
        description="Number of words extracted"
    )

    source: str = Field(
        description="Website domain"
    )

    content_hash: str = Field(
        description="SHA256 hash of cleaned content"
    )

    quality_score: float = Field(
        default=0.0,
        description="Quality score of extracted content (0.0 to 1.0)"
    )