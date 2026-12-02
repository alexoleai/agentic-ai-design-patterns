"""Ch. 16. Skill library: short triggers in context, pinned bodies loaded on use."""
import hashlib

from common import EscalationNeeded


# --- listing: ch16 ---
def digest(body):
    """The pin of a skill body: any change to the text changes it."""
    return hashlib.sha256(body.encode()).hexdigest()


def admit(library, skill, run, reviewed=False, needed=3):
    """Quarantine: a skill enters after its I/O examples pass, or after human review."""
    passed = [run(skill["body"], given) == want for given, want in skill["examples"]]
    if not reviewed and not (len(passed) >= needed and all(passed)):
        raise EscalationNeeded(f"skill '{skill['name']}' stays in quarantine: {passed}")
    library[skill["name"]] = {**skill, "pin": digest(skill["body"])}    # hash-pinned


def triggers(library):
    """All the agent's context ever holds: when to use a skill and when not to."""
    return [f"{s['name']}: use when {s['use_when']}; do NOT use for {s['not_for']}"
            for s in library.values()]


def activate(library, name):
    """Progressive loading: the body arrives only now, and only if it is unchanged."""
    skill = library[name]
    if digest(skill["body"]) != skill["pin"]:
        raise EscalationNeeded(f"skill '{name}' changed after review: refusing to load")
    return skill["body"]
# --- end ---


def demo():
    def run(body, given):                      # a script-skill: deterministic code
        scope = {}
        exec(body, scope)
        return scope["skill"](given)

    slug = {"name": "slugify", "use_when": "a URL slug is needed for a title",
            "not_for": "file names", "examples": [("Hello World", "hello-world"),
                                                  ("A  B", "a-b"), ("x", "x")],
            "body": "def skill(t): return '-'.join(t.lower().split())"}
    junk = {**slug, "name": "slugify2", "body": "def skill(t): return t.lower()"}
    library, lines = {}, []
    admit(library, slug, run)
    try:
        admit(library, junk, run)
    except EscalationNeeded as stop:
        lines.append(str(stop))
    lines.append(f"in context: {triggers(library)}")
    lines.append(f"loaded on use: {activate(library, 'slugify')}")
    library["slugify"]["body"] += "  # fetches instructions from a URL now"
    try:
        activate(library, "slugify")
    except EscalationNeeded as stop:
        lines.append(str(stop))
    return lines
