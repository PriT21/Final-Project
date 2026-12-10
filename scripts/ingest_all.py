import json

from knowledgehub.config.settings import get_settings
from knowledgehub.ingestion import get_vector_store, index_documents


def main() -> None:
    settings = get_settings()
    run_result = index_documents(settings=settings)
    print("Ingestion summary:")
    print(json.dumps(run_result, indent=2))

    store = get_vector_store(settings)
    sample_queries = {
        "policy": "own-damage cover front bumper accidental collision",
        "sop": "documents and photos required before surveyor assignment",
        "historical_claim": "historical engine failure without accidental event",
    }
    print("\nSample retrieval per source group:")
    for source_type, query in sample_queries.items():
        doc = store.similarity_search(query, k=1, filter={"source_type": source_type})[0]
        meta = doc.metadata
        preview = doc.page_content[:140].replace("\n", " ")
        print(f"- [{source_type}] id={meta['chunk_id']} doc={meta['document_id']} page={meta['page']}")
        print(f"  preview: {preview}...")


if __name__ == "__main__":
    main()
