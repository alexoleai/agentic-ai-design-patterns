"""Ch. 15. Memory hierarchy: explicit moves between context and long-term store."""
from dataclasses import dataclass


# --- listing: ch15 ---
@dataclass(frozen=True)
class Fact:                                    # L3 holds atomic facts, not dialogue
    key: str
    value: str
    kind: str                                  # "preference", "fact" or "procedure"
    source: str
    day: int
    importance: float = 1.0
    confirmed: bool = False


def remember(store, fact):
    """L2 -> L3. A new value displaces an old one only once it is confirmed."""
    if fact.kind not in ("preference", "fact", "procedure"):
        raise ValueError(f"'{fact.kind}' does not belong in long-term memory")
    old = store.get(fact.key)
    if old is not None and old.value != fact.value and not fact.confirmed:
        return old                             # a contradiction waits to be confirmed
    store[fact.key] = fact
    return fact


def recall(store, relevance, today, k=3, half_life=30):
    """L3 -> L1: relevance x recency x importance, and only the top few."""
    def score(fact):
        recency = 0.5 ** ((today - fact.day) / half_life)
        return relevance(fact) * recency * fact.importance
    ranked = sorted(store.values(), key=score, reverse=True)
    return [fact for fact in ranked[:k] if score(fact) > 0]


def forget(store, key):
    """The user can see and delete what is kept about them."""
    return store.pop(key, None)
# --- end ---


def demo():
    store = {}
    remember(store, Fact("diet", "vegetarian", "preference", "chat 2026-01-10", day=10,
                         importance=2.0))
    remember(store, Fact("city", "Prague", "fact", "profile form", day=1))
    kept = remember(store, Fact("city", "Brno", "fact", "chat, in passing", day=40))
    lines = [f"unconfirmed change kept the old value: city={kept.value}"]
    remember(store, Fact("city", "Brno", "fact", "user confirmed", day=41, confirmed=True))
    lines.append(f"confirmed change displaced it     : city={store['city'].value}")
    top = recall(store, lambda f: {"diet": 1.0, "city": 0.3}.get(f.key, 0.0), today=45, k=1)
    lines.append(f"top-1 for a dinner question       : {top[0].key}={top[0].value} "
                 f"(source: {top[0].source})")
    forget(store, "diet")
    lines.append(f"after the user deleted 'diet'     : {sorted(store)}")
    try:
        remember(store, Fact("turn-17", "uh, let me think", "dialogue", "chat", day=45))
    except ValueError as error:
        lines.append(f"memory dump refused               : {error}")
    return lines
