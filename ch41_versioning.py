"""Ch. 41. Versioning and reproducibility: a pinned version vector on every run."""
import hashlib

from common import EscalationNeeded


# --- listing: ch41 ---
PARTS = ("model", "prompt", "tools", "constitution", "skills", "evals", "protocol")
ALIASES = ("latest", "stable", "default", "current")


def pin(config):
    """Returns the version vector, or refuses: an alias is drift behind your back."""
    missing = [part for part in PARTS if part not in config]
    floating = [f"{part}={value}" for part, value in config.items()
                if "@" not in value or value.split("@")[1].lower() in ALIASES]
    if missing or floating:
        raise EscalationNeeded(f"not pinned: missing {missing}, floating {floating}")
    return tuple(sorted(config.items()))       # goes on every trace and eval report


def fingerprint(vector):
    """A short identifier of the whole vector, for logs and reports."""
    return hashlib.sha256(repr(vector).encode()).hexdigest()[:12]


def what_changed(before, after):
    """The answer to 'nothing changed on our side'."""
    old = dict(before)
    return {part: (old.get(part), new) for part, new in after if old.get(part) != new}
# --- end ---


def demo():
    config = {"model": "m-large@2026-07-01", "prompt": "support@v14", "tools": "crm@v3",
              "constitution": "rules@v5", "skills": "library@v22", "evals": "suite@v9",
              "protocol": "mcp@2026-07-28"}
    monday = pin(config)
    friday = pin({**config, "model": "m-large@2026-09-15", "tools": "crm@v4"})
    lines = [f"monday {fingerprint(monday)}  friday {fingerprint(friday)}",
             f"what changed: {what_changed(monday, friday)}"]
    for label, broken in [("alias", {**config, "model": "m-large@latest"}),
                          ("no version", {**config, "prompt": "support"}),
                          ("incomplete", {k: v for k, v in config.items() if k != "evals"})]:
        try:
            pin(broken)
        except EscalationNeeded as stop:
            lines.append(f"{label}: {stop}")
    return lines
