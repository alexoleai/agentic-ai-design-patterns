"""Ch. 25. Agent identity and delegation: short-lived mandates that keep the chain."""
import hashlib
import hmac
import json


# --- listing: ch25 ---
def sign(key, body):
    """A keyed signature; stands in for the issuer's signature on a real token."""
    return hmac.new(key, body.encode(), hashlib.sha256).hexdigest()


def issue(key, agent, chain, scopes, now, ttl=900):
    """A mandate for one task: who acts, on whose behalf (the whole chain), until when.
    In production this is an SVID or an OAuth token exchange with the `act` claim."""
    claims = {"sub": agent, "act": list(chain), "scopes": sorted(scopes)}
    body = json.dumps({**claims, "exp": now + ttl}, sort_keys=True)
    return f"{body}.{sign(key, body)}"


def authorise(key, mandate, scope, user_scopes, now, revoked=()):
    """What the downstream service checks. Returns the entry for the audit trail."""
    body, _, signature = mandate.rpartition(".")
    if not hmac.compare_digest(signature, sign(key, body)):
        raise PermissionError("the mandate is not authentic")
    claims = json.loads(body)
    if now >= claims["exp"]:
        raise PermissionError("the mandate has expired")    # no standing access
    if claims["sub"] in revoked:
        raise PermissionError("the mandate was revoked")     # policy, not a prompt
    if scope not in set(claims["scopes"]) & set(user_scopes):
        raise PermissionError(f"'{scope}' is outside agent scope ∩ user scope")
    return {"who": claims["sub"], "on_behalf_of": claims["act"], "did": scope}
# --- end ---


KEY = b"demo key: the real one never leaves the machine"


def demo():
    mandate = issue(KEY, "agent:billing-bot", ["user:eva", "agent:support-bot"],
                    {"invoices:read", "invoices:refund"}, now=1000)
    eva = {"invoices:read", "tickets:read"}
    lines = [f"audit entry: {authorise(KEY, mandate, 'invoices:read', eva, now=1100)}"]
    attempts = [("the user cannot refund", dict(scope="invoices:refund", now=1100)),
                ("the agent has no ticket scope", dict(scope="tickets:read", now=1100)),
                ("the task window closed", dict(scope="invoices:read", now=1900)),
                ("code freeze", dict(scope="invoices:read", now=1100,
                                     revoked={"agent:billing-bot"}))]
    for label, kwargs in attempts:
        try:
            authorise(KEY, mandate, user_scopes=eva, **kwargs)
        except PermissionError as error:
            lines.append(f"{label}: {error}")
    forged = mandate.replace("invoices:read", "invoices:all")
    try:
        authorise(KEY, forged, "invoices:all", {"invoices:all"}, now=1100)
    except PermissionError as error:
        lines.append(f"edited mandate: {error}")
    return lines
