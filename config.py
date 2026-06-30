import os
from dotenv import load_dotenv

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")

# Distributed Token Utilization across separate Groq Model Buckets:
# 1. MODEL_PLANNER & MODEL_REFLECTION: Uses 70B for precision structured output (low token volume per call)
# 2. MODEL_SEARCH_PLANNER: Uses 8B Instant (separate bucket with 20k TPM) for high-speed query vector generation
# 3. MODEL_ANALYZER: Uses Llama 4 Scout 17B (separate bucket) to handle all heavy report synthesis token consumption
MODEL_PLANNER = "llama-3.3-70b-versatile"
MODEL_SEARCH_PLANNER = "llama-3.3-70b-versatile"
MODEL_REFLECTION = "llama-3.3-70b-versatile"
MODEL_ANALYZER = "llama-3.3-70b-versatile"