# Decision log

One ADR per architecture, method, or evaluation decision. Sequential numbers, never
reused. Copy `0000-template.md`. Check `ls` here first and prove the number is free.

`Proposed` means it came out of research or a conversation and is written down so it can
be argued with. `Accepted` means Fatimah said yes, with the date. Do not promote an ADR
yourself.

| # | Decision | Status |
|---|---|---|
| [0001](0001-stack-python-django-frontend.md) | Stack: Python pipeline + Django/HTML/CSS/JS demo (as stated by Fatimah) | Accepted 2026-12-01 |
| [0002](0002-study-region-ai4boundaries-france.md) | Score the France official validation split now; test split read once later; stress chip by fixed rule | Proposed (rewritten 2026-12-01) |
| [0003](0003-no-tuning-on-test-ground-truth.md) | Validation-only selection by one objective; one label-free-selection row; one logged test read | Proposed (rewritten 2026-12-01; clause 4 amended); superseded in part by ADR 0013 |
| [0004](0004-phased-build-baseline-before-temporal.md) | Harness first; A6 vs A1 as the controlled test; equal-budget baseline; two floors; no winner | Proposed (rewritten 2026-12-01) |
| [0005](0005-evaluation-pixel-and-field-level.md) | Named external pixel- and field-level protocols, raster space, one script per split | Proposed (rewritten 2026-12-01) |
| [0006](0006-cpu-only-no-training-and-offline-pipeline.md) | CPU-only, nothing trained; Django serves precomputed GeoJSON to Leaflet | Proposed (amended 2026-12-01) |
| [0007](0007-three-audiences-weighted-equally.md) | Audiences: course project + portfolio, weighted equally (thesis de-scoped, see amendment) | Accepted 2026-12-01 |
| [0008](0008-week-scale-scope-and-approvals-2026-12-01.md) | Week-scale build under Fatimah's approvals of 2026-12-01 (scope, Phase 0, remedy) | Accepted 2026-12-01 (decisions 1-2 by Fatimah; 3-4 as read by the project lead; open to overrule) |
| [0009](0009-feature-six-recomputed-ndvi-values.md) | Feature: six recomputed NDVI values per pixel, divided by sqrt(D) | Accepted 2026-12-01 (as the project lead's reading of "approved"; open to overrule) |
| [0010](0010-scoring-area-void-frame-empty-multipart.md) | Scoring area: whole partitions, majority void rule, symmetric frame rule, empty chips excluded, multipart IDs whole | Proposed; superseded in part by ADR 0013 |
| [0011](0011-metric-set-object-f1-headline.md) | Headline masked micro object F1 at IoU > 0.5; fixed field and pixel sets; chip-bootstrap CIs; C1 statement | Proposed; superseded in part by ADR 0013 |
| [0012](0012-parameter-selection-and-freeze.md) | Joint validation selection; Espindola for A6-LF; flags not extensions; hashed grids; freeze before test | Proposed; superseded in part by ADR 0013 |
| [0013](0013-full-scope-label-free-rows-chip-rule-one-extension.md) | Full scope: five label-free rows; chip rule (255 scored); one logged grid extension; KM/GMM with MMU, SKW, Track B, E1; Holm family and four-way H1 verdict | Proposed |
