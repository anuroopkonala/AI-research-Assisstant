from schemas.scraped_document import ScrapedDocument


def remove_duplicate_documents(
    documents: list[ScrapedDocument],
) -> list[ScrapedDocument]:

    unique_hashes = set()

    unique_documents = []

    for doc in documents:

        if doc.content_hash in unique_hashes:

            continue

        unique_hashes.add(
            doc.content_hash
        )

        unique_documents.append(doc)

    return unique_documents