# Code review of the 86 examples

14 and 15 November 2026, in two passes. Reviewed: the 86 example modules, `common.py` and `run_all.py`. The
listings of chapters 3-8 are also printed in the book, so three of the fixes below
changed the book; they are marked "printed".

## Method

1. **Static pass.** Every listing was parsed and searched for unused parameters, broad
   `except` clauses, `exec` and `eval`, and indexing or division that an empty input
   could break. 82 places were flagged and each was examined.
2. **Mutation pass.** Every `if`, conditional expression and `while` inside a listing was
   forced to `False` and then to `True`, and the tests of that chapter were run against
   each mutant. A mutant that no test notices marks a boundary nobody pinned, or dead
   code. First run: 538 mutants, 14 survived. After the changes below: 576 mutants, none
   survive.
3. **Read-through** of error paths and of the contracts between modules, for defects
   that neither pass can see.

The first run of the mutation tool was discarded. Python reused cached bytecode for
mutants that had the same size and time stamp as the original, so some results were
wrong in both directions. All figures here come from runs with the bytecode cache off.

## Defects

| # | Module | Finding | Change | Test |
|---|---|---|---|---|
| 1 | ch03, printed | An outline whose sections are not text passed gate 1, then gate 2 crashed with `TypeError`. A gate must return a reason. | `outline_gate` requires a non-empty title for every section. | `test_ch03_a_gate_returns_a_reason_and_never_crashes_on_odd_sections` |
| 2 | ch05, printed | `in_parallel` with no calls raised `ValueError` from the thread pool. | `max_workers=max(1, len(calls))` | `test_ch05_nothing_to_run_is_not_a_crash` |
| 3 | ch08, printed | A model reply that was not a JSON object ended the agent loop with an uncaught exception. | The reply costs one step and comes back as an observation. | `test_ch08_a_malformed_reply_costs_a_step_and_does_not_end_the_run` |
| 4 | ch12 | One malformed sample crashed the whole vote. | A malformed sample loses its vote; the majority is still counted over all samples. | three `test_ch12_...` tests |
| 5 | ch32 | The line commented "checkpoint BEFORE acting" wrote nothing new: removing it changed no behaviour. | The checkpoint records the step in flight, so an in-doubt step is visible after a crash. | `test_ch32_a_crash_after_the_effect_...` |
| 6 | ch38 | `rate()` crashed on a reply that was not a digit; `priority()` divided by zero for a task of cost 0. | An unreadable rating is neutral (3); cost has a floor of one unit. | `test_ch38_an_unreadable_rating_is_neutral`, `test_ch38_a_free_task_...` |
| 7 | ch57 | After a timeout the retry could time out again, and the raw `TimeoutError` escaped. Neither side of the receipt check was tested. | At most two attempts; a receipt ends the retry; two timeouts without a receipt escalate as "in doubt". | three `test_ch57_timeout...` tests |
| 8 | ch58 | State files were written in place. A crash in the middle of a write would corrupt the state the harness exists to keep. | `save()` writes beside the file and replaces it. | `test_ch58_state_files_are_replaced_whole` |
| 9 | ch79 | The real call ignored a spent budget; the counter went negative. | A spent budget escalates before the call. A wasted guess is paid from the same budget. | `test_ch79_speculation_cannot_bypass_...`, `test_ch79_a_wasted_guess_...` |
| 10 | ch82 | A crash that the fault did not cause was reported as a failure of that fault. A misspelt fault name was passed through and tested nothing. | Only triggered runs are judged; an unknown fault raises `ValueError`. | two `test_ch82_...` tests |
| 11 | ch83 | `reap()` raised `KeyError` for a child of the subreaper itself. | The origin is read with a default. | `test_ch83_the_subreapers_own_child_is_collected_too` |

## Empty and zero inputs

Each of these raised `ZeroDivisionError`, `IndexError` or `ValueError` from deep inside,
on an input that happens in normal use. Each now gives a stated outcome and has a test.

| Module | Input | Outcome now |
|---|---|---|
| ch02 `lowest_rung` | no eval cases | `ValueError`: nothing can justify a rung |
| ch20 `calibrate` | only good, or only bad, examples | `ValueError`: both classes are needed |
| ch22 `debate` | fewer than two agents | `ValueError` |
| ch33 `cached_share` | no prompts | 0.0 |
| ch40 `kept_at` | nothing accepted yet | 0.0 |
| ch42 `alerts` | an empty window | one alert: "no traffic in the window" |
| ch43 `justified` | no cases, or a baseline that costs nothing | `ValueError` |
| ch55 `second_price`, `pay_as_bid` | no bids | `(None, 0.0)` |
| ch60 `perceive` | no channels | escalation |
| ch66 `find_livelock`, ch69 `spinning` | no events yet | `None` |
| ch72 `audit_gap` | no runs | `ValueError` |
| ch74 `settle` | a joint value of zero | nobody is paid |

## Boundaries that no test pinned

Found by the mutation pass. The code was right; a test was missing.

| Module | Boundary | Test added |
|---|---|---|
| ch23 | an allowed host passes the egress proxy and is logged as allowed | `test_ch23_an_allowed_host_...` |
| ch26 | one "allow" is not a grant for the session | `test_ch26_a_single_allow_...` |
| ch46 | the path search visits each entity once | `test_ch46_the_search_visits_each_entity_once` |
| ch48 | a fixed case that still holds keeps its date | `test_ch48_a_fixed_case_...` |
| ch56 | prices that move together are a signal without price parity | `test_ch56_moving_together_...` |
| ch62 | an unknown signal is an error (code changed as well) | `test_ch62_an_unknown_signal_...` |
| ch66 | a cycle is found wherever it starts | `test_ch66_a_cycle_is_found_wherever_it_starts` |
| ch80 | a clean result is an `ok` observation | `test_ch80_a_clean_result_...` |

## Clarity and cost

- ch51: a branch that could never change the result was removed.
- ch66: the cycle search now expands each agent once; before, a dense graph without a
  cycle took exponential time, which contradicted "cheap and deterministic".
- ch59: the short list of builtins given to the agent's program is now described as a
  convenience, not a security boundary. The sandbox of ch. 23 is the boundary.

## Examined and left as they are

- Unused parameters in gates (`task`, `brief`): every gate has the signature
  `gate(data, output)` on purpose.
- Broad `except Exception` in ch01, ch08, ch76 and ch82: each turns a tool or candidate
  failure into an observation or a failed run, which is the point of the listing.
  ch28 catches broadly and re-raises.
- `exec` in ch59, and `exec` or `eval` in the demos of ch16, ch20 and ch39: the subject of
  ch59 is running the agent's code, and the three demos run small generated functions.

## Second pass, 15 November 2026

The same code was reviewed again with other instruments, because repeating the first
pass would have found nothing new.

### Method

1. **Operator mutation.** Inside every listing: each comparison moved to its neighbour
   (`<` to `<=`, `==` to `!=`, `in` to `not in`), `and` swapped with `or`, `+` with `-`,
   `*` with `/`, each number raised by one, and each statement that changes state
   deleted. 873 mutants; the tests of the chapter were run against each.
2. **Test-suite hygiene.** Helper names that shadow each other inside a test file, tests
   without an assertion, the suite in reverse order, the suite with warnings as errors,
   and 50 runs under parallel load.
3. **Consistency.** Which exception each listing raises and why, and which functions
   carry no explanation at all.

### Findings

- **No new defect in the logic of a listing.**
- **134 of the 873 mutants went unnoticed.** Almost all were exact boundaries that the
  tests approached but never touched: "exactly at the threshold", "exactly half is not
  a majority", "the last unit of the budget", "valid through its last moment".
  64 test functions were added. 29 mutants remain, listed below.
- **24 functions had neither a docstring nor a comment.** Each now has one line.
- **One inconsistency.** Chapter 79 reported a spent tool budget with
  `EscalationNeeded`; chapter 28, which it cites, has `BudgetExhausted` for exactly
  that. Chapter 79 now raises the error of chapter 28.
- **The runner printed nothing for a chapter that does not exist.** It now stops with a
  message.
- **Hygiene: clean.** No shadowed names, no test without an assertion, the same result
  in reverse order and with warnings as errors, no failure in 50 loaded runs.

The exceptions follow one rule, which the scan confirmed in all 86 modules:
`EscalationNeeded` when the workflow cannot continue on its own, `PermissionError` when
policy refuses, `ValueError` when the caller passed something that cannot be right, and
a named error where a chapter has its own (`BudgetExhausted`, `Throttled`,
`SpawnRefused`).

### The 29 mutants that remain

Each was examined. 27 change nothing a caller can observe. Two are tuning values that
have no boundary to pin.

| Kind | Where | Why it is equivalent |
|---|---|---|
| `most_common(1)` to `most_common(2)` | ch05, ch12, ch22, ch28, ch60, ch66, ch69, ch81 | The first element is the same. |
| Default of an empty count | ch60 | Zero votes and one vote both fall short of two. |
| Digits of `round()` | ch29, ch43, ch55, ch72, ch74 | Presentation only. |
| `max(1, n)` to `max(2, n)` workers | ch05, ch19, ch76 | One more idle worker. |
| A start value below every real value | ch07 | Any negative number works. |
| A constant that is a label, not a limit | ch20, ch32 | Only its order or identity matters. |
| A tuning value | ch44 (base of the sampling weights), ch61 (context lines of the diff) | Not equivalent in ch44: the policy samples differently, but no value is the right one. In ch61 the next line filters the context out. |
| A probability of 1.0, and `<` against it | ch42 (two) | A random number is below 1.0 either way. |
| One more loop turn that exits at once | ch35 | The loop leaves on the same iteration. |
| Sign inside one factor of the covariance | ch56 (two) | The other factor sums to zero. |
| `>` to `>=` on a tolerance of 1e-9 | ch55 | No gain is exactly 1e-9. |
| `pool.shutdown()` removed | ch05 | It releases threads; results do not change. |

### Changes in listings that the book prints

Three of the 24 docstrings are in printed listings: `chain` (ch. 3, p. 190), `route`
(ch. 4, p. 191) and `orchestrate` (ch. 6, p. 192). One line each; no page moves.

## State after both passes

| Check | Result |
|---|---|
| `python -m pytest -q` | 696 passed |
| `python run_all.py` | 86 demos; output as recorded, also under `python -O` |
| pyflakes, pycodestyle | clean |
| Condition mutants (first pass) | 576, none survive |
| Operator mutants (second pass) | 873, 29 remain: 27 equivalent, 2 tuning values |

## Not covered

The companion repository `agentic-patterns` was not available, so these examples were not
compared with its modules. No example was run against a real model. Performance was
looked at only where a chapter makes a claim about it (ch46, ch66).
