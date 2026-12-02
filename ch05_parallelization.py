"""Ch. 5. Parallelization: sectioning and voting, with a deadline, counted in code."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, wait
from functools import partial

from common import EscalationNeeded


# --- listing: ch05 ---
def in_parallel(calls, timeout):
    """Start every call at once; give the slowest branch a deadline."""
    pool = ThreadPoolExecutor(max_workers=max(1, len(calls)))
    futures = [pool.submit(call) for call in calls]
    wait(futures, timeout=timeout)
    pool.shutdown(wait=False, cancel_futures=True)     # do not block on stragglers
    return futures


def section(llm, aspects, data, timeout=30.0):
    """Sectioning: different subtasks side by side; every part is required."""
    calls = [partial(llm, instruction, data) for instruction in aspects.values()]
    results = dict(zip(aspects, in_parallel(calls, timeout)))
    late = [name for name, future in results.items() if not future.done()]
    if late:
        raise EscalationNeeded(f"no result in {timeout}s from: {late}")
    return {name: future.result() for name, future in results.items()}


def vote(llm, instruction, data, n=5, quorum=3, timeout=30.0):
    """Voting: the same question n times (sample at temperature > 0)."""
    futures = in_parallel([partial(llm, instruction, data)] * n, timeout)
    answers = [f.result().strip().lower()
               for f in futures if f.done() and f.exception() is None]
    if len(answers) < quorum:                          # "k out of n is enough"
        raise EscalationNeeded(f"only {len(answers)} of {n} passes returned")
    winner, count = Counter(answers).most_common(1)[0]  # counted in code, not by an LLM
    if count * 2 <= len(answers):
        raise EscalationNeeded(f"no majority: {dict(Counter(answers))}")
    return winner, count / len(answers)                # the share signals confidence
# --- end ---


def demo():
    canned = {"Check security:": "no secrets",
              "Check performance:": "one N+1 query",
              "Check style:": "ok"}
    aspects = {"security": "Check security:", "performance": "Check performance:",
               "style": "Check style:"}
    parts = section(lambda instruction, data: canned[instruction], aspects, "<diff>")
    replies = iter(["Unsafe", "safe", "unsafe ", "unsafe", "safe"])
    answer, share = vote(lambda instruction, data: next(replies),
                         "Is this message safe? Reply safe or unsafe:", "<the message>")
    return [f"section -> {parts}", f"vote    -> {answer} (agreement {share:.0%})"]
