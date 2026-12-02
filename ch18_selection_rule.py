"""Ch. 18. The selection rule: one agent or several, decided by four questions."""


# --- listing: ch18 ---
def choose(*, cheap_verifier, separable_state, exceeds_one_window, real_parallelism,
           value_justifies_cost, workers_unknown=False, long_autonomous_run=False):
    """The procedure of ch. 18, in its order. Test the cause, not the symptom."""
    if not cheap_verifier:                     # step 1: parallelism would multiply
        return "one agent + a human in the loop (ch. 26)"       # divergence
    if not separable_state:                    # step 2: weakly coupled zones?
        return "one agent + context engineering (ch. 13)"
    if not (exceeds_one_window or real_parallelism):    # step 3
        return "one agent"
    if not value_justifies_cost:               # step 4: ~15x tokens for research
        return "one agent"
    form = "orchestrator-subagents (ch. 19)"
    if workers_unknown:                        # nobody keeps a registry of workers
        form = "blackboard (ch. 21)"
    harness = " + harness and oracle (ch. 58)" if long_autonomous_run else ""
    return form + harness
# --- end ---


def demo():
    research = dict(cheap_verifier=True, separable_state=True, exceeds_one_window=True,
                    real_parallelism=True, value_justifies_cost=True)
    return [
        f"broad reading task      -> {choose(**research)}",
        f"same, shifting workers  -> {choose(**research, workers_unknown=True)}",
        f"same, runs for days     -> {choose(**research, long_autonomous_run=True)}",
        f"same, but no verifier   -> {choose(**{**research, 'cheap_verifier': False})}",
        f"coupled writing task    -> {choose(**{**research, 'separable_state': False})}",
        f"fits in one window      -> "
        f"{choose(**{**research, 'exceeds_one_window': False, 'real_parallelism': False})}",
    ]
