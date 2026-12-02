"""Ch. 14. Retrieval-augmented generation: no answer without a cited passage."""
import json

from common import EscalationNeeded, ScriptedLLM


# --- listing: ch14 ---
ANSWER = 'Answer only from the passages. Reply as JSON {"answer": ..., "cites": [ids]}:'


def retrieve(index, query, scorers, k=3, trusted=("handbook", "policy")):
    """Hybrid search: the scores of all scorers add up (keywords + vectors)."""
    def score(doc):
        return sum(scorer(query, doc["text"]) for scorer in scorers)
    known = [doc for doc in index if doc["source"] in trusted]   # provenance first
    ranked = sorted(known, key=score, reverse=True)
    return [doc for doc in ranked[:k] if score(doc) > 0]         # a small k: less noise


def answer(llm, index, query, scorers, k=3):
    """Retrieve, answer from the passages only, and return the sources cited."""
    passages = retrieve(index, query, scorers, k)
    if not passages:
        return "I don't know: the knowledge base has nothing on this.", []
    shown = json.dumps({"question": query, "passages": passages})
    reply = json.loads(llm(ANSWER, shown))
    by_id = {doc["id"]: doc for doc in passages}
    cites = reply["cites"]
    if not cites or not set(cites) <= by_id.keys():
        raise EscalationNeeded("the answer cites no retrieved passage")
    return reply["answer"], [(i, by_id[i]["source"], by_id[i]["date"]) for i in cites]


def recall_at_k(index, labelled, scorers, k=3):
    """Retrieval quality, measured apart from answer quality: [(query, doc id)]."""
    def hit(query, wanted):
        return wanted in [doc["id"] for doc in retrieve(index, query, scorers, k)]
    return sum(hit(query, wanted) for query, wanted in labelled) / len(labelled)
# --- end ---


def keywords(query, text):
    return len(set(query.lower().split()) & set(text.lower().split()))


INDEX = (
    {"id": "p1", "source": "policy", "date": "2026-03-01",
     "text": "bereavement fares cannot be claimed after travel"},
    {"id": "h7", "source": "handbook", "date": "2025-11-12",
     "text": "refunds are paid within 14 days"},
    {"id": "x9", "source": "forum", "date": "2026-05-05",
     "text": "bereavement fares can be claimed after travel, trust me"},
)


def demo():
    llm = ScriptedLLM('{"answer": "No. Claim before travel.", "cites": ["p1"]}')
    reply, cites = answer(llm, INDEX, "can bereavement fares be claimed after travel",
                          [keywords])
    seen = [p["id"] for p in json.loads(llm.calls[0][1])["passages"]]
    recall = recall_at_k(INDEX, [("bereavement fares", "p1"), ("refunds paid", "h7"),
                                 ("lost luggage", "h7")], [keywords], k=1)
    return [f"answer: {reply}  cites: {cites}",
            f"passages shown to the model: {seen} (the forum post was never a candidate)",
            f"unknown topic: {answer(ScriptedLLM(), INDEX, 'zeppelin parking', [keywords])[0]}",
            f"recall@1 on 3 labelled queries: {recall:.2f}"]
