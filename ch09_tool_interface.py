"""Ch. 9. Tool interface design: a tool is a product whose user is a model."""
import inspect
from functools import partial


# --- listing: ch09 ---
def search_docs(index, query, limit=3, cursor=0):
    """Search the product docs. Use for how-to questions, not for source code
    (that is search_codebase). Example: search_docs(query="reset password")."""
    if not isinstance(query, str) or len(query.strip()) < 3:
        return {"error": "query needs 3+ characters; try the key noun, e.g. 'refund'"}
    hits = [doc for doc in index if query.lower() in doc["text"].lower()]
    page = hits[cursor:cursor + limit]         # top-k, never everything
    more = cursor + limit < len(hits)
    return {"results": [{"id": d["id"], "snippet": d["text"][:60]} for d in page],
            "total": len(hits), "next_cursor": cursor + limit if more else None}


def call_tool(tools, name, args):
    """An error is also a prompt: say what went wrong and what to try."""
    if name not in tools:
        return {"error": f"no tool '{name}'; available: {sorted(tools)}"}
    signature = inspect.signature(tools[name])
    try:
        signature.bind(**args)
    except TypeError as error:
        return {"error": f"{name}: {error}; the signature is {name}{signature}"}
    return tools[name](**args)
# --- end ---


def demo():
    index = [{"id": f"doc-{i}", "text": f"How to reset a password, part {i}. " * 5}
             for i in range(1, 6)]
    tools = {"search_docs": partial(search_docs, index)}
    first = call_tool(tools, "search_docs", {"query": "password", "limit": 2})
    return [f"page 1 : {[r['id'] for r in first['results']]} of {first['total']}, "
            f"next_cursor={first['next_cursor']}",
            f"typo   : {call_tool(tools, 'search_doc', {'query': 'x'})['error']}",
            f"bad arg: {call_tool(tools, 'search_docs', {'q': 'password'})['error']}",
            f"short  : {call_tool(tools, 'search_docs', {'query': 'a'})['error']}"]
