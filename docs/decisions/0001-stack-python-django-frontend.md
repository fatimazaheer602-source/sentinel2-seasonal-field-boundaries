# 0001. Stack: Python for the pipeline, Django + HTML/CSS/JS for the demo

**Status:** Accepted (2026-12-01)
**Phase:** all
**Deciders:** Fatimah — stated directly at the start

## Context

The project delineates agricultural field boundaries from Sentinel-2 imagery without
labelled training data. Before any method discussion, Fatimah named the stack: "html, js,
css, python, django, and rest of ML related packages".

This ADR records **only that**. The engineering consequences of it — CPU-only, no trained
model, Leaflet as the map library, and how Django relates to the pipeline — were not stated
by Fatimah and live in ADR 0006, still Proposed.

## Decision

- **Pipeline and ML:** Python.
- **Web demo:** Django on the backend, HTML + CSS + JavaScript on the frontend.
- ML libraries: the standard Python scientific/ML stack, specific choices in ADR 0006.

## Considered alternatives

None were considered. This was a given, not a trade-off — it is recorded so that later
decisions have something explicit to build on.

## Consequences

**Positive:** one language across the pipeline and the backend; the Web GIS coursework in
`../../../webgis/code/` is already HTML/CSS/JS, so the frontend has a starting point.

**Negative / accepted risk:** Django is heavier than a static demo needs. Addressed in
ADR 0006.

## Validation

Not applicable — this records a stated constraint rather than a choice to be tested.
