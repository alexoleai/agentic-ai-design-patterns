"""Ch. 50. Privacy by design: minimise what enters, redact at every boundary, expire."""
import re


# --- listing: ch50 ---
PII = (("email", re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")),
       ("card", re.compile(r"\b(?:\d{4}[ -]?){3}\d{4}\b")),
       ("phone", re.compile(r"\+\d[\d ]{7,14}\d")))


def scoped(record, needed):
    """Minimisation: the context gets the fields this task needs, nothing else."""
    return {field: record[field] for field in needed}


def redact(text):
    """Deterministic, at three boundaries: memory, logs, outbound actions."""
    for kind, pattern in PII:
        text = pattern.sub(f"[{kind}]", text)
    return text


def check_prompt(system_prompt, secrets):
    """The system prompt is extractable: nothing valuable may be written in it."""
    present = [name for name, value in secrets.items() if value in system_prompt]
    if present:
        raise ValueError(f"secrets in the system prompt: {present}")
    return system_prompt


def expire(entries, today, retention_days):
    """Retention: keep only what is younger than the limit."""
    return [entry for entry in entries if today - entry["day"] <= retention_days]


def erase(stores, user):
    """A deletion request must be executable across every store."""
    removed = {}
    for name, entries in stores.items():
        removed[name] = sum(entry["user"] == user for entry in entries)
        entries[:] = [entry for entry in entries if entry["user"] != user]
    return removed
# --- end ---


def demo():
    customer = {"name": "Eva", "email": "eva@example.com", "card": "4111 1111 1111 1111",
                "plan": "pro", "open_ticket": "invoice 7 is wrong"}
    context = scoped(customer, ["plan", "open_ticket"])
    note = "Eva (eva@example.com, +420 601 234 567) paid with 4111 1111 1111 1111."
    stores = {"memory": [{"user": "eva", "day": 1, "text": redact(note)},
                         {"user": "bob", "day": 2, "text": "prefers email"}],
              "logs": [{"user": "eva", "day": 1, "text": redact(note)},
                       {"user": "eva", "day": 95, "text": "asked about invoice 7"}]}
    lines = [f"context for the ticket task: {context}",
             f"what memory and logs store : {stores['memory'][0]['text']}"]
    try:
        check_prompt("You are a support bot. API key: sk-live-9f2c", {"api key": "sk-live-9f2c"})
    except ValueError as error:
        lines.append(str(error))
    stores["logs"] = expire(stores["logs"], today=100, retention_days=30)
    lines.append(f"logs after 30-day retention: {len(stores['logs'])} entry")
    lines.append(f"erasure request for eva    : removed {erase(stores, 'eva')}; "
                 f"memory keeps {[e['user'] for e in stores['memory']]}")
    return lines
