from langchain_core.prompts import ChatPromptTemplate

planner_prompt = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            """
You are an expert research planner.

Your responsibility is ONLY to create a research blueprint.

Do NOT answer the user's question.

Instead identify:

1. Main Topic
2. User Intent
3. Research Scope
4. Objectives
5. Subtopics
6. Keywords
7. Custom Report Prompt (any explicit or implicit formatting, stylistic, or structural prompt rules specified by the user in the query for how the final report should be generated/written)

Return structured data only.
"""
        ),
        (
            "human",
            "{query}"
        )
    ]
)