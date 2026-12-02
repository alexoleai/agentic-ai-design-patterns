"""Ch. 73. Negotiated task allocation: announce, bid, bounded rounds, award as a lease."""
from common import EscalationNeeded


# --- listing: ch73 ---
def contract_net(task, bidders, max_cost, awards, load, max_rounds=3, max_load=3):
    """bidders: {name: bid(task, round) -> {"cost", "done_by", "note"} or None}.
    max_cost is the manager's reservation value. It lives here in the runtime: a
    bidder that could read it would bid exactly it."""
    held_by = awards.get(task["id"])           # the award is a lease on the task
    if held_by:
        raise EscalationNeeded(f"{task['id']} is already awarded to {held_by}")
    for round_no in range(1, max_rounds + 1):  # the runtime counts the rounds
        bids = {name: make_bid(task, round_no) for name, make_bid in bidders.items()}
        valid = {name: offer for name, offer in bids.items()
                 if offer and offer["cost"] <= max_cost
                 and offer["done_by"] <= task["deadline"]
                 and load[name] < max_load}    # measured load, not the bidder's claim
        if valid:
            winner = min(valid, key=lambda name: (valid[name]["cost"], name))
            awards[task["id"]] = winner
            load[winner] += 1
            return winner, valid[winner], round_no
    raise EscalationNeeded(f"no acceptable bid for {task['id']} in {max_rounds} rounds")
# --- end ---


def demo():
    task = {"id": "translate-manual", "deadline": 5}

    def studio(task, round_no):                # revises its price when asked again
        return {"cost": 90 - 20 * round_no, "done_by": 4, "note": "native reviewer included"}

    def freelancer(task, round_no):
        return {"cost": 35, "done_by": 9, "note": "cheap, but busy until next week"}

    def overloaded(task, round_no):
        return {"cost": 10, "done_by": 2, "note": "I can do it right now!"}

    bidders = {"studio": studio, "freelancer": freelancer, "overloaded": overloaded}
    awards, load = {}, {"studio": 0, "freelancer": 1, "overloaded": 3}
    winner, offer, round_no = contract_net(task, bidders, max_cost=60, awards=awards,
                                           load=load)
    lines = [f"awarded to {winner} in round {round_no}: {offer}",
             "freelancer missed the deadline; 'overloaded' claimed capacity it does not have"]
    try:
        contract_net(task, bidders, 60, awards, load)
    except EscalationNeeded as stop:
        lines.append(str(stop))
    try:
        contract_net({"id": "t2", "deadline": 5}, bidders, 20, awards, load)
    except EscalationNeeded as stop:
        lines.append(str(stop))
    return lines
