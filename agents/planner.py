from langchain_groq import ChatGroq

from prompts.planner_prompt import planner_prompt
from schemas.blueprint import ResearchBlueprint

from config import GROQ_API_KEY, MODEL_PLANNER
from utils.llm_factory import get_structured_llm


class PlannerAgent:

    def __init__(self):

        self.llm = ChatGroq(
            model=MODEL_PLANNER,
            api_key=GROQ_API_KEY,
            temperature=0
        )

        self.structured_llm = get_structured_llm(
            self.llm,
            ResearchBlueprint,
            temperature=0
        )

        self.chain = planner_prompt | self.structured_llm

    def plan(self, query: str) -> ResearchBlueprint:

        blueprint = self.chain.invoke(
            {
                "query": query
            }
        )

        return blueprint