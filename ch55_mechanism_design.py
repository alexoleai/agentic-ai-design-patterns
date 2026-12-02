"""Ch. 55. Mechanism design: choose rules under which telling the truth pays; test it."""


# --- listing: ch55 ---
def second_price(bids):
    """bids: {agent: bid}. The highest bid wins and pays the second-highest bid."""
    if not bids:
        return None, 0.0                       # nobody bid: nothing is allocated
    ranked = sorted(bids.items(), key=lambda item: (-item[1], item[0]))
    return ranked[0][0], (ranked[1][1] if len(ranked) > 1 else 0.0)


def pay_as_bid(bids):
    """The tempting rule. It rewards shading the bid."""
    if not bids:
        return None, 0.0
    winner = max(sorted(bids), key=bids.get)
    return winner, bids[winner]


def profitable_lies(mechanism, values, lies):
    """Do not trust the theorem, test it on your own agents: is there any bid that
    beats bidding one's true value, with the others held fixed?"""
    def utility(agent, bids):
        winner, price = mechanism(bids)
        return values[agent] - price if winner == agent else 0.0
    found = []
    for agent, value in values.items():
        honest = utility(agent, values)
        for lie in lies:
            gain = utility(agent, {**values, agent: lie}) - honest
            if gain > 1e-9:
                found.append((agent, lie, round(gain, 2)))
    return found
# --- end ---


def demo():
    values = {"agent-a": 10.0, "agent-b": 7.0, "agent-c": 4.0}
    lies = [v / 2 for v in range(0, 31)]       # every bid from 0 to 15 in steps of 0.5
    best_lie = max(profitable_lies(pay_as_bid, values, lies), key=lambda lie: lie[2])
    return [f"second price: {second_price(values)}  (true value 10, pays 7)",
            f"pay-as-bid  : {pay_as_bid(values)}",
            f"profitable lies under second price: {profitable_lies(second_price, values, lies)}",
            f"profitable lies under pay-as-bid  : "
            f"{len(profitable_lies(pay_as_bid, values, lies))}, best {best_lie}"]
