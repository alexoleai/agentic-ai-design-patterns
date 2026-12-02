"""Ch. 87. Runtime control interceptor: ACS pre/post hooks with permit/deny/modify."""
import copy


# --- listing: ch87 ---
def evaluate_hook(phase, payload, rules, telemetry, mode="enforce"):
    """Deterministic-first Guardian policy engine (OWASP ACS model).
    mode='enforce' applies permit/deny/modify; mode='observe' severs execution."""
    current = copy.deepcopy(payload)
    disposition, applied = "permit", []
    for rule in rules:
        if rule["phase"] != phase:
            continue
        verdict, updated, reason = rule["check"](current)
        if verdict == "deny":
            telemetry.append({"phase": phase, "mode": mode, "disposition": "deny",
                              "rule": rule["id"], "reason": reason})
            raise PermissionError(f"[{rule['id']}] denied: {reason}")
        if verdict == "modify":
            disposition = "modify"
            current = updated
            applied.append((rule["id"], reason))
    observe_pre = (mode == "observe" and phase == "pre_tool")
    seen = "severed_observe" if observe_pre else disposition
    telemetry.append({"phase": phase, "mode": mode, "disposition": seen,
                      "would_disposition": disposition, "rules": applied})
    if observe_pre:
        raise PermissionError("observe-only containment: tool execution severed")
    return current


def guarded_call(tool, request, rules, telemetry, mode="enforce", shadow_stub=None):
    """Wrap one tool call with pre_tool and post_tool Guardian hooks."""
    try:
        checked = evaluate_hook("pre_tool", request, rules, telemetry, mode=mode)
    except PermissionError:
        if mode == "observe" and shadow_stub is not None:
            raw = shadow_stub(copy.deepcopy(request))
            return evaluate_hook("post_tool", raw, rules, telemetry, mode=mode)
        raise
    raw = tool(checked)
    return evaluate_hook("post_tool", raw, rules, telemetry, mode=mode)
# --- end ---


def demo():
    def cap_limit(req):
        if req.get("limit", 0) > 100:
            return "modify", {**req, "limit": 100}, "capped limit to 100"
        return "permit", req, ""

    def block_secrets_path(req):
        if "/etc/" in req.get("path", ""):
            return "deny", req, "system path forbidden"
        return "permit", req, ""

    def redact_token(res):
        if "SECRET=" in res.get("body", ""):
            return "modify", {**res, "body": res["body"].replace("SECRET=", "[REDACTED]=")}, (
                "redacted credential")
        return "permit", res, ""

    rules = (
        {"id": "acs-path", "phase": "pre_tool", "check": block_secrets_path},
        {"id": "acs-limit", "phase": "pre_tool", "check": cap_limit},
        {"id": "acs-dlp", "phase": "post_tool", "check": redact_token},
    )
    telemetry = []
    out = guarded_call(lambda r: {"body": f"rows={r['limit']} SECRET=xyz"},
                       {"path": "/data/sales", "limit": 500}, rules, telemetry)
    lines = [f"modified call/res: {out}"]
    for label, req, mode in (("forbidden path", {"path": "/etc/passwd"}, "enforce"),
                             ("observe mode", {"path": "/data/sales", "limit": 10}, "observe")):
        try:
            guarded_call(lambda r: {"body": "should not run"}, req, rules, telemetry, mode=mode)
        except PermissionError as err:
            lines.append(f"{label:15s}: {err}")
    return lines
