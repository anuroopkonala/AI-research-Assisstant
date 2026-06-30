import chromadb
from chromadb.utils import embedding_functions
from schemas.knowledge import DocumentChunk


class VectorStore:

    def __init__(
        self,
        collection_name: str = "research_knowledge",
        in_memory: bool = True,
        persist_path: str | None = None,
    ):
        if in_memory or not persist_path:
            self.client = chromadb.EphemeralClient()
        else:
            self.client = chromadb.PersistentClient(path=persist_path)

        self.ef = embedding_functions.DefaultEmbeddingFunction()
        
        # Create or get collection configured with cosine distance space
        self.collection = self.client.get_or_create_collection(
            name=collection_name,
            embedding_function=self.ef,
            metadata={"hnsw:space": "cosine"}
        )

    def add_chunks_with_deduplication(
        self,
        chunks: list[DocumentChunk],
        similarity_threshold: float = 0.88,
    ) -> tuple[int, int]:
        """
        Add chunks to Chroma vector index while performing semantic deduplication.
        Returns (num_added, num_duplicates_skipped).
        """
        if not chunks:
            return 0, 0

        added_count = 0
        skipped_count = 0

        # Max distance threshold: distance = 1 - cosine_similarity
        max_distance = 1.0 - similarity_threshold

        for chunk in chunks:
            # Check if collection has documents before querying
            if self.collection.count() > 0:
                results = self.collection.query(
                    query_texts=[chunk.content],
                    n_results=1
                )
                
                # Check distance to nearest neighbor
                distances = results.get("distances", [[]])[0]
                if distances and distances[0] < max_distance:
                    skipped_count += 1
                    continue

            # Insert chunk if not duplicate
            self.collection.add(
                ids=[chunk.chunk_id],
                documents=[chunk.content],
                metadatas=[{
                    "url": chunk.document_url,
                    "title": chunk.document_title,
                    "source": chunk.source,
                    "word_count": chunk.word_count,
                    "quality_score": chunk.metadata.get("quality_score", 0.0),
                    "section": chunk.metadata.get("section", ""),
                }]
            )
            added_count += 1

        return added_count, skipped_count

    def similarity_search(
        self,
        query: str,
        top_k: int = 5,
    ) -> list[dict]:
        """
        Search vector index for top relevant chunks matching the query.
        """
        if self.collection.count() == 0:
            return []

        results = self.collection.query(
            query_texts=[query],
            n_results=min(top_k, self.collection.count())
        )

        search_results = []
        ids = results.get("ids", [[]])[0]
        docs = results.get("documents", [[]])[0]
        metas = results.get("metadatas", [[]])[0]
        distances = results.get("distances", [[]])[0]

        for i in range(len(ids)):
            search_results.append({
                "chunk_id": ids[i],
                "content": docs[i],
                "metadata": metas[i],
                "similarity_score": round(1.0 - distances[i], 3)
            })

        return search_results
