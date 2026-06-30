from collections import Counter

from schemas.scraped_document import ScrapedDocument
from schemas.reflection import ReflectionDecision


class ReflectionAgent:

    def __init__(
        self,
        min_documents: int = 25,
        min_sources: int = 15,
        min_average_words: int = 400,
        min_quality_score: float = 0.40,
        max_duplicate_ratio: float = 0.30,
    ):
        self.min_documents = min_documents
        self.min_sources = min_sources
        self.min_average_words = min_average_words
        self.min_quality_score = min_quality_score
        self.max_duplicate_ratio = max_duplicate_ratio

    def evaluate(
        self,
        original_document_count: int,
        documents: list[ScrapedDocument],
    ) -> ReflectionDecision:
        missing = []

        unique_sources = {
            doc.source
            for doc in documents
        }

        average_words = 0.0
        average_quality = 0.0

        if documents:
            average_words = sum(doc.word_count for doc in documents) / len(documents)
            average_quality = sum(getattr(doc, "quality_score", 0.0) for doc in documents) / len(documents)

        duplicate_ratio = 0.0
        if original_document_count:
            duplicate_ratio = (
                original_document_count - len(documents)
            ) / original_document_count

        if len(documents) < self.min_documents:
            missing.append("Not enough documents")

        if len(unique_sources) < self.min_sources:
            missing.append("Not enough unique sources")

        if average_words < self.min_average_words:
            missing.append("Documents are too small")

        if average_quality < self.min_quality_score:
            missing.append("Average content quality is below threshold")

        if duplicate_ratio > self.max_duplicate_ratio:
            missing.append("Too many duplicates")

        complete = len(missing) == 0
        score = 1.0
        if missing:
            score -= len(missing) * 0.20
            score = max(score, 0.0)

        return ReflectionDecision(
            is_complete=complete,
            confidence=round(score, 2),
            total_documents=len(documents),
            unique_sources=len(unique_sources),
            duplicate_ratio=round(duplicate_ratio, 2),
            average_word_count=round(average_words, 2),
            average_quality_score=round(average_quality, 2),
            missing_requirements=missing,
            next_action="GENERATE_REPORT" if complete else "SEARCH_MORE",
            reason="Research quality is sufficient." if complete else "Research quality below threshold.",
        )