"""Ch. 59. Tools as code: a catalog read on demand; data stays out of the context."""
from types import MappingProxyType


# --- listing: ch59 ---
BUILTINS = MappingProxyType({"len": len, "sum": sum, "sorted": sorted, "max": max,
                             "min": min, "round": round})


def index(catalog):
    """All the context holds up front: one line per tool."""
    return [f"{name}: {tool['purpose']}" for name, tool in sorted(catalog.items())]


def read_tool(catalog, name):
    """The full, reviewed description, loaded only when the agent asks for it."""
    return catalog[name]["description"]


def run_program(program, gateway, call_log, max_output=200):
    """The agent's code calls tools; only what it assigns to `result` comes back.
    Run this inside the sandbox of ch. 23: a script is not an authorisation."""
    def call(name, **args):
        call_log.append((name, args))          # audit granularity survives the move
        return gateway(name, args)             # policy still applies to every call
    scope = {"call": call, "result": None}     # the short list of builtins is a
    exec(program, {"__builtins__": dict(BUILTINS)}, scope)     # convenience, not a wall
    return str(scope["result"])[:max_output]
# --- end ---


CATALOG = MappingProxyType({
    "list_orders": {"purpose": "orders of a customer",
                    "description": "list_orders(customer) -> [{id, total_eur, status}]. "
                                   "Read-only. Use before any refund question."},
    "get_customer": {"purpose": "customer profile",
                     "description": "get_customer(id) -> {name, tier}. Read-only."},
})


def demo():
    orders = [{"id": n, "total_eur": 10 * n, "status": "paid" if n % 3 else "refunded"}
              for n in range(1, 301)]

    def gateway(name, args):
        if name != "list_orders":
            raise PermissionError(f"{name} is not granted")
        return orders

    program = ("orders = call('list_orders', customer='c-17')\n"
               "paid = [o['total_eur'] for o in orders if o['status'] == 'paid']\n"
               "result = {'paid_orders': len(paid), 'paid_total_eur': sum(paid)}\n")
    log = []
    answer = run_program(program, gateway, log)
    return [f"index in context: {index(CATALOG)}",
            f"read on demand  : {read_tool(CATALOG, 'list_orders')[:54]}…",
            f"back in context : {answer}  ({len(answer)} characters; the 300 orders "
            f"were about {len(str(orders))})",
            f"call log        : {log}"]
