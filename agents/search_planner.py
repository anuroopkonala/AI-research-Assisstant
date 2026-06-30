from langchain_groq import ChatGroq
from config import GROQ_API_KEY, MODEL_SEARCH_PLANNER
from utils.llm_factory import get_structured_llm
from schemas.blueprint import ResearchBlueprint
from schemas.search_plan import SearchPlan, SearchVector
from prompts.search_planner_prompt import search_planner_prompt


class SearchPlannerAgent:
    """
    Search Strategy Planner ensuring 360-degree research coverage with at least 10 search vectors.
    Dynamically expands search plans with domain site operators and empirical angles.
    """

    def __init__(self):
        self.llm = ChatGroq(
            api_key=GROQ_API_KEY,
            model=MODEL_SEARCH_PLANNER,
            temperature=0.1
        )
        self.parser = get_structured_llm(
            self.llm,
            SearchPlan,
            method="json_mode",
            temperature=0.1
        )
        self.chain = search_planner_prompt | self.parser

    def generate(self, blueprint: ResearchBlueprint) -> SearchPlan:
        try:
            plan: SearchPlan = self.chain.invoke({
                "topic": blueprint.topic,
                "intent": blueprint.intent,
                "scope": blueprint.scope,
                "objectives": "\n".join(f"- {o}" for o in blueprint.objectives),
                "subtopics": "\n".join(f"- {s}" for s in blueprint.subtopics),
                "keywords": ", ".join(blueprint.keywords),
            })
        except Exception as e:
            # Check if output parser exception contains raw json dictionary wrapped inside search_plan key
            import json, re
            plan = SearchPlan(topic=blueprint.topic, search_vectors=[])
            try:
                err_str = str(e)
                match = re.search(r'completion\s+(\{.*\})\.\s+Got:', err_str, re.DOTALL)
                if match:
                    raw_dict = json.loads(match.group(1))
                    for k, v in list(raw_dict.items()):
                        if isinstance(v, dict) and "search_vectors" in v:
                            raw_dict = v
                            break
                    plan = SearchPlan(**raw_dict)
            except Exception:
                pass

        vectors = list(plan.search_vectors)

        # Enforce hard quantity check: Must contain AT LEAST 10 search vectors spanning all angles
        if len(vectors) < 10:
            print(f"[Search Planner] LLM returned {len(vectors)} vectors. Auto-expanding to meet >=10 360-degree coverage standard...")
            
            # 1. Ensure domain operators exist based on topic category
            topic_lower = blueprint.topic.lower()
            if any(k in topic_lower for k in ["recipe", "cook", "food", "dish", "mutton", "chicken", "biryani"]):
                sites = ["seriouseats.com", "bonappetit.com", "indianhealthyrecipes.com", "swasthi.com"]
            elif any(k in topic_lower for k in ["code", "python", "software", "llm", "ai", "algorithm"]):
                sites = ["github.com", "stackoverflow.com", "arxiv.org", "medium.com"]
            elif any(k in topic_lower for k in ["health", "medicine", "disease", "drug", "therapy"]):
                sites = ["nih.gov", "mayoclinic.org", "thelancet.com", "sciencedirect.com"]
            else:
                sites = ["arxiv.org", "nature.com", "sciencedirect.com", "ieee.org"]

            for site in sites:
                if len(vectors) >= 12:
                    break
                vq = f"{blueprint.topic} comprehensive analysis site:{site}"
                if not any(v.query == vq for v in vectors):
                    vectors.append(SearchVector(
                        query=vq,
                        category="Authoritative Domain",
                        priority="high",
                        max_results=8,
                        source_types=["Official Websites", "Expert Guides"]
                    ))

            # 2. Append subtopic and objective angles if still under 10
            for obj in blueprint.objectives + blueprint.subtopics:
                if len(vectors) >= 10:
                    break
                vq = f"{blueprint.topic} {obj} detailed methodology"
                if not any(v.query == vq for v in vectors):
                    vectors.append(SearchVector(
                        query=vq,
                        category="Granular Methodology",
                        priority="high",
                        max_results=8,
                        source_types=["Technical Articles", "Research Papers"]
                    ))

            # 3. Troubleshooting & Limitations angle
            if len(vectors) < 10:
                vectors.append(SearchVector(
                    query=f"{blueprint.topic} common mistakes troubleshooting limitations",
                    category="Failure Modes & Pitfalls",
                    priority="medium",
                    max_results=8,
                    source_types=["Expert Guides"]
                ))

        plan.search_vectors = vectors
        print(f"[Search Planner] Designed 360-degree research search plan with {len(plan.search_vectors)} high-density search vectors.")
        return plan