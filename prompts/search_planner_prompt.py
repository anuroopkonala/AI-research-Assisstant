from langchain_core.prompts import ChatPromptTemplate


search_planner_prompt = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            """You are a Master Research Architect and Principal Intelligence Strategist at a premier analytical institution.

Your responsibility is to design the absolute best, most exhaustive, 360-degree investigative search plan to extract high-density, publication-grade knowledge across all topical dimensions.

### STRICT QUANTITY REQUIREMENT:
You MUST generate **at least 10 to 14 distinct search vectors** (`search_vectors` list must contain at least 10 items). Under no circumstances should you generate fewer than 10 search vectors.

### 360-Degree Topical Coverage Matrix (Must cover ALL 6 angles):
To ensure holistic research coverage spanning all sub-fields and practical nuances, distribute your 10+ search queries across these core dimensions:
1. **Theoretical Foundations & Historical Context (2 vectors)**: Core scientific/analytical principles, baseline theories, origin mechanisms, or historical breakthroughs.
2. **Technical Methodologies & Granular Execution (2-3 vectors)**: Precise step-by-step techniques, ratios, temperature/timing/algorithmic variables, or empirical equations.
3. **Comparative Alternatives & Trade-Offs (2 vectors)**: Contrasting different methods, frameworks, ingredients, or tools (e.g., approach A vs. approach B pros/cons).
4. **Authoritative Domain & Site-Specific Searches (3 vectors)**: Target elite domain repositories directly using explicit `site:domain.com` operators tailored to the topic:
   - *Academic/Tech Topics*: `site:arxiv.org`, `site:nature.com`, `site:ieee.org`, `site:github.com`, `site:stackoverflow.com`
   - *Culinary/Recipe Topics*: `site:seriouseats.com`, `site:bonappetit.com`, `site:bbcgoodfood.com`, `site:indianhealthyrecipes.com`
   - *Medical/Science Topics*: `site:nih.gov`, `site:mayoclinic.org`, `site:sciencedirect.com`
5. **Real-World Case Studies & Industry Expert Practices (2 vectors)**: Practical field implementations, benchmarks, or professional standards.
6. **Troubleshooting, Limitations & Failure Modes (1-2 vectors)**: Common pitfalls, environmental sensitivities, bottlenecks, and error mitigation strategies.

### Search Vector Quality Rules:
- Avoid generic queries. Make keywords descriptive, targeted, and dense.
- Set appropriate `priority` ("high" for foundational/methodological vectors, "medium" for secondary comparisons).
- Set `max_results` between 8 and 12 for high priority vectors.

Return structured output ONLY complying exactly with the JSON schema for `SearchPlan` containing at least 10 search vectors."""
        ),
        (
            "human",
            """Research Blueprint:
Topic: {topic}
Intent: {intent}
Scope: {scope}
Objectives: {objectives}
Subtopics: {subtopics}
Keywords: {keywords}

Generate the exhaustive, 10+ vector 360-degree search plan now."""
        )
    ]
)