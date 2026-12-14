# 0007. The project serves three audiences, weighted equally: course project, portfolio piece, thesis groundwork

**Status:** Accepted (2026-12-01), amended the same day — see Amendment below
**Phase:** all
**Deciders:** Fatimah — asked directly, answered "both matters equally", naming three uses

## Context

ADR 0001-0006 describe a method and a stack but say nothing about what the work is *for*,
and that question changes almost every later trade-off. Asked whether this was a course
submission or a portfolio piece, Fatimah named three uses and said they matter equally:

1. **CSE-845 Applied Machine Learning (MS level) course project** — assessed against the
   syllabus, presented and defended to an examiner.
2. **Portfolio project** for job applications — read by hiring engineers who will skim a
   repo and click a demo, not read an evaluation table.
3. **A first step toward a thesis on field boundaries** — the research line continues past
   this project, so whatever is built here has to be something later work can stand on.

These pull in different directions, and the conflicts are foreseeable:

| Tension | Course wants | Portfolio wants | Thesis wants |
|---|---|---|---|
| Method choice | recognisably syllabus material (PCA, k-means, hierarchical clustering) | something that looks current | whatever is actually defensible against the literature |
| Where time goes | correct, legible evaluation | a demo that works in 30 seconds | comparability with published results |
| Honesty about limits | fine to state | tempting to hide | mandatory, and the interesting part |
| Scope | one dataset, one region | one convincing picture | a design that extends to the hard case |

## Decision

All three are first-class. Concretely:

1. **The syllabus mapping is in, and it is made rigorous rather than decorative.** The
   method is presented in the vocabulary of the course where that is honest: SLIC is
   spatially constrained k-means; RAG merging is agglomerative hierarchical clustering under
   an adjacency constraint; PCA compresses the temporal stack. Where the method goes beyond
   the syllabus, that is said plainly rather than disguised.
2. **The evaluation is thesis-grade, and it is the part that does not get cut.** Standard
   dataset, the dataset's own metric set, both pixel and field level (ADR 0005), and the
   tuning protocol of ADR 0003. This is what makes the work quotable later and what an
   examiner will push on.
3. **The demo is time-boxed.** It must load fast, look clean and work offline-ish in front
   of an audience. It does not get open-ended polish, and it never substitutes for a
   result.
4. **The fragmented / smallholder case is set up now, not later.** Dataset choice, feature
   design and metric choice are all made so that the hard case is a next step rather than a
   rewrite (ADR 0002's held-aside tile is the first instalment of this).
5. **When they conflict, the order is: honest evaluation > course legibility > demo
   polish.** (Originally included "thesis extensibility" in second place — removed by the
   Amendment below.) Written down here so the trade-off is not re-argued every week.
6. **The repo is written to be read by a stranger.** README, reproducible commands, clear
   figures. That serves all three at once and costs little if done continuously.

## Considered alternatives

| Option | Verdict | Why |
|---|---|---|
| Optimise for the course grade only | Rejected | Fastest, but produces something that neither a hiring engineer nor a thesis can use, and the syllabus does not require that narrowness. |
| Optimise for the thesis only, treat the course as a by-product | Rejected | Risks a deep, unfinished result with nothing presentable at the deadline — the failure mode ADR 0004 is built to avoid. |
| Optimise for the portfolio demo | Rejected | A pretty map with a weak evaluation is the least defensible of the three and the easiest to see through. |
| **All three first-class, with a written priority order for conflicts** | **Accepted** | Fatimah's own answer. The three overlap more than they conflict, and the one explicit tie-break rule covers the cases where they do not. |

## Consequences

**Positive:** one artefact serves three purposes; the priority order resolves scope
arguments before they happen; the repo-quality and honesty requirements are the same for
all three audiences.

**Negative / accepted risk:** more total work than any single audience would need —
specifically the write-up, the metric rigour and the demo all have to be good, and none can
be skipped. Mitigation: ADR 0004's phase gates, and the time-box on the demo.

## Amendment (2026-12-01, same day)

Asked whether the thesis direction was already agreed with a supervisor, Fatimah answered:
*"Forget thesis part for now, its not important to you"* — i.e. the thesis is not to be
treated as a driver of this project's decisions.

**What changes:**

- **Two audiences are first-class, not three:** the CSE-845 course project and the job
  portfolio piece. Use (3) above is noted as a possible future direction, and nothing is
  optimised for it.
- **The conflict priority order becomes:** honest evaluation > course legibility > demo
  polish. "Thesis extensibility" is removed as a tie-breaker.
- **Decision 4 above is withdrawn as a thesis requirement.** The fragmented/smallholder case
  stays in scope for one reason only: ADR 0002's held-aside tile and the limits section of
  the report are about *honesty*, not about setting up later work. If a dataset or feature
  choice would cost real time purely to keep a future thesis option open, it is not made.
- Dataset and metric choices are now made for the best course report and portfolio piece
  available in the time there is, and nothing else.

**What does not change:** decisions 1, 2, 3, 5 (minus the thesis clause) and 6 — the syllabus
mapping stays rigorous, the evaluation stays the part that does not get cut, the demo stays
time-boxed, and the repo is still written to be read by a stranger.

## Validation

At the end, three checks: (a) the write-up states which syllabus techniques were used and
where; (b) the metric table is complete, with the tuning-protocol table beside it; (c) a
stranger can clone the repo, read the README, and open the demo.
