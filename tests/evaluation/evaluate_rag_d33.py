import json
import time

from knowledgehub.config.settings import get_settings
from knowledgehub.rag import answer_question
from knowledgehub.retrieval import hybrid_search, keyword_search, rerank_search, similarity_search


def load_golden_questions():
    path = get_settings().data_evaluation_dir / "rag_golden_questions.json"
    return json.loads(path.read_text(encoding="utf-8"))


def evaluate_retrieval(questions=None, top_k=5):
    questions = questions or load_golden_questions()
    answerable = [q for q in questions if not q.get("unanswerable")]

    methods = {
        "dense": similarity_search,
        "bm25": keyword_search,
        "hybrid": hybrid_search,
        "rerank": rerank_search,
    }
    summary = {}

    for name, fn in methods.items():
        print(f"Evaluating retrieval: {name}...", flush=True)
        start = time.perf_counter()
        recalls, mrrs = [], []

        for q in answerable:
            docs = fn(q["question"], k=top_k)
            retrieved_ids = [d.metadata["document_id"] for d in docs]
            expected = set(q["expected_sources"])

            recalls.append(len(expected & set(retrieved_ids)) / len(expected))
            rr = 0.0
            for rank, doc_id in enumerate(retrieved_ids, start=1):
                if doc_id in expected:
                    rr = 1.0 / rank
                    break
            mrrs.append(rr)

        summary[name] = {
            "recall_at_5": round(sum(recalls) / len(recalls), 3),
            "mrr": round(sum(mrrs) / len(mrrs), 3),
            "latency_sec": round(time.perf_counter() - start, 3),
        }
        print(f"  done {name}: {summary[name]}", flush=True)
    return summary


def evaluate_answers(questions=None, method="hybrid", delay_sec=1.5):
    questions = questions or load_golden_questions()
    citation_ok, abstention_ok, fact_scores, latencies = [], [], [], []

    for q in questions:
        start = time.perf_counter()
        res = answer_question(q["question"], method=method, top_k=5)
        latencies.append(time.perf_counter() - start)

        is_unanswerable = bool(q.get("unanswerable", False))
        abstention_ok.append(res["abstained"] == is_unanswerable)

        supplied_ids = {c["document_id"] for c in res["retrieved_chunks"]}
        if is_unanswerable:
            citation_ok.append(len(res["citations"]) == 0)
        else:
            cited_ids = {c["document_id"] for c in res["citations"]}
            citation_ok.append(bool(cited_ids) and cited_ids.issubset(supplied_ids))

            answer_lower = res["answer"].lower()
            facts = q.get("answer_facts", [])
            matched = sum(1 for f in facts if any(w in answer_lower for w in f.lower().split() if len(w) > 3))
            fact_scores.append(matched / len(facts) if facts else 1.0)

        if delay_sec:
            time.sleep(delay_sec)

    return {
        "method": method,
        "questions": len(questions),
        "citation_validity": round(sum(citation_ok) / len(citation_ok), 3),
        "abstention_accuracy": round(sum(abstention_ok) / len(abstention_ok), 3),
        "fact_coverage": round(sum(fact_scores) / len(fact_scores), 3),
        "avg_latency_sec": round(sum(latencies) / len(latencies), 2),
    }


if __name__ == "__main__":
    print("=== Retrieval Comparison (20 Golden Questions) ===")
    print(json.dumps(evaluate_retrieval(), indent=2))
