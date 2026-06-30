import time
from agents.planner import PlannerAgent
from agents.search_planner import SearchPlannerAgent
from agents.reflection_v2 import ReflectionV2Agent
from agents.analyzer import AnalyzerAgent
from tools.web_search import WebSearchTool
from tools.scraper import ScraperTool
from tools.knowledge_builder import KnowledgeBuilderTool
from tools.pdf_generator import PDFGeneratorTool
from memory.long_term_memory import LongTermMemory
from schemas.search_plan import SearchPlan, SearchVector
from utils.document_utils import remove_duplicate_documents


class SupervisorAgent:

    def __init__(
        self,
        max_iterations: int = 4,
        min_kb_chunks: int = 80,
        min_sources: int = 10,
        check_cancellation_callback = None
    ):
        self.max_iterations = max_iterations
        self.min_kb_chunks = min_kb_chunks
        self.min_sources = min_sources
        self.check_cancellation_callback = check_cancellation_callback or (lambda: False)
        self.planner = PlannerAgent()
        self.search_planner = SearchPlannerAgent()
        self.search_tool = WebSearchTool()
        self.scraper = ScraperTool()
        self.knowledge_builder = KnowledgeBuilderTool()
        self.reflection_v2 = ReflectionV2Agent(min_chunks=min_kb_chunks, min_sources=min_sources)
        self.analyzer = AnalyzerAgent()
        self.memory = LongTermMemory()
        self.pdf_generator = PDFGeneratorTool()

    def _check_cancellation(self):
        if self.check_cancellation_callback():
            raise KeyboardInterrupt("Research task cancelled by user request.")

    def run_deep_research(self, query: str, output_file: str = "output.txt", custom_report_prompt: str | None = None) -> str:
        self._check_cancellation()
        
        # Check for explicit user report prompt delimiters
        import re
        override_prompt = None
        cleaned_query = query
        for delimiter in ["report prompt:", "custom prompt:", "prompt:"]:
            match = re.search(re.escape(delimiter), query, re.IGNORECASE)
            if match:
                start, end = match.span()
                cleaned_query = query[:start].strip()
                override_prompt = query[end:].strip()
                break

        print("=" * 80)
        print(f"[Supervisor] Starting Deep Research Pipeline for: '{cleaned_query}'")
        if override_prompt:
            print(f"[Supervisor] Found explicit report generation prompt: '{override_prompt}'")
        print("=" * 80)

        # Recall Long-Term Memory using cleaned query
        past_sessions = self.memory.search_memory(cleaned_query)
        if past_sessions:
            print(f"\n[Long-Term Memory] Recalled {len(past_sessions)} historical research sessions related to query.")
            for ps in past_sessions[:2]:
                print(f"  * Past Topic: {ps['topic']} ({ps['timestamp'][:10]})")

        # Step 1: Planning
        print("\n[Phase 1: Planning] Generating Research Blueprint...")
        blueprint = self.planner.plan(cleaned_query)
        print(f"Topic: {blueprint.topic}")
        print(f"Objectives ({len(blueprint.objectives)}):")
        for obj in blueprint.objectives:
            print(f"  - {obj}")

        # Step 2: Initial Search Strategy
        print("\n[Phase 2: Search Strategy] Generating initial search vectors...")
        search_plan = self.search_planner.generate(blueprint)

        iteration = 1
        while iteration <= self.max_iterations:
            self._check_cancellation()
            print(f"\n--- RESEARCH ITERATION {iteration} / {self.max_iterations} ---")
            print(f"[Search Layer] Executing {len(search_plan.search_vectors)} search queries...")
            
            search_results = self.search_tool.search_plan(search_plan)
            
            print("\n[Scraper Layer] Scraping search results...")
            documents = self.scraper.scrape(search_results)
            documents = remove_duplicate_documents(documents)
            
            print(f"\n[Knowledge Layer] Ingesting {len(documents)} scraped documents into Vector Index...")
            kb_stats = self.knowledge_builder.build_knowledge_base(documents)
            
            print("\n[Reflection V2 Layer] Auditing vector index and analyzing knowledge gaps...")
            decision = self.reflection_v2.evaluate(blueprint, kb_stats, self.knowledge_builder)
            
            print(f"Is Complete: {decision.is_complete} (Confidence: {decision.confidence})")
            print(f"Reasoning: {decision.reasoning}")

            bulk_satisfied = (
                kb_stats.final_chunks_indexed >= self.min_kb_chunks
                and kb_stats.unique_sources >= self.min_sources
            )

            if (decision.is_complete and bulk_satisfied) or iteration == self.max_iterations:
                if not bulk_satisfied and iteration == self.max_iterations:
                    print(f"[Supervisor] Max iterations ({self.max_iterations}) reached. Proceeding to report synthesis with {kb_stats.final_chunks_indexed} chunks.")
                else:
                    print(f"[Supervisor] Bulk quality threshold satisfied ({kb_stats.final_chunks_indexed} chunks across {kb_stats.unique_sources} sources). Proceeding to report synthesis.")
                break
            elif decision.is_complete and not bulk_satisfied:
                print(f"[Supervisor] Reflection marked complete, but bulk quality threshold NOT met ({kb_stats.final_chunks_indexed}/{self.min_kb_chunks} chunks, {kb_stats.unique_sources}/{self.min_sources} sources). Continuing search loops...")

            # Dynamic Search Refinement for next iteration
            print("\n[Dynamic Search Refinement] Identified Knowledge Gaps:")
            for gap in decision.knowledge_gaps:
                print(f"  * {gap}")

            print("Generating targeted search vectors to resolve gaps...")
            refined_vectors = []
            for q in decision.refined_queries[:6]:
                refined_vectors.append(
                    SearchVector(
                        query=q,
                        category="gap_refinement",
                        priority="high",
                        max_results=8,
                        source_types=["Research Papers", "Official Websites", "News"]
                    )
                )
            search_plan = SearchPlan(topic=blueprint.topic, search_vectors=refined_vectors)
            iteration += 1

        # Step 3: Synthesis & Report Generation
        self._check_cancellation()
        print("\n" + "=" * 80)
        print("[Phase 3: Deep Synthesis] Analyzer Agent synthesizing authoritative report...")
        
        report_prompt = custom_report_prompt or override_prompt or getattr(blueprint, "custom_report_prompt", None)
        if report_prompt:
            print(f"[Supervisor] Applying Custom Report Style: '{report_prompt}'")
            
        final_report = self.analyzer.analyze(blueprint, self.knowledge_builder, custom_report_prompt=report_prompt)

        # Write to output_file safely with UTF-8
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(final_report)

        # Generate User-Friendly Interactive PDF
        pdf_filename = output_file.rsplit(".", 1)[0] + ".pdf"
        try:
            self.pdf_generator.generate_pdf(final_report, filename=pdf_filename)
        except Exception as e:
            print(f"[PDF Generator Warning] Could not build PDF: {e}")

        # Persist to Long-Term Session Memory
        self.memory.save_session(
            user_query=query,
            topic=blueprint.topic,
            objectives=blueprint.objectives,
            summary=final_report[:800],
        )
        print("[Long-Term Memory] Research topic, objectives, and key findings persisted to session database.")

        print(f"\n[OK] Deep Research complete! Report saved to '{output_file}' and '{pdf_filename}' ({len(final_report.split())} words).")
        print("=" * 80)
        return final_report
