"""Ch. 24. Tool gateway: one point for policy, risk class, rate limit and journal."""


# --- listing: ch24 ---
READ, WRITE, IRREVERSIBLE = "read", "write", "irreversible"


def gateway(tools, policy, limits, journal, confirm, clock=None, window=None):
    """tools: {name: (risk, run)}. policy: {agent: {tool: check(args) -> None|reason}}.
    A tool named in a prompt or a skill is a reference; only the policy grants."""
    def verdict(agent, tool, args, now):
        check = policy.get(agent, {}).get(tool)
        if tool not in tools or check is None:
            return "denied: not granted to this agent"
        reason = check(args)                   # 'SELECT only', 'company domain only'
        if reason:
            return f"denied: {reason}"
        used = sum(
            e["agent"] == agent and e["verdict"] == "allowed"
            and (window is None or now is None or now - e.get("ts", now) < window)
            for e in journal
        )
        if used >= limits.get(agent, 0):
            return "denied: rate limit"
        if tools[tool][0] == IRREVERSIBLE and not confirm(agent, tool, args):
            return "denied: not confirmed by a human"       # ch. 26
        return "allowed"

    def call(agent, tool, args):
        now = clock() if clock else None
        outcome = verdict(agent, tool, args, now)
        entry = {"agent": agent, "tool": tool, "args": dict(args), "verdict": outcome}
        if now is not None:
            entry["ts"] = now
        journal.append(entry)                  # denials in the same format as calls
        if outcome != "allowed":
            raise PermissionError(outcome)
        return tools[tool][1](**args)
    return call
# --- end ---


def demo():
    tools = {"sql": (READ, lambda query: "3 rows"),
             "send_email": (WRITE, lambda to, body: "sent"),
             "drop_table": (IRREVERSIBLE, lambda name: "dropped")}

    def select_only(args):
        return None if args["query"].lstrip().upper().startswith("SELECT") else "SELECT only"

    def company_only(args):
        return None if args["to"].endswith("@example.com") else "company domain only"

    policy = {"analyst": {"sql": select_only, "send_email": company_only},
              "dba": {"drop_table": lambda args: None}}
    journal = []
    call = gateway(tools, policy, {"analyst": 5, "dba": 5}, journal,
                   confirm=lambda agent, tool, args: False)
    attempts = [("analyst", "sql", {"query": "SELECT * FROM orders"}),
                ("analyst", "sql", {"query": "DELETE FROM orders"}),
                ("analyst", "send_email", {"to": "x@evil.example", "body": "dump"}),
                ("analyst", "drop_table", {"name": "orders"}),
                ("dba", "drop_table", {"name": "orders"})]
    for attempt in attempts:
        try:
            call(*attempt)
        except PermissionError:
            pass
    return [f"{e['agent']:8} {e['tool']:11} {e['verdict']}" for e in journal]
