# small-llm-test-2027

*The 25-prompt efficient suite: the best of 110 test prompts, refined — every
score programmatic, no judge, thinking budgets that never amputate.*

Selected from our full local-LLM test inventory by **measured discriminating
power** (which prompts actually split strong small models apart in our runs)
and refined under one rule above all: **a test item must be unambiguous** —
if you ask about Portland, say *Portland, Oregon*.

## The 25

| # | id | category | source (inventory ancestor) |
|---|---|---|---|
| 1 | html_profile_full | html | probe html_profile_colorswap + darkmode + form, merged |
| 2 | time_clock_hands | code | probe time_clock_hands |
| 3 | time_format12 | code | probe time_format12 |
| 4 | time_stopwatch | code | probe time_stopwatch |
| 5 | poem_iambic | poetry | zoo iambic_pentameter |
| 6 | persona_apothecary | persona | probe persona_apothecary (hardest prompt measured) |
| 7 | persona_herbalist_trap | persona | probe persona_herbalist_trap (presupposition) |
| 8 | persona_quartermaster | persona | probe persona_quartermaster |
| 9 | agent_save_notes | agent_tools | probe agent_save_notes |
| 10 | agent_missing_param | agent_tools | probe v1.1 (BFCL v3 Miss-Param) — split granite/ornith from lfm3/e4b |
| 11 | agent_conditional_chain | agent_tools | probe v1.1 ← BFCL v2 chained (the great divider) |
| 12 | agent_date_extraction | agent_tools | NEW ← BFCL v2 simple date traps; base date stated |
| 13 | agent_geo_distance | agent_tools | NEW — the Seattle→Portland(, Oregon) two-step test |
| 14 | agent_format_constraint | agent_tools | probe v1.1 (IFEval-FC arg format) |
| 15 | agent_parallel_calls | agent_tools | NEW ← BFCL v2 MODERATE_PARALLEL |
| 16 | proj_evidence | project_calls | probe proj_evidence |
| 17 | proj_local_docs | project_calls | probe proj_local_docs |
| 18 | proj_no_tool | project_calls | probe proj_no_tool (BFCL v1 irrelevance) |
| 19 | chess_A3_mate | chess | chess A3, legal-menu (any-mate credit) |
| 20 | chess_A7_nomate_trap | chess | chess A7 trap — granite fooled, others not |
| 21 | chess_B1_quiet_tactics | chess | chess B1 — 4-move menu, pure judgment |
| 22 | chess_C4_stalemate | chess | chess C4 — recognition, zero legal moves |
| 23 | chess_D1_opening | chess | chess D1 — Sicilian main line |
| 24 | chess_E1_promotion | chess | chess E1 — a7a8q, rook promo 0.7 |
| 25 | math_proof | math | zoo math_proof |

## Design

- **Efficiency**: ~25 single requests + 14 persona turns per model; one prompt
  per capability archetype, no near-duplicates. Est. 10–15 min/model vs
  30–60 for the 26-prompt probe suite.
- **Expanded thinking budgets**: generative prompts (html, poetry, math) set
  `max_tokens` at runtime to *served context − prompt tokens − margin*
  (capped 14336) — thinking models get room to almost the maximum the
  model's memory allows, and the harness records `finish_reason` so a
  length-cap is data, not mystery.
- **Chess is legal-menu** (standing decision 2026-12-11): menus baked at
  build time with python-chess (two-engines-one-truth carries over);
  the score reflects position judgment, not output formatting.
- **Scoring**: 100% programmatic — executed code against harness-computed
  ground truth, countable constraints (lines, syllables, end words, QED,
  forbidden words with word-boundary matching), chess menu membership +
  rubric, AST-style tool-call matching with semantic-key args. Both
  tool-emission paths (structured and text-fallback) credited.

## Status

- [x] 25 prompts selected + refined (`smalltest/prompts.py`)
- [x] Chess menus baked with python-chess (`smalltest/chess_tests.json`)
- [x] Review PDF (`docs/slt2027_25_prompt_review.pdf`)
- [ ] Engine (runner/checks/scoring port from practical-llm-probe) — WIP,
      paused: `checks.py` (consolidated checks), `client.py`, `server.py`
      server lifecycle, and `models.json` have landed; runner + scoring
      still pending
- [ ] First four-model run

## License

MIT — see `LICENSE`.
