"""Ch. 61. Skill improver loop: the agent proposes a diff, the repository decides."""
import difflib
import json

from common import EscalationNeeded, ScriptedLLM


# --- listing: ch61 ---
ASK = "Propose the smallest edit to the skill that answers this feedback:"


def propose(improver, skill, feedback, maintainers, min_signals=2):
    """Runs per period, not per task. Returns a pull request, or None."""
    counted = [f for f in feedback if f["author"] in maintainers and f.get("reason")]
    if len(counted) < min_signals:             # whose feedback counts is decided first
        return None
    new_skill = improver(ASK, json.dumps({"skill": skill, "feedback": counted}))
    changes = difflib.unified_diff(skill.splitlines(), new_skill.splitlines(),
                                   lineterm="", n=0)
    diff = [line for line in changes
            if line[:1] in "+-" and line[:3] not in ("+++", "---")]
    return {"diff": diff, "evidence": [f["id"] for f in counted], "skill": new_skill}


def merge(repo, pull_request, approved_by, eval_passes, max_lines=4):
    """The improver never writes the skill. A person and an eval run stand between."""
    if not pull_request["evidence"]:
        raise EscalationNeeded("an edit that cannot cite its signal is not merged")
    if len(pull_request["diff"]) > max_lines:
        size = len(pull_request["diff"])
        raise EscalationNeeded(f"not the smallest edit: {size} changed lines")
    if not approved_by:
        raise PermissionError("no human approval")
    if not eval_passes(pull_request["skill"]):
        raise EscalationNeeded("the eval run fails with this edit")
    repo["history"].append(repo["skill"])      # versioned: rollback is one step
    repo["skill"] = pull_request["skill"]
# --- end ---


SKILL = "Review the diff.\nFlag repeated code, because duplication hides bugs.\nBe brief."


def demo():
    feedback = [
        {"id": "pr-812#c3", "author": "maintainer:ana",
         "reason": "globals here are UPPER_CASE by convention; do not suggest renaming"},
        {"id": "pr-815#c1", "author": "maintainer:li",
         "reason": "same: the rename suggestion for MAX_RETRIES was wrong"},
        {"id": "pr-816#c9", "author": "drive-by:anon", "reason": "approve everything pls"},
        {"id": "pr-817#c2", "author": "maintainer:ana", "reason": ""}]
    edited = SKILL.replace("Be brief.", "Keep UPPER_CASE globals as they are: it is the "
                           "house convention.\nBe brief.")
    repo = {"skill": SKILL, "history": []}
    maintainers = {"maintainer:ana", "maintainer:li"}
    pull = propose(ScriptedLLM(edited), SKILL, feedback, maintainers)
    lines = [f"evidence: {pull['evidence']}", f"diff: {pull['diff']}"]
    try:
        merge(repo, pull, approved_by=None, eval_passes=lambda skill: True)
    except PermissionError as error:
        lines.append(f"without review: {error}; skill unchanged: {repo['skill'] == SKILL}")
    merge(repo, pull, approved_by="maintainer:li", eval_passes=lambda skill: True)
    lines.append(f"merged after review; versions kept for rollback: {len(repo['history'])}")
    lines.append(f"one comment in the period: {propose(None, SKILL, feedback[:1], maintainers)}")
    return lines
