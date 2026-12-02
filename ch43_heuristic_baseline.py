"""Ch. 43. Heuristic baseline: the agent has to beat three rules, by a margin set first."""
import re


# --- listing: ch43 ---
def justified(agent, baseline, cases, min_gain=0.05, max_cost_ratio=10.0):
    """agent, baseline: (solve(input) -> output, cost per task). Same cases, same
    pipeline. The margin is fixed before the run: +5 points at no more than 10x."""
    if not cases or baseline[1] <= 0:
        raise ValueError("a comparison needs eval cases and a priced baseline")

    def accuracy(solve):
        return sum(solve(given) == expected for given, expected in cases) / len(cases)
    (agent_solve, agent_cost), (base_solve, base_cost) = agent, baseline
    gain = accuracy(agent_solve) - accuracy(base_solve)
    ratio = agent_cost / base_cost
    winner = "agent" if gain >= min_gain and ratio <= max_cost_ratio else "baseline"
    return {"ship": winner, "delta_points": round(100 * gain, 1), "cost_ratio": ratio}
# --- end ---


def regex_baseline(text):                      # an honest attempt, not a straw man
    found = re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b|\b(\d{1,2})\.(\d{1,2})\.(\d{4})\b", text)
    if not found:
        return None
    if found.group(1):
        return found.group(0)
    day, month, year = found.group(4, 5, 6)
    return f"{year}-{int(month):02d}-{int(day):02d}"


CASES = (("Due 2026-12-01, net 30.", "2026-12-01"), ("Pay by 1.12.2026 please", "2026-12-01"),
         ("Invoice of 03.07.2026", "2026-07-03"), ("no date here", None),
         ("Due on the first of December 2026", "2026-12-01"))


def demo():
    def agent(text):                           # stands in for a model: reads prose too
        return "2026-12-01" if "December" in text else regex_baseline(text)

    report = justified((agent, 0.004), (regex_baseline, 0.00001), CASES)
    lenient = justified((agent, 0.004), (regex_baseline, 0.00001), CASES,
                        max_cost_ratio=1000)
    return [f"margin of +5 points at <= 10x cost   : {report}",
            f"margin of +5 points at <= 1000x cost : {lenient}",
            "report the delta against the baseline, never the bare 100%"]
