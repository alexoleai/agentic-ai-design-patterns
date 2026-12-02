"""Ch. 80. Asynchronous tool call: a handle now, the result later, no handle leaked."""


# --- listing: ch80 ---
PENDING = ("working", "input_required")


def start(handles, owner, call, now, ttl=600):
    """A long-running tool returns at once. The model gets a short handle, the
    runtime records who owns it and until when."""
    task_id = call()
    handles[task_id] = {"owner": owner, "expires": now + ttl, "cancelled": False}
    return task_id


def collect(handles, task_id, get, now):
    """Polled by the runtime with backoff, never by the model. None = not yet."""
    if task_id not in handles:
        raise KeyError(f"unknown or already collected handle {task_id!r}")
    reply = get(task_id)
    if reply["status"] in PENDING:
        if now >= handles[task_id]["expires"]:
            del handles[task_id]
            raise TimeoutError(f"task {task_id} outlived its TTL")
        return None
    del handles[task_id]                       # resolved: the handle is gone
    if reply["status"] == "failed":            # a protocol failure is an exception
        raise ConnectionError(f"task {task_id} failed: {reply['result']}")
    return {"status": reply["status"],         # a domain error is a normal observation
            "observation": "error" if reply.get("isError") else "ok",
            "result": str(reply["result"])[:200]}      # the full artifact stays outside


def cancel(handles, task_id, request_cancel):
    """Cancel is a request, not a guarantee: the handle stays until collected."""
    if task_id not in handles:
        raise KeyError(f"unknown or already collected handle {task_id!r}")
    request_cancel(task_id)
    handles[task_id]["cancelled"] = True


def drain(handles, owner, request_cancel):
    """Before an agent exits (ch. 63): every handle it owns is cancelled and listed."""
    mine = [task_id for task_id, handle in handles.items() if handle["owner"] == owner]
    for task_id in mine:
        cancel(handles, task_id, request_cancel)
    return mine                                # still to be collected by the reaper
# --- end ---


def demo():
    server = {"build-1": {"status": "working", "result": ""},
              "tests-2": {"status": "working", "result": ""}}
    queue, handles, cancels = iter(server), {}, []

    build = start(handles, "agent-a", lambda: next(queue), now=0)
    tests = start(handles, "agent-a", lambda: next(queue), now=0)
    lines = [f"t=0  : two handles at once, the agent keeps working; build: "
             f"{collect(handles, build, server.get, now=5)}"]
    server[build] = {"status": "completed", "result": "artifact s3://ci/build-1.tar"}
    lines.append(f"t=60 : {collect(handles, build, server.get, now=60)}")
    cancel(handles, tests, cancels.append)
    server[tests] = {"status": "completed", "result": "2 tests failed", "isError": True}
    lines.append(f"t=70 : cancelled, but it finished anyway: "
                 f"{collect(handles, tests, server.get, now=70)}")
    lines.append(f"handles left: {handles}")
    start(handles, "agent-a", lambda: "deploy-3", now=80)
    lines.append(f"on exit, cancelled and handed to the reaper: "
                 f"{drain(handles, 'agent-a', cancels.append)}")
    return lines
