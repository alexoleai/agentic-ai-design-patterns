"""Ch. 39. Exploration and discovery (experimental): only verified findings are kept."""


# --- listing: ch39 ---
def explore(propose, attempt, verify, library, budget, per_goal=3):
    """propose(library, dropped) -> the next goal, or None. verify(goal, result) must
    be cheap and objective: an environment, a test, an experiment."""
    if verify is None:
        raise ValueError("no verifier: this would produce a catalogue of guesses")
    dropped = []
    while budget > 0:
        goal = propose(library, dropped)       # the agent sets its own curriculum
        if goal is None or goal in library or goal in dropped:
            break                              # never rediscover the discovered
        for _ in range(min(per_goal, budget)):     # a budget per branch (ch. 28)
            budget -= 1
            result = attempt(goal, library)    # may build on earlier findings
            if verify(goal, result):
                library[goal] = result         # back into the knowledge library
                break
        else:
            dropped.append(goal)
    return dropped
# --- end ---


def demo():
    curriculum = ["add", "double", "square", "halve-exactly"]

    def propose(library, dropped):
        return next((g for g in curriculum if g not in library and g not in dropped), None)

    guesses = {"add": ["lambda a, b: a - b", "lambda a, b: a + b"],
               "double": ["lambda a: add(a, a)"], "square": ["lambda a: a * a"],
               "halve-exactly": ["lambda a: a // 2"] * 3}
    tries = {goal: iter(options) for goal, options in guesses.items()}

    def attempt(goal, library):
        return next(tries[goal])

    tests = {"add": ((2, 3), 5), "double": ((4,), 8), "square": ((3,), 9),
             "halve-exactly": ((3,), 1.5)}

    def verify(goal, source):
        scope = {}
        for name, code in library.items():     # earlier findings are callable
            scope[name] = eval(code, scope)
        args, expected = tests[goal]
        return eval(source, scope)(*args) == expected

    library = {}
    dropped = explore(propose, attempt, verify, library, budget=10)
    return [f"library: {library}", f"dropped after 3 failed attempts: {dropped}",
            "'double' was built on the verified 'add'"]
