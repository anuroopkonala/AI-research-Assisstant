from typing import List

from pydantic import BaseModel, Field


class ReflectionDecision(BaseModel):

    is_complete: bool = Field(
        description="Whether research is sufficient"
    )

    confidence: float = Field(
        ge=0,
        le=1,
        description="Confidence score"
    )

    total_documents: int

    unique_sources: int

    duplicate_ratio: float

    average_word_count: float

    average_quality_score: float = Field(default=0.0)

    missing_requirements: List[str]

    next_action: str

    reason: str