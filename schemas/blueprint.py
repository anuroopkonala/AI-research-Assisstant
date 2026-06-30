from pydantic import BaseModel, Field


class ResearchBlueprint(BaseModel):
    topic: str = Field(description="Main research topic")

    intent: str = Field(
        description="User intent behind the query"
    )

    scope: str = Field(
        description="Overall scope of research"
    )

    objectives: list[str] = Field(
        description="Major research objectives"
    )

    subtopics: list[str] = Field(
        description="Subtopics that should be researched"
    )

    keywords: list[str] = Field(
        description="Important search keywords"
    )

    custom_report_prompt: str | None = Field(
        default=None,
        description="Specific style guidelines, structural formatting limits, or report generation prompts explicitly demanded by the user in the query. None if not specified."
    )