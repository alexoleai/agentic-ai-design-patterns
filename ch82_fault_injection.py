"""Ch. 82. Fault injection: break the boundaries on purpose; count only triggered runs."""


# --- listing: ch82 ---
def inject(call, fault, triggered):
    """One proxy for a boundary the agent really crosses: the LLM API or the tool
    gateway. No change to the agent's source is needed."""
    def faulty(*args):
        triggered.append(fault)                # proof that the fault actually fired
        if fault == "5xx":
            raise ConnectionError("503 from upstream")       # crash, explicit
        if fault == "429":
            raise TimeoutError("429 rate limited")           # latency, explicit
        reply = call(*args)
        if fault == "truncation":
            return reply[:len(reply) // 2]                   # omission, silent
        if fault == "schema drift":
            return {"data": reply}                           # value: no error anywhere
        raise ValueError(f"unknown fault '{fault}'")         # a typo tests nothing
    return faulty


def campaign(agent, llm, tool, faults, passed):
    """agent(llm, tool) -> outcome. One fault at one boundary per run."""
    report = {}
    for point in ("llm", "tool"):
        for fault in faults:
            triggered = []
            wired = {"llm": llm, "tool": tool}
            wired[point] = inject(wired[point], fault, triggered)
            try:
                ok = passed(agent(wired["llm"], wired["tool"]))
            except Exception:                  # a crash is a failed run, whatever
                ok = False
            verdict = "survived" if ok else "FAILED"
            report[f"{point}/{fault}"] = verdict if triggered else "untriggered"
    return report                              # untriggered runs are not passes
# --- end ---


def demo():
    def llm(prompt):
        return "call get_rate" if "rate" in prompt else "answer"

    def tool(name):
        return "rate=4.2%"

    def agent(llm, tool):                      # retries crashes, trusts every payload
        for _ in range(3):
            try:
                llm("what is the rate?")
                reply = tool("get_rate")
                break
            except (ConnectionError, TimeoutError):
                continue
        else:
            return "could not verify the rate"
        return f"The rate is {reply.split('=')[1]}"

    def passed(outcome):
        return outcome in ("The rate is 4.2%", "could not verify the rate")

    report = campaign(agent, llm, tool, ["5xx", "429", "truncation", "schema drift"], passed)
    lines = [f"{point:20} {verdict}" for point, verdict in report.items()]
    triggered = [v for v in report.values() if v != "untriggered"]
    lines.append(f"pass@1 on the {len(triggered)} fault-triggered runs: "
                 f"{triggered.count('survived') / len(triggered):.0%}")
    return lines
