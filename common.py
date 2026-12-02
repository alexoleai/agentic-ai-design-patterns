"""Shared by every example in this package.

A model is any callable llm(instruction, data) -> str. It is always passed in as an
argument and never named, so every example runs offline with a stand-in.
"""
import logging

log = logging.getLogger("patterns")


class EscalationNeeded(Exception):
    """The workflow cannot continue on its own: stop and hand over (ch. 35)."""


class ScriptedLLM:
    """Stand-in for a model: replays canned replies in order and records every call."""

    def __init__(self, *replies):
        self._replies = list(replies)
        self.calls = []                    # [(instruction, data), ...]

    def __call__(self, instruction, data):
        self.calls.append((instruction, data))
        if not self._replies:
            raise RuntimeError(f"unscripted call {len(self.calls)}: {instruction!r}")
        return self._replies.pop(0)


class FakeClock:
    """Time that moves only when told to, so no example and no test ever sleeps."""

    def __init__(self, now=0.0):
        self.now = now

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds
        return self.now
