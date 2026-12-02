"""Ch. 53. Communication topologies: draw the graph first; every edge is a contract."""
from itertools import combinations

from common import EscalationNeeded


# --- listing: ch53 ---
def edges(topology, agents):
    """The communication graph, drawn before any code is written."""
    if topology == "chain":
        return list(zip(agents, agents[1:]))
    if topology == "star":                     # agents[0] coordinates; the rest
        return [(agents[0], agent) for agent in agents[1:]]     # never talk directly
    if topology == "mesh":
        return list(combinations(agents, 2))   # seams grow with the square
    raise ValueError(f"unknown topology '{topology}'")


def uncovered(graph, contracts):
    """Every edge needs a message format and an owner."""
    needed = {"format", "owner"}
    return [edge for edge in graph if not needed <= contracts.get(edge, {}).keys()]


def send(graph, journal, sender, receiver, message, max_messages=20):
    """Deliver one message, if the graph has that edge and the budget allows."""
    if (sender, receiver) not in graph and (receiver, sender) not in graph:
        raise PermissionError(f"no edge {sender} - {receiver} in the drawn graph")
    if len(journal) >= max_messages:           # a mesh, if you need one, is bounded
        raise EscalationNeeded(f"message budget of {max_messages} spent")
    journal.append((sender, receiver, message))    # every message is journaled
# --- end ---


def demo():
    team = ["lead", "search", "pricing", "legal", "writer"]
    lines = [f"{shape:5}: {len(edges(shape, team)):2} seams to contract, test and audit"
             for shape in ("chain", "star", "mesh")]
    star = edges("star", team)
    contracts = {edge: {"format": "report/v2", "owner": "platform"} for edge in star[:-1]}
    lines.append(f"star, edges without a contract: {uncovered(star, contracts)}")
    journal = []
    send(star, journal, "search", "lead", "3 sources found")
    try:
        send(star, journal, "search", "pricing", "psst, what did you find?")
    except PermissionError as error:
        lines.append(str(error))
    try:
        for n in range(30):
            send(edges("mesh", team), journal, "legal", "writer", f"comment {n}", 5)
    except EscalationNeeded as stop:
        lines.append(f"mesh: {stop}; journal has {len(journal)} messages")
    return lines
