# 0005. Report pixel-level and field-level metrics from named published protocols, together, computed in raster space by one script per split

**Supersedes the earlier wording:** 0005. Report the dataset's own metric set at both pixel and field level, always together

**Status:** Proposed (rewritten 2026-12-01; not accepted, open to Fatimah's overrule)
**Phase:** 1-4
**Deciders:** pending Fatimah

## Context

The original premise was false. AI4Boundaries specifies no metric set, reports no baseline and ships no evaluation code (research notes 01 and 05). The metric list in the original decision 2 also matched no recommended set. Extent IoU is degenerate for a method that partitions the whole chip, because the predicted extent is everything. Boundary F1 had been attributed to Waldner & Diakogiannis, but it is not in their paper.

The scored path cannot use a polygon library: rasterio, geopandas and shapely are not installed, and installing anything needs Fatimah's OK. The masks ship a field-ID raster, and EPSG:3035 is equal-area (1 px = 100 m^2 exactly), so raster evaluation is exact.

## Decision

1. **Named protocols.** Metrics come from named, cited protocols, never from an invented composite:
   - object matching and micro aggregation: FTW code at commit eba8740 (IoU > 0.5 strict);
   - matching uniqueness and the void rule: Kirillov et al. 2019 (Theorem 1; void rule (2));
   - over- and under-segmentation: Persello & Bruzzone 2010 (Y' largest-overlap pairing), executable form segmetric at commit 59501ce (0 = perfect);
   - boundary precision, recall and F: Csurka, Larlus & Perronnin, BMVC 2013;
   - boundary tolerance: Persello et al., RSE 2019 and the ESA Sentinel-2 L1C Data Quality Report.

2. **Both families together.** Every results table reports a field-level family (object P/R/F1 masked and unmasked, OS, US, SQ, count ratio, recall per size bin) and a pixel-level family (boundary P/R/F at d = 2 px, with d = 1 and 3 reported), side by side. Exact formulas are in ADR 0011, and the scoring area in ADR 0010.

3. **One script per split.** Every arm is scored by the same code on the same chips: `scripts/evaluate_val.py` for validation, and later `evaluate_test.py` for the single test read.

4. **Masked and unmasked.** Masked numbers are always printed with the unmasked numbers beside them.

5. **Not reported:**
   - extent IoU;
   - the D index;
   - PQ as a separate family;
   - GOC/GUC/GTC, OC/UC/TC;
   - MAE_i/MAE_j, Hausdorff, PoLiS, PSE/NSR/ED2, ODS/OIS, AP/PR-AUC;
   - ARE and VI as quality metrics;
   - kappa.
   FTW's `get_object_level_metrics` is not called, because it builds objects from connected components and fuses adjacent parcels.

6. **No winner on one family.** No arm is declared the winner on one family. Where the families disagree, the write-up says so.

7. **Held-aside tile.** The original 'held-aside fragmented tile, never scored' is replaced by the French validation stress figure of ADR 0002.

## Considered alternatives

| Option | Verdict | Why |
|---|---|---|
| 'The dataset's own metric set' (original 0005) | Rejected | It does not exist. |
| Pixel-level metrics only | Rejected | Blind to over- and under-segmentation. |
| Polygon (vector) evaluation with geopandas/shapely | Rejected | Not installed; raster space is exact on an equal-area grid. |
| Copy FTW's metrics.py (research note 02) | Rejected | Its connected-component objects fuse adjacent parcels. FTW's rule is reimplemented over label images. |
| A custom composite score | Rejected | Not comparable, and gameable. |
| **Named external protocols, both families together, raster space, one script per split** | **Proposed** | Comparable, falsifiable and installable now. |

## Consequences

**Positive:**
- Every number has a cited formula and a stated direction.
- No new dependency.
- Identical code for every arm.

**Negative / accepted risk:**
- The numbers are not comparable with any published AI4Boundaries benchmark, because none exists.
- The masked numbers are optimistic. The unmasked numbers sit beside them.
- The rasterised reference drops small parcels, a bias of known size from FTP (23.8 vs 21.0 PQ), cited in prose.

## Validation

- `tests/test_metrics.py` cases E1-E14 and `tests/test_aggregate.py` cases A1-A6 pass. Their expected values were derived by hand in Section 11 of the build spec and reviewed by the lead reviewer before the code.
- Every table prints the IoU threshold (0.5, strict), masked or unmasked, the directions ("OS, US: 0 = perfect; formula 1 - overlap/area"), and n chips and n parcels.
- No metric parameter (IoU 0.5, d = 2, phi > 0.5) is swept or tuned.
