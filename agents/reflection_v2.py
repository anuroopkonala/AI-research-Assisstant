from langchain_groq import ChatGroq
from config import GROQ_API_KEY, MODEL_REFLECTION
from utils.llm_factory import get_structured_llm
from schemas.blueprint import ResearchBlueprint
from schemas.knowledge import KnowledgeBaseStats
from schemas.reflection_v2 import ReflectionV2Decision
from prompts.reflection_v2_prompt import reflection_v2_prompt
from tools.knowledge_builder import KnowledgeBuilderTool


class ReflectionV2Agent:

    def __init__(self, min_chunks: int = 80, min_sources: int = 10):
        self.min_chunks = min_chunks
        self.min_sources = min_sources
        self.llm = ChatGroq(
            api_key=GROQ_API_KEY,
            model=MODEL_REFLECTION,
            temperature=0
        )
        self.structured_llm = get_structured_llm(
            self.llm,
            ReflectionV2Decision,
            method="json_mode",
            temperature=0
        )
        self.chain = reflection_v2_prompt | self.structured_llm

    def evaluate(
        self,
        blueprint: ResearchBlueprint,
        kb_stats: KnowledgeBaseStats,
        knowledge_builder: KnowledgeBuilderTool,
    ) -> ReflectionV2Decision:
        # Check hard bulk quality minimum thresholds first
        if kb_stats.final_chunks_indexed < self.min_chunks or kb_stats.unique_sources < self.min_sources:
            return ReflectionV2Decision(
                is_complete=False,
                confidence=0.2,
                knowledge_gaps=[f"Insufficient bulk knowledge indexed ({kb_stats.final_chunks_indexed}/{self.min_chunks} chunks across {kb_stats.unique_sources}/{self.min_sources} sources). Need deeper technical and empirical articles."],
                refined_queries=[f"detailed research analysis {blueprint.topic} {sub}" for sub in blueprint.subtopics[:5]] + [f"comprehensive guide methodology {blueprint.topic}"],
                reasoning=f"Knowledge index currently has {kb_stats.final_chunks_indexed} chunks across {kb_stats.unique_sources} sources (minimum required: {self.min_chunks} chunks, {self.min_sources} sources)."
            )

        # Retrieve sample snippets across all research objectives
        sample_snippets = []
        for obj in blueprint.objectives:
            results = knowledge_builder.search_knowledge(obj, top_k=2)
            for res in results:
                snippet = res["content"][:300].replace("\n", " ")
                sample_snippets.append(f"Objective '{obj}' -> [Source: {res['metadata']['source']}] {snippet}...")

        snippets_text = "\n".join(sample_snippets) if sample_snippets else "No matching chunks found."

        decision = self.chain.invoke({
            "topic": blueprint.topic,
            "objectives": "\n".join(f"- {o}" for o in blueprint.objectives),
            "total_chunks": kb_stats.final_chunks_indexed,
            "unique_sources": kb_stats.unique_sources,
            "sample_snippets": snippets_text
        })

        return decision
