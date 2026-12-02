"""Ch. 75. Adaptive clarification: look it up first, ask only what changes the decision."""
from common import EscalationNeeded


# --- listing: ch75 ---
def resolve(gap, context, answers, defaults, ask):
    """gap: {"name", "scope", "question", "why", "consequential"}. Returns
    (value, where it came from). answers is durable state: it survives compaction."""
    name, scope = gap["name"], gap["scope"]
    if name in context:                        # retrieve before asking
        return context[name], "found in the task context"
    if (name, scope) in answers:               # an answer holds for its scope only:
        return answers[(name, scope)], "answered earlier"     # staging != production
    if not gap["consequential"] and name in defaults:
        return defaults[name], "documented default"            # routine and reversible
    reply = ask(f"{gap['question']} It decides {gap['why']}.")   # the decision boundary
    if reply is None:                          # nobody answered: never guess here
        raise EscalationNeeded(f"blocked on '{name}': stop this action, go on with "
                               "the work that does not depend on it")
    answers[(name, scope)] = reply
    return reply, "asked"
# --- end ---


def demo():
    asked, answers = [], {}

    def ask(question):
        asked.append(question)
        return "eu-central" if "region" in question else None

    def gap(name, scope, consequential, question="?", why="nothing much"):
        return {"name": name, "scope": scope, "consequential": consequential,
                "question": question, "why": why}

    context, defaults = {"service": "billing-api"}, {"log_level": "info"}
    region = gap("region", "staging", True, "Which region should I deploy to?",
                 "where customer data will live")

    def look(a_gap):
        return resolve(a_gap, context, answers, defaults, ask)

    lines = [f"service  : {look(gap('service', 'staging', True))}",
             f"log level: {look(gap('log_level', 'staging', False))}",
             f"region   : {look(region)}",
             f"region   : {look(region)}"]
    try:
        resolve({**region, "scope": "production"}, context, answers,
                defaults, lambda question: None)
    except EscalationNeeded as stop:
        lines.append(f"region in production: {stop}")
    lines.append(f"questions put to the user: {asked}")
    return lines
