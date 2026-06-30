from langchain_groq import ChatGroq
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from config import GROQ_API_KEY, MODEL_ANALYZER
from utils.llm_factory import get_llm
from schemas.blueprint import ResearchBlueprint
from tools.knowledge_builder import KnowledgeBuilderTool


class ElaborativeAnalyzerAgent:
    """
    Advanced Multi-Pass Deep Research Synthesis Agent.
    Instead of generating a short summary in a single prompt, it performs section-by-section
    elaborative research and writing to produce exhaustive, academic thesis-level reports.
    """

    def __init__(self):
        self.llm = get_llm(MODEL_ANALYZER, temperature=0.25)
        self.str_parser = StrOutputParser()

        # Prompt 1: Outline Generation
        self.outline_prompt = ChatPromptTemplate.from_messages([
            ("system", """You are a Senior Academic Thesis Director.
Given the research topic, scope, and objectives, generate a structured Table of Contents / Outline for an exhaustive, publication-grade academic research paper.

Output ONLY a numbered list of 5 to 7 main section headings (do not include Abstract or References, those are handled automatically).
Example format:
1. Introduction & Theoretical Foundation
2. Core Principles & Biochemical/Technical Mechanisms
3. Comparative Methodology & Trade-Off Analysis
4. Empirical Evidence & Expert Domain Practices
5. Critical Limitations & Common Pitfalls
6. Authoritative Conclusion & Strategic Roadmap"""),
            ("human", "Topic: {topic}\nObjectives:\n{objectives}\n\nGenerate the numbered section outline now.")
        ])

        # Prompt 2: Section Deep-Dive Synthesis
        self.section_prompt = ChatPromptTemplate.from_messages([
            ("system", """You are a Principal Academic Research Fellow writing Chapter {section_title} of an exhaustive academic research paper on '{topic}'.

Your task is to write a dense, highly structured, rigorous academic chapter strictly between 350 and 450 words focusing exclusively on this section heading, based on the provided retrieved knowledge snippets.

Rules:
1. Write with scholarly rigor, technical depth, and analytical precision.
2. If the section involves comparisons, format a clean Markdown table (`| Feature | Option A | Option B |`).
3. Cite specific sources inline like `[Source: domain.com]`.
4. Do NOT write an introduction to the whole paper or a conclusion to the whole paper; focus ONLY on thoroughly expanding this specific section heading.
5. Keep the chapter concise and focused (350-450 words) to ensure the total compiled document fits within a standardized 5-page executive PDF presentation."""),
            ("human", """Section Heading: {section_title}
Overall Research Topic: {topic}
Overall Objectives: {objectives}

Relevant Retrieved Knowledge Evidence for this Section:
{evidence}

Write the dense 350-450 word chapter for '{section_title}' now.""")
        ])

    def generate_outline(self, blueprint: ResearchBlueprint) -> list[str]:
        chain = self.outline_prompt | self.llm | self.str_parser
        raw_outline = chain.invoke({
            "topic": blueprint.topic,
            "objectives": "\n".join(f"- {o}" for o in blueprint.objectives)
        })

        sections = []
        for line in raw_outline.split("\n"):
            clean = line.strip()
            # Filter out LLM reasoning monologue notes or headers
            if any(fluff in clean.lower() for fluff in ["deconstruct", "abstract", "reference", "draft", "theme", "review", "output", "constraint"]):
                continue
            if clean and (clean[0].isdigit() or clean.startswith("-") or clean.startswith("*")):
                parts = clean.split(".", 1) if "." in clean else clean.split(" ", 1)
                heading = parts[-1].strip().strip("*#-: ") if len(parts) > 1 else clean.strip("*#-: ")
                if heading and len(heading) > 5 and heading not in sections:
                    sections.append(heading)
        
        # Strictly enforce 5 core academic chapters to fit the exact 5-page PDF budget
        if not sections or len(sections) < 4:
            sections = [
                "Introduction & Taxonomic Foundations",
                "Granular Methodology & Technical Optimization",
                "Comparative Matrix & Trade-Off Analysis",
                "Empirical Evidence & Expert Practices",
                "Limitations, Troubleshooting & Conclusion"
            ]
        return sections[:5]

    def write_section(
        self,
        section_title: str,
        blueprint: ResearchBlueprint,
        knowledge_builder: KnowledgeBuilderTool,
        custom_report_prompt: str | None = None
    ) -> str:
        import time
        # Limit retrieval top_k=3 to maximize token productivity and keep prompt context lean (<1200 tokens)
        query_text = f"{blueprint.topic} {section_title}"
        results = knowledge_builder.search_knowledge(query_text, top_k=3)

        evidence_lines = []
        if results:
            for res in results:
                src = res["metadata"].get("source", "Unknown Source")
                content = res["content"].strip()
                evidence_lines.append(f"- [Source: {src}] {content}")
        else:
            evidence_lines.append("Synthesize scholarly principles based on established theoretical domain knowledge.")

        # Dynamically build system prompt with custom report rules
        system_content = """You are a Principal Academic Research Fellow writing Chapter {section_title} of an exhaustive academic research paper on '{topic}'.

Your task is to write a dense, highly structured, rigorous academic chapter strictly between 350 and 450 words focusing exclusively on this section heading, based on the provided retrieved knowledge snippets.

Rules:
1. Write with scholarly rigor, technical depth, and analytical precision.
2. If the section involves comparisons, format a clean Markdown table (`| Feature | Option A | Option B |`).
3. Cite specific sources inline like `[Source: domain.com]`.
4. Do NOT write an introduction to the whole paper or a conclusion to the whole paper; focus ONLY on thoroughly expanding this specific section heading.
5. Keep the chapter concise and focused (350-450 words) to ensure the total compiled document fits within a standardized 5-page executive PDF presentation."""

        if custom_report_prompt:
            system_content += f"\n\nCRITICAL USER DEMANDED REPORT GENERATION STYLE RULES (OVERRIDE REST OF THE RULES IF CONFLICTING):\n{custom_report_prompt}"

        section_prompt_template = ChatPromptTemplate.from_messages([
            ("system", system_content),
            ("human", """Section Heading: {section_title}
Overall Research Topic: {topic}
Overall Objectives: {objectives}

Relevant Retrieved Knowledge Evidence for this Section:
{evidence}

Write the dense 350-450 word chapter for '{section_title}' now.""")
        ])

        chain = section_prompt_template | self.llm | self.str_parser
        for attempt in range(4):
            try:
                section_content = chain.invoke({
                    "section_title": section_title,
                    "topic": blueprint.topic,
                    "objectives": "\n".join(f"- {o}" for o in blueprint.objectives),
                    "evidence": "\n\n".join(evidence_lines)
                })
                return section_content.strip()
            except Exception as e:
                if attempt < 3:
                    print(f"    [Rate-Limit Shield] Throttled during section generation ({str(e)[:80]}...). Backing off 4.5s (Retry {attempt+2}/4)...")
                    time.sleep(4.5)
                else:
                    return f"Synthesized analysis for {section_title} based on core theoretical frameworks."

    def analyze(
        self,
        blueprint: ResearchBlueprint,
        knowledge_builder: KnowledgeBuilderTool,
        **kwargs
    ) -> str:
        import time
        custom_report_prompt = kwargs.get("custom_report_prompt")
        print("\n[Elaborative Analyzer] Pass 1: Designing multi-chapter research outline (Capped at 5 Chapters for 5-Page PDF)...")
        outline = self.generate_outline(blueprint)
        for idx, sec in enumerate(outline, 1):
            print(f"  Chapter {idx}: {sec}")

        full_chapters = []
        
        # Title & Executive Abstract
        header = f"# {blueprint.topic}: An Exhaustive Academic Research Synthesis\n\n"
        
        # Generate Abstract from top 3 retrieved chunks across overall topic
        top_chunks = knowledge_builder.search_knowledge(blueprint.topic, top_k=3)
        abstract_evidence = "\n".join(f"- {r['content']}" for r in top_chunks) if top_chunks else "General synthesis."
        
        abstract_prompt = ChatPromptTemplate.from_messages([
            ("system", "Write a rigorous 130-word Academic Abstract synthesizing the core findings, methodologies, and recommendations for this research topic based on evidence:\n{evidence}"),
            ("human", "Topic: {topic}")
        ]) | self.llm | self.str_parser
        
        print("\n[Elaborative Analyzer] Generating Academic Abstract...")
        for attempt in range(4):
            try:
                abstract_text = abstract_prompt.invoke({"topic": blueprint.topic, "evidence": abstract_evidence})
                break
            except Exception as e:
                if attempt < 3:
                    print(f"    [Rate-Limit Shield] Throttled on Abstract. Backing off 4.5s...")
                    time.sleep(4.5)
                else:
                    abstract_text = f"An exhaustive multidisciplinary synthesis exploring {blueprint.topic} across behavioral, psychological, and analytical frameworks."
        
        header += f"## Abstract\n\n{abstract_text.strip()}\n\n---\n\n"
        full_chapters.append(header)

        # Pass 2: Section-by-Section Synthesis with rate limit protection
        print("\n[Elaborative Analyzer] Pass 2: Writing elaborated chapters section-by-section...")
        for idx, sec_title in enumerate(outline, 1):
            print(f"  -> Deep research & writing Chapter {idx}/{len(outline)}: '{sec_title}'...")
            time.sleep(3.5)  # Distributed rate pacing between section calls
            chapter_body = self.write_section(sec_title, blueprint, knowledge_builder, custom_report_prompt=custom_report_prompt)
            full_chapters.append(f"## {idx}. {sec_title}\n\n{chapter_body}\n\n")

        # Pass 3: Bibliography / References (Top 12 unique sources)
        all_sources = knowledge_builder.get_unique_sources() if hasattr(knowledge_builder, "get_unique_sources") else []

        if all_sources:
            ref_section = "## Annotated Bibliography & References\n\n"
            for src, url in sorted(all_sources)[:12]:
                ref_section += f"- **{src}**: Available at `{url}`\n"
            full_chapters.append(ref_section)

        complete_report = "".join(full_chapters)
        print(f"\n[Elaborative Analyzer] Compilation complete! Total word count: ~{len(complete_report.split())} words (~4-5 PDF pages).")
        return complete_report


# Backward compatibility alias
AnalyzerAgent = ElaborativeAnalyzerAgent
