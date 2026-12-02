"""Run all extended pattern demos offline (Appendix B C1-C5, P87-P90, Showcase)."""
import importlib
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
MODULES = (
    "c01_knowledge_retraction",
    "c02_evidence_handoff",
    "c03_cross_vendor_auditor",
    "c04_critic_with_memory",
    "c05_multipath_quorum",
    "p87_guardian_interceptor",
    "p88_governed_fleet_memory",
    "p89_trajectory_audit",
    "p90_modular_harness_evolution",
    "showcase_production_agent",
)


def main(out=print):
    for p in (str(ROOT), str(HERE)):
        if p not in sys.path:
            sys.path.insert(0, p)
    for name in MODULES:
        mod = importlib.import_module(f"extensions.{name}")
        out(mod.__doc__.splitlines()[0])
        for line in mod.demo():
            out("  " + line)


if __name__ == "__main__":
    main()
