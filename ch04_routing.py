"""Ch. 4. Routing: classify, then hand over to a handler with its own model."""
from types import MappingProxyType

from common import ScriptedLLM, log


# --- listing: ch04 ---
ROUTES = MappingProxyType({                # label -> (model tier, instruction)
    "faq": ("cheap", "Answer briefly from the FAQ:"),
    "refund": ("flagship", "Decide the refund under the policy:"),
})                                         # configuration: A/B-test it without code


def route(classify, models, fallback, request, min_confidence=0.8):
    """Classify first, then hand over to the handler of that class."""
    label, confidence = classify(request)  # keywords, embeddings or a cheap LLM
    log.info("route label=%s confidence=%.2f", label, confidence)  # drift shows here
    if label not in ROUTES or confidence < min_confidence:
        return fallback(request, f"label={label}, confidence={confidence:.2f}")
    tier, instruction = ROUTES[label]      # classifying is separate from handling
    return models[tier](instruction, request)
# --- end ---


def keyword_classifier(request):
    text = request.lower()
    if "refund" in text:
        return "refund", 0.90
    if "opening hours" in text:
        return "faq", 0.95
    return "unknown", 0.30


def demo():
    cheap, flagship = ScriptedLLM("We open at 9:00."), ScriptedLLM("Refund approved.")
    models = {"cheap": cheap, "flagship": flagship}

    def to_human(request, reason):
        return f"queued for a human ({reason})"

    def ask(request):
        return route(keyword_classifier, models, to_human, request)

    return [f"faq     -> {ask('Opening hours?')}",
            f"refund  -> {ask('I want a refund')}",
            f"unknown -> {ask('My cat is on fire')}",
            f"flagship calls: {len(flagship.calls)} of 3 requests"]
