from typing import List
from pydantic import BaseModel, Field


class SearchResult(BaseModel):

    title: str = Field(
        description="Title of search result"
    )

    url: str = Field(
        description="URL of webpage"
    )

    snippet: str = Field(
        description="Snippet returned by search engine"
    )

    source: str = Field(
        description="Search provider"
    )

    rank: int = Field(
        description="Rank in search results"
    )


class SearchResponse(BaseModel):

    query: str

    total_results: int

    results: List[SearchResult]