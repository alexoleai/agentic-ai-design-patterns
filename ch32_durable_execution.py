"""Ch. 32. Durable execution: checkpoint before each action, resume without repeats."""
from common import EscalationNeeded


# --- listing: ch32 ---
SCHEMA = 2                                     # the version of the checkpoint format


def run_durably(steps, store, task_id, perform):
    """steps: [(name, action)]. perform(key, action) must be idempotent on key."""
    state = store.get(task_id) or {"schema": SCHEMA, "next": 0, "done": []}
    if state["schema"] != SCHEMA:              # resuming on new code is its own case
        raise EscalationNeeded(f"checkpoint has schema {state['schema']}, code has "
                               f"{SCHEMA}: migrate it or finish on the old version")
    for index in range(state["next"], len(steps)):
        name, action = steps[index]
        key = f"{task_id}:{index}"             # the deduplication key of this step
        store[task_id] = {**state, "in_flight": key}       # checkpoint BEFORE acting:
        result = perform(key, action)          # a crash here is 'in doubt', not lost
        state = {**state, "next": index + 1, "done": state["done"] + [[name, result]]}
        store[task_id] = {**state, "in_flight": None}      # results, not raw context
    return state["done"]


def idempotent(tool, ledger):
    """The receiving side (the gateway): the key is recorded with the effect, so the
    record outlives a crash of the caller. One key, one effect."""
    def perform(key, action):
        if key not in ledger:
            ledger[key] = tool(action)
        return ledger[key]
    return perform
# --- end ---


def demo():
    sent, ledger, store = [], {}, {}
    crash = iter([False, True, False, False, False])

    def send(action):
        sent.append(action)
        return f"ok:{action}"

    gateway = idempotent(send, ledger)         # outside the agent: it survives our crash

    def crashing(key, action):                 # the agent dies after the effect,
        result = gateway(key, action)          # before it can write its checkpoint
        if next(crash):
            raise SystemError("pod evicted")
        return result

    steps = [("draft", "write report"), ("mail", "email the CFO"), ("log", "file it")]
    try:
        run_durably(steps, store, "T1", crashing)
    except SystemError as error:
        lines = [f"crash: {error}; the checkpoint says {store['T1']['in_flight']} was "
                 "in flight"]
    done = run_durably(steps, store, "T1", gateway)
    lines.append(f"resumed and finished: {[name for name, _ in done]}")
    lines.append(f"effects in the world: {sent}")
    lines.append("the CFO got one email" if sent.count("email the CFO") == 1 else "TWO emails")
    store["T2"] = {"schema": 1, "next": 1, "done": []}
    try:
        run_durably(steps, store, "T2", gateway)
    except EscalationNeeded as stop:
        lines.append(str(stop))
    return lines
