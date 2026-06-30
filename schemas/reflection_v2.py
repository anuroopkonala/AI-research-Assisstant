from typing import List
from pydantic import BaseModel, Field


class ReflectionV2Decision(BaseModel):
    is_complete: bool = Field(
        description="Whether the indexed vector knowledge adequately answers all research objectives"
    )
    confidence: float = Field(
        ge=0, le=1,
        description="Confidence score in the completeness and depth of the knowledge base"
    )
    knowledge_gaps: List[str] = Field(
        default_factory=list,
        description="Specific subtopics or questions that still lack adequate coverage in the knowledge base"
    )
    refined_queries: List[str] = Field(
        default_factory=list,
        description="Targeted search queries designed specifically to fill identified knowledge gaps"
    )
    reasoning: str = Field(
        description="Detailed explanation of what has been learned and why further research is or is not required"
    )
