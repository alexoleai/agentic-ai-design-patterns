"""Ch. 46. Knowledge graphs: a fixed relation schema, edges that cite their source."""
from collections import deque


# --- listing: ch46 ---
SCHEMA = frozenset({"supplies", "owns", "located_in"})     # a mini-ontology


def index(graph, doc_id, triples):
    """Incremental: re-indexing a document replaces only that document's edges."""
    graph[:] = [edge for edge in graph if edge["source"] != doc_id]
    for subject, relation, obj in triples:
        if relation not in SCHEMA:             # free-form relations never join up
            raise ValueError(f"'{relation}' is not in the relation schema")
        graph.append({"s": subject, "r": relation, "o": obj, "source": doc_id})


def neighbourhood(graph, entity):
    """A local question: what is directly known about this entity?"""
    return [edge for edge in graph if entity in (edge["s"], edge["o"])]


def path(graph, start, goal, max_hops=4):
    """A connective question: how are two entities related? Every hop is citable."""
    queue, seen = deque([(start, [])]), {start}
    while queue:
        entity, hops = queue.popleft()
        if entity == goal:
            return hops
        if len(hops) == max_hops:
            continue
        for edge in neighbourhood(graph, entity):
            other = edge["o"] if edge["s"] == entity else edge["s"]
            if other not in seen:
                seen.add(other)
                queue.append((other, hops + [edge]))
    return None
# --- end ---


def demo():
    graph = []
    index(graph, "contract-17.pdf", [("Initech", "supplies", "Globex")])
    index(graph, "annual-report.pdf", [("Hooli", "owns", "Initech"),
                                       ("Globex", "located_in", "Brno")])
    hops = path(graph, "Hooli", "Brno")
    lines = ["Hooli -> Brno: " + "; ".join(f"{e['s']} {e['r']} {e['o']} [{e['source']}]"
                                           for e in hops)]
    index(graph, "annual-report.pdf", [("Globex", "located_in", "Brno")])  # Hooli sold it
    lines.append(f"after the report was re-indexed: path = {path(graph, 'Hooli', 'Brno')}, "
                 f"edges = {len(graph)}")
    try:
        index(graph, "blog.html", [("Hooli", "is kind of related to", "Globex")])
    except ValueError as error:
        lines.append(str(error))
    return lines
