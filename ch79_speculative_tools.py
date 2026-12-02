"""Ch. 79. Speculative tool execution: run the likely read early, serve it on exact match."""
from ch28_circuit_breaker import BudgetExhausted


# --- listing: ch79 ---
def normalise(call):
    """The form in which two calls are compared: name and tidy arguments."""
    name, args = call
    return name, tuple(sorted((key, str(value).strip().lower())
                              for key, value in args.items()))


def speculate(predicted, tool_class, run, budget, telemetry):
    """Dispatch the probable next call before the model has finished emitting it.
    tool_class comes from the gateway; the model never sees or sets it."""
    name, args = predicted
    if tool_class.get(name) != "read-only" or budget["calls"] == 0:
        return None                            # effectful tools are never speculated
    budget["calls"] -= 1                       # speculation spends the same tool budget
    telemetry.append(("speculative", name))    # tagged: not an agent decision (ch. 29)
    return normalise(predicted), run(name, args)


def resolve(actual, cached, run, budget, telemetry):
    """Only a speculated observation is ever used, never a speculated decision."""
    if cached is not None and cached[0] == normalise(actual):   # exact match, not
        telemetry.append(("hit", actual[0]))                    # 'close enough'
        return cached[1]
    if cached is not None:
        telemetry.append(("wasted", actual[0]))    # the price of a wrong guess
    if budget["calls"] == 0:                   # wasted guesses are paid from the
        raise BudgetExhausted("tool calls: budget spent")     # same budget (ch. 28)
    budget["calls"] -= 1
    telemetry.append(("call", actual[0]))
    return run(*actual)
# --- end ---


def demo():
    classes = {"get_order": "read-only", "refund": "effectful"}
    ran, telemetry, budget = [], [], {"calls": 10}

    def run(name, args):
        ran.append(name)
        return f"{name}{sorted(args.items())}"

    def turn(predicted, actual):
        cached = speculate(predicted, classes, run, budget, telemetry)
        return resolve(actual, cached, run, budget, telemetry)

    turn(("get_order", {"id": " 7 "}), ("get_order", {"id": 7}))
    turn(("get_order", {"id": 7}), ("get_order", {"id": 8}))
    turn(("refund", {"id": 7}), ("refund", {"id": 7}))
    return [f"telemetry: {telemetry}",
            f"tool executions: {ran} (the refund ran once, after the model asked for it)",
            f"budget left: {budget['calls']} of 10: speculation is not free"]
