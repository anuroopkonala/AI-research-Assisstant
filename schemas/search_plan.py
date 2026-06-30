from typing import List, Literal
from pydantic import BaseModel, Field


class SearchVector(BaseModel):
    query: str = Field(
        description="Search query to execute"
    )

    category: str = Field(
        description="Category of the search query (history, applications, market, research, news, etc.)"
    )

    priority: Literal["high", "medium", "low"] = Field(
        description="Priority of this search query"
    )

    max_results: int = Field(
        default=10,
        ge=1,
        le=20,
        description="Maximum number of search results to retrieve"
    )

    source_types: List[str] = Field(
        default_factory=list,
        description="Preferred source types (Research Papers, Official Websites, Government, News, Documentation, etc.)"
    )


class SearchPlan(BaseModel):
    topic: str = Field(
        description="Main research topic"
    )

    search_vectors: List[SearchVector] = Field(
        description="7-10 intelligent search vectors covering all major aspects of the topic"
    )