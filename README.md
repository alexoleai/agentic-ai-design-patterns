# Examples for all 90 patterns

Companion code for *Agentic AI Design Patterns* by Alexej Oleško.

One module per chapter of *Agentic AI Design Patterns*. Each module holds one short
listing between the markers `# --- listing: chNN` and `# --- end`, and a `demo()` that
runs it offline and returns the lines to print.

```sh
python run_all.py                   # every demo (ch01-ch90); output in demo_output.txt
python run_all.py 28 87             # chapters 28 and 87 only
python book_listings.py             # standalone runner for ch. 3-8 printed listings
python extensions/run_extensions.py # Appendix B (C1-C5), P87-P90, and Showcase
python -m pytest -q                 # all 758 tests (0 skipped)
```

Python 3.10 or later, standard library only (pytest for the tests). Nothing calls a model
or the network, and no example sleeps.

## Conventions

- A model is any callable `llm(instruction, data) -> str`. It is always an argument and
  is never named, so a route, a judge or a subagent can be given a model of its own.
- A gate is a function `gate(data, output)` that returns `None` or the reason the output
  failed. No listing guards with `assert`; the output is the same under `python -O`.
- `EscalationNeeded` is the one way a workflow gives up (ch. 35).
- Time is injected (`common.FakeClock`), and so are randomness and waiting. Two examples
  use real time on purpose: the thread deadlines of ch. 5 and the 0.3-second kill of a
  runaway process in ch. 23.
- `common.ScriptedLLM` stands in for a model: it replays canned replies and records calls.

`test_package.py` checks these rules for every module mechanically: one listing per
module, at most 88 columns in a listing (the width of the book's code box) and 99
elsewhere, standard-library imports only, no model name, no module-level mutable state,
a `demo()` that gives the same output on every call.

## Review

`REVIEW.md` is the code review of these modules, in two passes: the method, every
finding, and the change and the test that answer it.

## How these were written

From the text of the book, chapter by chapter: each listing encodes the chapter's own
practices, and each test pins a boundary the chapter states. They were not derived from
the companion repository `agentic-patterns`, which was not available, so names and
structure may differ from the modules there. Three points to know:

- Chapters 3-8 are the listings printed in the book (pp. 12 and 190-193). Both
  `book_listings.py` and `test_book_listings.py` live alongside the modules and run
  standalone on the standard library; `test_package.py` verifies byte-for-byte parity.
- Chapters 20 and 84 incorporate the book's Supplement II (`FORMAL = 0` on the verifier
  ladder) and Supplementary Notes V (`workspace_trusted` never inherited across spawns).
- `extensions/` adds runnable reference modules for Appendix B (`C1`-`C5`), four new
  late-2026 patterns (`P87`-`P90`), and an end-to-end multi-pattern production showcase.
- Chapter 18 uses one reading of step 4 of the selection procedure: the blackboard is
  an alternative to orchestrator-subagents, and the harness is an addition to either.
- Chapters 22, 38 and 39 are level C (experimental) in the book. Their examples show the
  form the book recommends "if you use it anyway", not an endorsement.

Some examples model a contract rather than the real mechanism, and say so in their
docstrings: the sandbox (ch. 23) is a bare subprocess, identity (ch. 25) uses an HMAC
in place of an SVID or OAuth token exchange, learning with verifiable rewards (ch. 44)
updates a table of preferences in place of model weights.

## Index

90 core modules (`ch01`–`ch90`, 2,430 listing lines), `book_listings.py` + `test_book_listings.py`, and
10 `extensions/` modules (286 listing lines). `pytest` collects **746 tests** (0 skipped).

| Ch. | Pattern | Module | What the example shows | Listing lines | Tests |
|---|---|---|---|---|---|
| 1 | Augmented LLM | `ch01_augmented_llm.py` | One model with retrieval, tools and memory, in a loop | 23 | 3 |
| 2 | Complexity Ladder | `ch02_complexity_ladder.py` | Climb one rung at a time and stop where the eval passes | 17 | 6 |
| 3 | Prompt Chaining | `ch03_prompt_chaining.py` | A fixed route of steps with a gate in code after each one | 51 | 12 |
| 4 | Routing | `ch04_routing.py` | Classify, then hand over to a handler with its own model | 14 | 6 |
| 5 | Parallelization | `ch05_parallelization.py` | Sectioning and voting, with a deadline, counted in code | 30 | 9 |
| 6 | Orchestrator–Workers | `ch06_orchestrator_workers.py` | A gated plan, isolated briefs, short summaries | 36 | 6 |
| 7 | Evaluator–Optimizer | `ch07_evaluator_optimizer.py` | Generate, score against a rubric, feed findings back | 21 | 7 |
| 8 | The ReAct agent loop (Reason + Act) | `ch08_react_loop.py` | Think, act, observe, under a step limit | 26 | 7 |
| 9 | Tool interface design (Agent–Computer Interface) | `ch09_tool_interface.py` | A tool is a product whose user is a model | 22 | 4 |
| 10 | Plan-and-Execute | `ch10_plan_and_execute.py` | An explicit, approved plan, replanned on divergence | 28 | 6 |
| 11 | Reflexion with an external signal | `ch11_reflexion.py` | Fail, learn one lesson, try again | 17 | 5 |
| 12 | Self-Consistency | `ch12_self_consistency.py` | Sample several solutions and let the majority decide | 21 | 10 |
| 13 | Context engineering | `ch13_context_engineering.py` | Compact on a threshold, keep ids and load on demand | 19 | 5 |
| 14 | Retrieval-augmented generation (RAG and Agentic RAG) | `ch14_rag.py` | No answer without a cited passage | 31 | 6 |
| 15 | Memory hierarchy | `ch15_memory_hierarchy.py` | Explicit moves between context and long-term store | 34 | 5 |
| 16 | Skill library | `ch16_skill_library.py` | Short triggers in context, pinned bodies loaded on use | 25 | 4 |
| 17 | Memory consolidation | `ch17_memory_consolidation.py` | Merge, generalise, forget; then re-run the eval | 23 | 4 |
| 18 | The selection rule: one agent or several | `ch18_selection_rule.py` | One agent or several, decided by four questions | 16 | 2 |
| 19 | Orchestrator–Subagents | `ch19_orchestrator_subagents.py` | Isolated agents, separate zones, distilled reports | 22 | 7 |
| 20 | External verifier and mutual critique (Verifier / Critic) | `ch20_external_verifier.py` | The most formal check wins; critics are calibrated | 28 | 10 |
| 21 | Blackboard | `ch21_blackboard.py` | Publish the need; agents decide for themselves to contribute | 17 | 5 |
| 22 | Multi-agent debate | `ch22_debate.py` | Independent answers, two rounds, a vote | 22 | 4 |
| 23 | Sandbox | `ch23_sandbox.py` | A clean throwaway environment, a hard timeout, egress by allowlist | 23 | 6 |
| 24 | Tool gateway and least privilege | `ch24_tool_gateway.py` | One point for policy, risk class, rate limit and journal | 28 | 6 |
| 25 | Agent identity and delegation | `ch25_identity_delegation.py` | Short-lived mandates that keep the chain | 26 | 4 |
| 26 | Human-in-the-loop | `ch26_human_in_the_loop.py` | Pause for a human where it counts, and show specifics | 24 | 6 |
| 27 | Layered injection guardrails | `ch27_injection_guardrails.py` | Labels on data, and flows that policy forbids | 33 | 4 |
| 28 | Circuit breaker and budgets | `ch28_circuit_breaker.py` | Hard limits in code, and a graceful stop | 56 | 7 |
| 29 | Audit trail and observability | `ch29_audit_trail.py` | One journal, three views of it | 40 | 4 |
| 30 | Constitutional behavioral constraints | `ch30_constitution.py` | Versioned rules, tested, read-only at run time | 27 | 4 |
| 31 | Evals as regression tests | `ch31_evals.py` | K repeats, pass^k, and a gate on the merge | 26 | 6 |
| 32 | Durable execution and checkpoints | `ch32_durable_execution.py` | Checkpoint before each action, resume without repeats | 27 | 4 |
| 33 | Agent FinOps: cost as a control loop | `ch33_finops.py` | Cost per solved task, and the levers in the order of return | 29 | 7 |
| 34 | Goal setting and progress monitoring | `ch34_goal_monitoring.py` | Acceptance by criteria, not by word | 15 | 3 |
| 35 | Exception handling and recovery | `ch35_exception_handling.py` | Classify, back off, fall back, say so | 33 | 5 |
| 36 | Inter-agent communication protocols (A2A and relatives) | `ch36_agent_protocols.py` | A card, a task lifecycle, a contract at the seam | 35 | 5 |
| 37 | Learning and adaptation in operation | `ch37_learning_in_operation.py` | Every change has an owner, a version and a way back | 24 | 4 |
| 38 | Task prioritization | `ch38_task_prioritization.py` | The formula in code, the model as rater | 23 | 6 |
| 39 | Exploration and discovery | `ch39_exploration.py` | Only verified findings are kept | 19 | 3 |
| 40 | Confidence cascade | `ch40_confidence_cascade.py` | Try the cheap tier, keep the answer only if it checks | 18 | 5 |
| 41 | Versioning and reproducibility | `ch41_versioning.py` | A pinned version vector on every run | 23 | 4 |
| 42 | Continued evaluation and drift monitoring | `ch42_drift_monitoring.py` | Three layers, alerts with owners | 30 | 6 |
| 43 | Heuristic baseline | `ch43_heuristic_baseline.py` | The agent has to beat three rules, by a margin set first | 13 | 4 |
| 44 | Reinforcement learning with verifiable rewards (RLVR / GRPO) | `ch44_verifiable_rewards.py` | Group-relative scores from a verifier | 24 | 4 |
| 45 | The architecture spectrum: reactive — deliberative — hybrid | `ch45_architecture_spectrum.py` | A reflex layer that can interrupt the planner | 21 | 4 |
| 46 | Knowledge graphs and structured memory (GraphRAG) | `ch46_knowledge_graph.py` | A fixed relation schema, edges that cite their source | 32 | 5 |
| 47 | Calibrated uncertainty and explainability | `ch47_calibrated_uncertainty.py` | Confidence from behaviour, and a real 'I don't know' | 32 | 7 |
| 48 | Red teaming as a process (adversarial testing program) | `ch48_red_teaming.py` | Every finding becomes a regression case | 33 | 5 |
| 49 | Supply-chain integrity | `ch49_supply_chain.py` | Quarantine, a registry of pins, and a run manifest | 40 | 3 |
| 50 | Privacy by design | `ch50_privacy.py` | Minimise what enters, redact at every boundary, expire | 37 | 5 |
| 51 | Multi-path reasoning (Tree of Thoughts) | `ch51_tree_of_thoughts.py` | A budgeted tree search with scores checked in code | 17 | 3 |
| 52 | Automatic prompt optimization | `ch52_prompt_optimization.py` | Search on train, decide on held-out | 17 | 4 |
| 53 | Multi-agent communication topologies (chain / star / mesh) | `ch53_topologies.py` | Draw the graph first; every edge is a contract | 24 | 3 |
| 54 | Multimodal guardrails | `ch54_multimodal_guardrails.py` | Text in pixels meets the same filters as typed text | 22 | 4 |
| 55 | Mechanism design and agentic markets | `ch55_mechanism_design.py` | Choose rules under which telling the truth pays; test it | 30 | 6 |
| 56 | Collusion detection and anti-collusion governance | `ch56_collusion_detection.py` | The signal is in the numbers, not in the messages | 30 | 7 |
| 57 | Transactional action boundary | `ch57_transactional_boundary.py` | Intent, preview, commit once, verify, undo | 30 | 8 |
| 58 | Agent harness for long-running agents | `ch58_agent_harness.py` | State in files, bounded sessions, an outside judge of 'done' | 45 | 5 |
| 59 | Tools as code and progressive disclosure | `ch59_tools_as_code.py` | A catalog read on demand; data stays out of the context | 23 | 4 |
| 60 | Driving the human interface (GUI / browser agent) | `ch60_gui_agent.py` | Read by screen, write by API with approval, perceive by vote | 32 | 5 |
| 61 | Skill improver loop (inner skill / outer improver skill) | `ch61_skill_improver.py` | The agent proposes a diff, the repository decides | 29 | 5 |
| 62 | Out-of-band control (the signal model) | `ch62_out_of_band_control.py` | Signals reach the runtime, not the model's context | 29 | 5 |
| 63 | Graceful termination window | `ch63_graceful_termination.py` | Snapshot, report, release; then the kill | 30 | 5 |
| 64 | Spawn-tree limits | `ch64_spawn_tree_limits.py` | Depth, fan-out and a tree-wide pool, checked before spawn | 31 | 5 |
| 65 | Lease on a shared artifact | `ch65_lease.py` | A TTL, a fixed order, and a fence at the resource | 32 | 5 |
| 66 | Wait-for detection (deadlock and livelock) | `ch66_wait_for_detection.py` | Find the cycle in code; the repair must change something | 36 | 8 |
| 67 | Backpressure in agent pipelines | `ch67_backpressure.py` | Bounded buffers, suspended producers, one retry budget | 36 | 5 |
| 68 | Separating result from diagnostics (stdout / stderr) | `ch68_result_vs_diagnostics.py` | An envelope a program can consume safely | 27 | 4 |
| 69 | Progress watchdog | `ch69_progress_watchdog.py` | Alive is one question, advancing is another | 30 | 7 |
| 70 | Priced allocation of shared capacity | `ch70_priced_allocation.py` | Scarce capacity goes to who gains most, at second price | 16 | 6 |
| 71 | Commons governance for shared limits | `ch71_commons_governance.py` | A shared limit with an owner, quotas and a retry tax | 25 | 4 |
| 72 | Incentive-compatible contracts for agents | `ch72_incentive_contracts.py` | Pair every outcome with a process measure | 21 | 4 |
| 73 | Negotiated task allocation (Contract Net) | `ch73_contract_net.py` | Announce, bid, bounded rounds, award as a lease | 19 | 5 |
| 74 | Marginal-contribution credit assignment | `ch74_credit_assignment.py` | What would the result be without this agent? | 30 | 7 |
| 75 | Adaptive clarification | `ch75_adaptive_clarification.py` | Look it up first, ask only what changes the decision | 16 | 4 |
| 76 | Shadow execution | `ch76_shadow_execution.py` | The candidate sees live inputs and can change nothing | 31 | 6 |
| 77 | Record-replay and fork | `ch77_record_replay_fork.py` | Replay touches nothing; a fork is a new, named run | 30 | 4 |
| 78 | Desired-state reconciliation | `ch78_reconciliation.py` | A bounded controller with one owner per field | 21 | 5 |
| 79 | Speculative tool execution | `ch79_speculative_tools.py` | Run the likely read early, serve it on exact match | 30 | 5 |
| 80 | Asynchronous tool call (futures) | `ch80_async_tool_call.py` | A handle now, the result later, no handle leaked | 39 | 7 |
| 81 | Adaptive reasoning effort | `ch81_reasoning_effort.py` | Think harder only where the samples disagree | 16 | 3 |
| 82 | Fault injection for agents | `ch82_fault_injection.py` | Break the boundaries on purpose; count only triggered runs | 33 | 5 |
| 83 | Child reaper | `ch83_child_reaper.py` | Every spawned thing is collected, even when its parent is gone | 29 | 5 |
| 84 | Spawn-context policy (isolate / project / fork) | `ch84_spawn_context.py` | What a child inherits is a stated choice, in the log; trust is never inherited | 19 | 6 |
| 85 | Validity-scoped agentic cache | `ch85_validity_cache.py` | Similarity proposes, a deterministic check decides | 31 | 5 |
| 86 | Outcome-attested delegate selection | `ch86_attested_delegate.py` | Route on what was observed, per skill | 21 | 6 |
| 87 | Runtime control interceptor (Guardian hook) | `ch87_guardian_interceptor.py` | Pre/post Guardian hooks returning permit/deny/modify + observe mode | 29 | 2 |
| 88 | Governed shared fleet memory | `ch88_governed_fleet_memory.py` | Symmetric ACL on search & get_by_id, supersession, provenance | 40 | 2 |
| 89 | Mid-trajectory safety and compliance audit | `ch89_trajectory_audit.py` | Step-level invariant auditing and Machiavellian gap metric | 30 | 2 |
| 90 | Gated modular harness evolution | `ch90_modular_harness_evolution.py` | Preserve-and-extend gate + matched-budget held-out check | 20 | 2 |

## Extensions (`extensions/`)

| ID | Pattern / Candidate | Module | What the example shows | Listing lines |
|---|---|---|---|---|
| C1 | Knowledge retraction & invalidation | `extensions/c01_knowledge_retraction.py` | Provenance DAG + tombstones block stale checkpoint resurrection | 46 |
| C2 | Evidence-carrying handoff | `extensions/c02_evidence_handoff.py` | Receiver checks artifact existence, entailment, scope, and TTL | 22 |
| C3 | Cross-vendor auditor | `extensions/c03_cross_vendor_auditor.py` | Calibrated critic from a distinct training lineage + stratified FAR | 26 |
| C4 | Critic with memory | `extensions/c04_critic_with_memory.py` | Delta-first diffing, regression tracking, livelock escalation | 22 |
| C5 | Multipath quorum integrity | `extensions/c05_multipath_quorum.py` | Canonicalized SHA-256 quorum counted over failure groups | 26 |
| P87 | Runtime control interceptor (ACS) | `extensions/p87_guardian_interceptor.py` | Pre/post Guardian hooks returning permit/deny/modify + observe mode | 29 |
| P88 | Governed shared fleet memory | `extensions/p88_governed_fleet_memory.py` | Symmetric ACL on search & get_by_id, supersession, provenance | 40 |
| P89 | Mid-trajectory safety audit | `extensions/p89_trajectory_audit.py` | Step-level invariant auditing and Machiavellian gap metric | 30 |
| P90 | Gated modular harness evolution | `extensions/p90_modular_harness_evolution.py` | Preserve-and-extend gate + matched-budget held-out check | 20 |
| — | Multi-pattern production showcase | `extensions/showcase_production_agent.py` | Composes Ch. 27 (IFC) + P87 (ACS) + Ch. 65 + Ch. 57 + Ch. 68 + Ch. 85 | 25 |
