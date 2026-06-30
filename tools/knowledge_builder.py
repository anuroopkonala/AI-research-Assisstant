from schemas.scraped_document import ScrapedDocument
from schemas.knowledge import KnowledgeBaseStats
from utils.chunk_utils import chunk_document
from utils.vector_store import VectorStore


class KnowledgeBuilderTool:

    def __init__(
        self,
        target_chunk_words: int = 350,
        overlap_words: int = 50,
        semantic_dedup_threshold: float = 0.88,
        vector_store: VectorStore | None = None,
    ):
        self.target_chunk_words = target_chunk_words
        self.overlap_words = overlap_words
        self.semantic_dedup_threshold = semantic_dedup_threshold
        self.vector_store = vector_store or VectorStore()

    def build_knowledge_base(
        self,
        documents: list[ScrapedDocument],
    ) -> KnowledgeBaseStats:
        """
        Process scraped documents through chunking, embedding, and semantic deduplication
        to populate the vector index.
        """
        all_chunks = []
        unique_sources = set()

        for doc in documents:
            unique_sources.add(doc.source)
            doc_chunks = chunk_document(
                doc,
                target_words=self.target_chunk_words,
                overlap_words=self.overlap_words,
            )
            all_chunks.extend(doc_chunks)

        print(f"\n[Knowledge Builder] Generated {len(all_chunks)} chunks across {len(documents)} documents.")
        print(f"[Knowledge Builder] Indexing & running semantic deduplication (threshold={self.semantic_dedup_threshold})...")

        added, skipped = self.vector_store.add_chunks_with_deduplication(
            all_chunks,
            similarity_threshold=self.semantic_dedup_threshold,
        )

        print(f"[Knowledge Builder] Indexing complete: {added} unique chunks indexed, {skipped} semantic duplicates removed.")

        return KnowledgeBaseStats(
            total_documents_processed=len(documents),
            total_chunks_generated=len(all_chunks),
            duplicate_chunks_removed=skipped,
            final_chunks_indexed=added,
            unique_sources=len(unique_sources),
        )

    def search_knowledge(
        self,
        query: str,
        top_k: int = 5,
    ) -> list[dict]:
        """
        Retrieve relevant knowledge chunks from the index.
        """
        return self.vector_store.similarity_search(query=query, top_k=top_k)

    def get_unique_sources(self) -> list[tuple[str, str]]:
        """Return unique (source, url) pairs indexed in the vector store."""
        sources = set()
        try:
            metas = self.vector_store.collection.get(include=["metadatas"]).get("metadatas", [])
            for m in metas:
                if m and "source" in m and "url" in m:
                    sources.add((m["source"], m["url"]))
        except Exception:
            pass
        return sorted(list(sources))
