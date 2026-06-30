from langchain_groq import ChatGroq
from config import GROQ_API_KEY


def get_llm(model_name: str, temperature: float = 0.25):
    """
    Creates a ChatGroq LLM instance with native LangChain rate-limit fallback chaining.
    If the primary model rate limit gets completed, it automatically routes through fallbacks.
    """
    # Create the primary model executor
    primary = ChatGroq(
        api_key=GROQ_API_KEY,
        model=model_name,
        temperature=temperature
    )

    # Standard fallback models having separate API rate-limit pools on Groq
    fallback_candidates = ["mixtral-8x7b-32768", "gemma2-9b-it", "llama-3.1-8b-instant"]

    fallbacks = []
    for fallback in fallback_candidates:
        if fallback != model_name:
            fallbacks.append(
                ChatGroq(
                    api_key=GROQ_API_KEY,
                    model=fallback,
                    temperature=temperature
                )
            )

    # Return primary model coupled with webkit/retry fallback chain
    return primary.with_fallbacks(fallbacks=fallbacks)


def get_structured_llm(primary_llm: ChatGroq, schema, method: str | None = None, temperature: float = 0.25):
    """
    Creates a structured output parser runnable with native rate-limit fallback chaining.
    """
    primary_model_name = getattr(primary_llm, "model", "llama-3.3-70b-versatile")

    # Generate primary structured parser
    kwargs = {}
    if method:
        kwargs["method"] = method
    
    primary_structured = primary_llm.with_structured_output(schema, **kwargs)

    fallback_candidates = ["mixtral-8x7b-32768", "gemma2-9b-it", "llama-3.1-8b-instant"]

    fallbacks = []
    for fallback in fallback_candidates:
        if fallback != primary_model_name:
            fallback_llm = ChatGroq(
                api_key=GROQ_API_KEY,
                model=fallback,
                temperature=temperature
            )
            fallbacks.append(fallback_llm.with_structured_output(schema, **kwargs))

    # Return primary parser coupled with secondary parser fallback alternatives
    return primary_structured.with_fallbacks(fallbacks=fallbacks)
