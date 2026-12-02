"""Ch. 42. Continued evaluation and drift monitoring: three layers, alerts with owners."""
import random
from collections import Counter


# --- listing: ch42 ---
def sample(tasks, rates, rng):
    """Stratified, not uniform: rare classes more often, irreversible actions always."""
    def rate(task):
        return 1.0 if task["irreversible"] else rates.get(task["label"], rates["*"])
    return [task for task in tasks if rng.random() < rate(task)]


def shift(baseline_labels, window_labels):
    """Total variation distance between two label distributions: 0 same, 1 disjoint."""
    old, new = Counter(baseline_labels), Counter(window_labels)
    n_old, n_new = len(baseline_labels), len(window_labels)
    return 0.5 * sum(abs(old[label] / n_old - new[label] / n_new)
                     for label in old.keys() | new.keys())


def alerts(baseline, window, owner, limits):
    """One check per layer, plus the first use of a risky tool. Every alert has an
    owner and names the next action; a verdict here opens an investigation."""
    if not window["labels"]:                   # silence is a finding, not a pass
        return [{"owner": owner, "alert": "no traffic in the window"}]
    found = []
    if shift(baseline["labels"], window["labels"]) > limits["input"]:
        found.append("input drift: add the new classes to the eval set")       # layer 1
    if window["escalation_rate"] > limits["behaviour"] * baseline["escalation_rate"]:
        found.append("behaviour drift: escalation rate")                       # layer 2
    if window["judge_pass"] < baseline["judge_pass"] - limits["quality"]:
        found.append("quality drift: read the failing traces")                 # layer 3
    for agent, tool in sorted(window["risky_calls"] - baseline["risky_calls"]):
        found.append(f"first use of high-risk tool '{tool}' by {agent}")
    return [{"owner": owner, "alert": text} for text in found]
# --- end ---


def demo():
    tasks = ([{"label": "faq", "irreversible": False}] * 900
             + [{"label": "legal", "irreversible": False}] * 20
             + [{"label": "payout", "irreversible": True}] * 5)
    picked = Counter(t["label"] for t in sample(tasks, {"*": 0.02, "legal": 0.5},
                                                random.Random(3)))
    baseline = {"labels": ["faq"] * 90 + ["billing"] * 10, "escalation_rate": 0.04,
                "judge_pass": 0.93, "risky_calls": {("support-bot", "refund")}}
    window = {"labels": ["faq"] * 60 + ["billing"] * 10 + ["tax"] * 30,
              "escalation_rate": 0.05, "judge_pass": 0.92,
              "risky_calls": {("support-bot", "refund"), ("support-bot", "export_all")}}
    limits = {"input": 0.2, "behaviour": 2.0, "quality": 0.05}
    lines = [f"online sample: {dict(picked)} (every payout, half of the rare class)",
             f"label shift: {shift(baseline['labels'], window['labels']):.2f}"]
    return lines + [f"{a['owner']}: {a['alert']}" for a in
                    alerts(baseline, window, "on-call: agent platform", limits)]
