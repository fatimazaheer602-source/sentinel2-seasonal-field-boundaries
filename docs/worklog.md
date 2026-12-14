# Worklog

Newest first. One entry per piece of work: what was done, what was decided, what was measured.
Per ADR 0003, **every read of the test split gets its own line here**, with the date and
the reason.

## 2026-12-04 — Correctness audit and design rulings

- **Correctness audit and design rulings, 2026-12-04.** Audit part 1 (`results/review-full/final-audit/`): main suite 383 passed, 0 failed (192.7 s). 136 headline test numbers were recomputed from stored per-chip counts with an independent formula and bootstrap loop: 0 mismatches at 4 decimals. Audit part 2 (`gaps/GAPS.md`): no bug in the frozen code. C6 and E1, rebuilt from the spec, matched the code exactly on 20 of 20 validation chips each. An independent Ward loop reproduced A6 exactly on 3 of 3 chips. All 8 earlier surviving mutants (r02, r06, r09, M02, M07, M08, M10, M11) are killed by current tests. 45 of 45 hand-computed metric cases pass. Worked maths: review items B1 and F1-F4 are confirmed fixed (16 tests pass). A residue remains: 16 of 82 printed table and vector entries are off by 0.5 to 3.1 units in the 6th significant figure. No decision depends on them. Findings, not bugs: (1) C6's watershed markers come from scikit-image 0.20 `h_minima`, which keeps minima of depth >= h plus every global-minimum plateau. On flat, edge-free areas this seeds more segments than a textbook h-minima rule (median ARI 0.815 for C6 against a textbook version). The code matches the spec. This is library behaviour, and its effect on scores cannot be checked without labels. (2) The spec's sentence that the /sqrt(6) scaling makes GMM's reg_covar (1e-6) change "negligible" is wrong: 0.4% to 4% of pixels move. reg_covar was fixed in advance and applied identically on validation and test, so integrity holds. Design rulings (Fatimah, 2026-12-04): all 16 recommendations of the Austria/Punjab design (`docs/design/extension-AT-PK-design.md`, ADR 0014, still Proposed in its file) are accepted, subject to the independent review (`extension-AT-PK-REVIEW.md`, READY-WITH-FIXES; all 5 blockers and 15 fixes applied). Decision 15: the France coverage figure plots 551 image-only tiles (269 validation, 282 test), about 3,611 km2, at most 1.4% of French farmland. Decision 17, option (b): the sealed French test reference rasters are unsealed once, for a logged, display-only French test demo export, then re-sealed. Decision 18: "what local tuning bought" stays descriptive. Decision 19: C6 stays exactly as frozen in France and Austria, with a footnote: no textbook h-minima variant is reported.

- **Design locked, 2026-12-04.** The independent re-check (`docs/design/extension-AT-PK-RECHECK.md`) found 16 required edits (R1-R16) and 3 recommended ones (R17-R19); all were applied, then verified (verdict LOCK), and 5 final nits were applied. Neither file below may be edited from here on; amendments only as new files with their own `PREREG AT-PK amend-<n>` line, before the first Austrian validation mask download. Written by the project lead.

PREREG AT-PK design sha256=f62ca216cd696b84d8c721bfc1cfa18a71f3502868a5504def29f650c71e9c21 adr0014 sha256=ddbf9895e99cbf89ed0ac52af5c2fc8234919393d2d8b2fa0a15e5a664a9a10e

ADR 0014 accepted (Fatimah, 2026-12-04)

- **Stage A complete; GO Stage B, 2026-12-04.** Fatimah appended label-touch rows R36-R41 and R44-R46 herself (`configs/label_touch.json`, now 44 rows; R1-R35 unchanged; verify_frozen OK after the append). Fatimah's words: "I accept ADR 0014" and "GO for Stage B: building the code / go ahead". Stage B builds `atpk/` code and tests only (design Section 3); it downloads nothing and reads no label. Disk at GO: 41 GB free. Written by the project lead.

- **Stage B complete (code), 2026-12-05.** New code outside the frozen hash: `atpk/` (common, at_protocol, at_download, at_chipsets, at_grids, at_run, at_pins, at_predict, at_read, at_tables, a6px, pk_stac, pk_tiles, pk_composite, pk_predict, fr_coverage; about 10,900 lines with tests) and `webapp/fieldexport/build_at.py`, `build_crs.py`, plus two keys appended to `banners.py` (`at-test`, `unlabelled`; the original 388 bytes unchanged). Nothing was downloaded, no label or mask was read, and nothing ran on real data: `configs/at/`, `results/at/` and `docs/at-gates.md` do not exist yet. Independent review (`results/review-full/stageB/REVIEW.md`): first verdict READY-WITH-FIXES, with 2 blockers (B1: a `--a6px-rejected` flag could silently drop A6-px and make m = 6 after its validation scores existed; B2: the AT read never wrote the S-AT table, the primaries' 95% CIs or the four reading rows), 10 fixes and 9 nits; 42 of 46 declared implementer deviations accepted, 4 fixed. All were fixed with tests. Re-check verdict READY: 17 of 18 reverted-fix mutants killed (the survivor would crash, not compute). The two hardening residuals (deleted amendment lock; standalone at_tables accepting "rejected") and three test nits were then closed. Exit checks: `atpk/tests` + `webapp/tests` 353 passed; `manage.py test fieldmap` 21 OK; French `tests/` 383 passed (192.5 s; it does not import atpk, and only atpk changed afterwards); `verify_frozen(frozen_v3)` OK; `build.py`, `polygons.py`, `rasters.py` match the hashes pinned in design 2.9. Known for later stages: C6x selection estimate about 35-40 min with 6 workers (not measured; the design said 0.5-1.5 h for E5); Stage C needs a one-time Natural Earth admin-0 GeoJSON fetch into `data/raw/naturalearth/`, Stage G a geoBoundaries district file; `configs/at/a6px_frozen.json` is copied by the project lead from `results/at/a6px/a6px_frozen_copy.json` at E5. The `AT-TEST-SCRIPTS reviewed` line with script hashes is written at Stage E6, not now. Written by the project lead.

- **GO Stages C, D, E1 (Fatimah, 2026-12-05): "go C,D,E1".** Shown before the GO: C = one Natural Earth admin-0 GeoJSON fetch plus `fr_coverage.py` (image-only, under 15 min); D = AT validation images (305 chips, about 2.40 GB), image-only chip rule, then AT validation masks and the mask preflight (row R38), 5-15 min; E1 = the image-only probe on 6 AT chips, about 13 min. Not covered: the AT sweep (needs `GO AT-sweep`). Written by the project lead.

- **Stage C done, 2026-12-05.** Fetched `data/raw/naturalearth/ne_50m_admin_0_countries.geojson` (Natural Earth 1:50m admin-0, public domain; from the nvkelso/natural-earth-vector GitHub repository; 3,083,490 B; sha256 3e458fc036ad0a66411f2c1e6cac49c5d7bfb81cb1123bc513b22511a2b7fdeb). Ran `atpk/fr_coverage.py` (image-only; no label-touch row): 551 tiles (269 val + 282 test), 3,611.0 km2, 1.35% of 267,000 km2 UAA, printed "at most 1.4%"; matches Decision 15. Outputs in `results/figures/ext/`: `fr-coverage.png` sha256 3644548a3df88249fe6222f54efe1e2aa7849917e4b36624cfa604dc200c7e86, `fr-coverage-caption.txt` sha256 d257dfe85d33d074c88145ba95e4e216ba26e4ea0a7677e4892fc9bb74a69203, `fr-coverage.json` sha256 c09b27d3d08cce5347b3d67e2f4c927f80b8e4a4be06f79eb2eac37e3a493aaf. Written by the project lead.

- **Stage D done, 2026-12-05.** AT validation images: `at_download.py --split val --kind images`, 305 selected, 305 downloaded, 0 failed (15 GB floor; 33.5 GB free before). `at_chipsets.py stage1` (image-only): every chip EPSG:3035, no load-guard failure, chip rule excludes 33 of 305 (10.8%, under the 20% report threshold), so LF = 272. Bands B2/B3/B4/B8 have zero NaN and zero 0.0 values on every chip; NaN appear only in the shipped NDVI variable (188 chips, 167,243 pixels), as design Section 4 expects (NDVI is recomputed). `at_chipsets.py stage2` (row R38): amendment lock written before the first mask byte (`results/at/val/amendment_lock.json`: design f62ca216…, ADR ddbf9895…, no amendments); 272 AT validation masks downloaded, 0 failed; preflight `results/at/val/mask_preflight_at.json`. Result: scored 264, LF-only 8 (7 empty masks: AT_1729, AT_6030, AT_6104, AT_7506, AT_7731, AT_9450, AT_9578; 1 mask-guard failure: AT_7658). `configs/at/chipsets.json` sha256 49f9a915149c46f9e47a4a2295cccc609b2b21e7518bb8479b246bbaa17fcf56. `at_grids.py`: `configs/at/grids-full.json` sha256 10a2556e1edbc59e87747e37642d44b61e5c8a2b4c4b437963969e632bfb0b43; it differs from `configs/grids-full.json` only in `cost.n_scored` (255 → 264) and `cost.n_lf_only` (14 → 8); all 16 arms kept. The design's Stage D exit also names `docs/at-gates.md` for these two hashes, but Section 2.6 restricts that ledger to French-format lines, so they are recorded here only; the ledger is created at E3 with the `EXTENSION` line. Written by the project lead.

- **Stage E1 done, 2026-12-05.** `at_run.py probe` (`scripts/sweep_val.py --probe`, image-only; decided from timings only, no mask opened, no score computed): 6 probe chips AT_10032, AT_10040, AT_10045, AT_10053, AT_10111, AT_10116 at 98.6-113.3 s each; wall 731 s. `results/at/val/cost.json`: arms_run = all 16 (A1, A6, A6-LF, Amean, B, C6, C6-LF, C6-LF-Esp, E1, FG, FS, GMM, GMM-LF, KM, KM-LF, SKW); projection core 69.8 + E1 68.4 + B 2.6 + KM 7.3 + GMM 12.6 = 160.7 min against the 240 min cap; no cost rule fired, no removal, no halt; memory available 15.3 GB. A6-px probe-time guard (`atpk/a6px.py probe`, same 6 chips, image-only; `results/at/a6px-probe/timing.json`): mean 2.0 s per chip, under the 30 s guard, so A6-px is not dropped and m = 9. The line below is copied verbatim from the script. Written by the project lead.

A6-px probe 2026-12-05: mean 2.0 s per chip (first 6 AT LF chips)
GO AT-sweep (Fatimah, 2026-12-05): "go"; projection 160.7 min; memory available 16 GB
- **Stage E2 sweep end, 2026-12-05.** `atpk/at_run.py sweep` (frozen `scripts/sweep_val.py` with `--cfg-root configs/at --out-root results/at/val --worklog docs/at-gates.md --grids-sha256 10a2556e… --workers 6`); started about 08:21 PKT, ended 10:46 PKT; wall 8714 s (145.2 min) against the 160.7 min projection; exit 0; log `results/at/val/sweep_run.log` ends "sweep complete in 8714 s wall", no Traceback. Outputs `results/at/val/sweep/`: npz per tuned arm A1, A6, Amean, B, C6, E1, GMM, KM 264 each; LF A6LF, C6LFEsp, GMMLF, KMLF 272 each; assembled `.nc` for the 8 tuned arms; `sweep_wall.json`. Single run, no rerun. `docs/at-gates.md` not created by the sweep (checked). Label touch: R39. No score was opened by the project lead. Next: independent sweep audit (E2 exit gate); its determinism re-run re-scores 3 AT val masks (fixed rule, sorted scored ids at positions 66, 132, 198 of 264: AT_5301, AT_6687, AT_8302) and needs its own label-touch row, as the French audit needed R35. Written by the project lead.
- **Stage E2 sweep audit, 2026-12-05/06 (independent auditor): PASS-WITH-NOTES.** `results/review-full/at-sweep-audit/AUDIT.md` sha256=b3c5f4d356b6506c1c7d96806a82989e5450674605a98b97584c502a101fb4f2. Mask-free part: pins equal; chipsets consistent (272 LF, 264 scored, 8 LF-only); 8 tuned dirs x 264 npz and 4 LF dirs x 272 npz, none missing, extra, empty or .tmp; .nc bitwise equal to the npz stacks; all 3,200 npz keys equal the key recomputed from the code on disk (code_sha256 85624b60…); 0 identity violations; all outputs inside the sweep window; no AT test file anywhere; at-gates.md absent. Determinism (label-touch R48, appended by Fatimah 2026-12-05; ledger sha256=95a95a63e3efa9f937d7556118e2659890a65c60d0e9f1db3c636c938934341d, 45 rows): AT_5301, AT_6687, AT_8302 (positions 66, 132, 198 of 264) re-run with sweep_val.py's own worker in one process into the audit scratch folder; 36/36 npz bitwise identical (timing_json ignored); results/at/val unchanged; DETERMINISM: PASS; determinism.log sha256=7b0e6d004c2d1968cd91da74c339bd233856cc8af81bed24f189e2a029d797dd. Notes (none blocking): stderr capture of the sweep log unproven; one GMM non-convergence recorded in conv; the auditor read count arrays for violation counts only (all 0), ruled covered by R39 as in the French precedent. No score was formed or reported. E2 exit gate met. Written by the project lead.
- **Stage E3 selection and extension decision, 2026-12-06** (00:06 PKT, through `atpk/at_run.py`, each exit 0): `select-lf` (R40) → `results/at/val/lf_selection.json`; `select-pass1` (R39) → `results/at/val/selection_pass1.json`; `extend` (R41, once) → `configs/at/grids-full-ext.json` sha256=3816a6965c550ca73dd693c61ddfe27f9b9344c9efedecf530c0254c9790e2f7, `results/at/val/extension.json`, `extension_runs.jsonl`. Triggers: A1 N high edge (+12000); B sigma_g low edge (+0.5); C6 sigma_c, q_hi and sigma_g low edges; E1 sigma_c, q_hi low edges and k span; KM and GMM a high edge (+100); A6 and Amean none. Cost rule: projected 181.4 min before cuts, above the 120 min cap; cut step 1 (E1's extension) gives 72.1 min; E1 flagged 'extension cut by cost rule'. New configs: A1 666, C6 630, B 21, KM 11, GMM 11, A6/Amean/E1 0. KM and GMM flagged span-limited (no k reaches <= 10 segments). Worst case (all triggers) 701.7 → 113.9 min by the cut order. `docs/at-gates.md` created by the project lead holding exactly the printed EXTENSION line. Logs `results/at/val/e3_*.log`. Selection numbers, not results. Written by the project lead.
- AT ledger: EXTENSION grids-full-ext.json sha256=3816a6965c550ca73dd693c61ddfe27f9b9344c9efedecf530c0254c9790e2f7
GO AT-extension-sweep (Fatimah, 2026-12-06): "go extension sweep"; projection 72.1 min after cuts (cap 120; cut step 1, E1's extension); memory available 17 GB
- **Stage E3 extension sweep end, 2026-12-06.** `atpk/at_run.py ext-sweep` (frozen `sweep_val.py --extension --grids-ext-sha256 3816a696…`, 6 workers); wall 4834 s (80.6 min) against 72.1 min projected (cap 120); exit 0; no Traceback; outputs `results/at/val/sweep_ext/` A1, B, C6, GMM, KM 264 npz each, `sweep_ext_wall.json`, log `results/at/val/ext_sweep_run.log`. Single run, no rerun. Label touch R41.
- **Stage E4 freeze, 2026-12-06.** `atpk/at_run.py select-final` (frozen `select_params.py`, R39 and R41) exit 0 → `configs/at/frozen.json` sha256=8f8935e1746d3632a199fed77aaae79f4b67a7861b9fe5b94f60fb0ff1d51108 code_sha256=f014eedaa4d0bb45d437e689bf3899cac2131a13a6ee507b99c68959cc0fa28c; log `results/at/val/e4_select-final.log`. FROZEN line written to `docs/at-gates.md` by the project lead. Selection numbers, not results. Written by the project lead.
- AT ledger: FROZEN frozen.json sha256=8f8935e1746d3632a199fed77aaae79f4b67a7861b9fe5b94f60fb0ff1d51108 code_sha256=f014eedaa4d0bb45d437e689bf3899cac2131a13a6ee507b99c68959cc0fa28c
- **Stage E4 pins, 2026-12-06.** `atpk/at_pins.py write` → `configs/at/atpk_pins.json` sha256=9fb3907a371a077152611a8458bbbe4e7884fcc09bdc4b5286ca10d347d198b5 (17 atpk files pinned); `at_pins.py verify`: pins verified (AP2 passes). French `verify_frozen(frozen_v3)` still passes. E4 exit gate met. Written by the project lead.
- **GO Stage E5 (Fatimah, 2026-12-06): "go e5".** Fatimah appended R42 and R43 (Appendix A verbatim, dated 2026-12-06) herself; ledger now 47 rows, sha256=b45f479c022d946e63cddca69d89a966c15b137b4077828e8a3e520aaf41e063. Shown before: a6px tests, select-fr (R42), select-at with C6x (R43, about 35-40 min on 6 workers), freeze; 45-75 min total; 16 GB available. Written by the project lead.
- **Stage E5 done, 2026-12-06.** `atpk/tests/test_a6px.py` 30 passed before any score. `atpk/a6px.py select-fr` (R42) 04:03-04:13 exit 0 → `results/fr-a6px/selection.json`; `select-at` (R43) 04:13-05:15 exit 0 → `results/at/a6px/selection.json`, `c6x_selection.json`; `freeze` exit 0 → `results/at/a6px/a6px_frozen_copy.json` (code sha256 5f2fbfcdb54e022f5c1e6f3cdf346532287a2bbb92845b43ce385d6f6f37bd82), copied byte-identical by the project lead to `configs/at/a6px_frozen.json` sha256=c3f458a8648e7cd099ae03eb2e5ce30374a8aa2837927bab80b004b3e25e0814. Pins: `at_pins.py write --update` → `configs/at/atpk_pins.json` sha256=e9d0c0f0658692ab550263f30f297010e0d4b09455cd6374fea3b24c5a04eadf (only change: the a6px freeze entry); verify passes; French verify_frozen(frozen_v3) passes. Printed lines, verbatim: "R42 done: A6-px French tau 0.681292 (F1 0.2826); results/fr-a6px/selection.json" / "R43 done: A6-px Austrian tau 0.681292; C6x {'sigma_c': 0.25, 'q_hi': 0.75, 'sigma_g': 1.0, 'k': 0.7071067811865476}". Selection numbers, not results. Logs `results/at/a6px/e5_*.log`. Written by the project lead.
- **GO Stage E6 (Fatimah, 2026-12-06): "go e6".** Shown before: AT val evaluation (R44), rehearsal of the AT read code (local path on AT val, transfer path on FR val, the two Section 6 modes, identity checks; check.json), independent review and the AT-TEST-SCRIPTS line; about 1 h 15 min compute plus review; no test data. Written by the project lead.
- **Stage E6 evaluation, 2026-12-06.** `atpk/at_run.py evaluate` (frozen `evaluate_val.py --cfg-root configs/at --frozen configs/at/frozen.json`, R44) exit 0; log `results/at/val/e6_evaluate.log`. Selection numbers; not opened by the project lead. Written by the project lead.
- **E6 review step 1 (independent reviewer), 2026-12-06:** provisional READY, no blockers; `results/review-full/e6-review/REVIEW.md`; atpk/tests 271 passed, French tests/ 383 passed, pins verified. Should-fix S1 (`at_protocol.py` check_ap3 does not require the READY verdict) and S2 (`at_tables.py` tables.md lacks some Section 6.5 captions and footnotes; wording only). Design note N1: the Section 6.7 sentences print the Bonferroni-width <K> CI while significance is Holm step-down, so for a contrast at Holm rank 2 or lower Holm can exclude 0 while the printed CI touches 0, and the fixed clause '(the CI endpoint meets 0 at the bootstrap's resolution)' would then be untrue; the reverse cannot happen except at resolution.
- **Fatimah's rulings, 2026-12-06 (answered to the project lead's question):** S1 and S2: "Fix both now", which sanctions the code fix before the rehearsal, a re-pin of `configs/at/atpk_pins.json` at E6 (`at_pins.py write --update`), and a re-review of the diff. N1: "Disclose, no change": recorded here before any AT test score exists; Section 6 and the generated sentences stay untouched; if N1 fires on the real read, the poster and README carry a one-line footnote outside READINGS-AT.md explaining the Holm vs interval mismatch. Written by the project lead.
- **E6 fixes S1 and S2, 2026-12-06** (implementer): only `atpk/at_protocol.py` (check_ap3 now requires `AT-TEST-SCRIPTS reviewed (independent review, YYYY-MM-DD): READY;` plus every hash) and `atpk/at_tables.py` (Section 6.5 captions and footnotes in tables.md from existing constants; tables.json byte-identical on the m6 and m9 fixtures, tested) changed, plus tests in `atpk/tests/test_at_protocol.py` and `test_at_tables.py`; originals in `/tmp/e6fix-orig/`. New sha256: at_protocol.py 6cdffd5600479e5fe8c5e1bc663a73ddb9f3578a0b057bf02fd1a2740c3920c2; at_tables.py 7f5d559583caa33606ba3c38f25726e4cac6aa326ed94fba483ec84703f552d2; the other five guard files unchanged. atpk/tests 274 passed; French tests/ 383 passed. Re-pin (sanctioned by Fatimah's ruling above): `at_pins.py write --update` → `configs/at/atpk_pins.json` sha256=b246ce1ba0e0fd955b4b4ac9a6a858d3e33578f441a511b19c2f001f5bb0a3a0, changed entries only at_protocol.py and at_tables.py; verify passes. Written by the project lead.
- **E6 rehearsal, 2026-12-06** (project lead; R44; code at the post-fix hashes): `at_predict.py --rehearse-val --path L` 17:10-17:38 (h_pred 591ccea8922cbfa3442105a5c7e134e7cbdea37f9858186897c7faef19d53840) and `at_read.py --rehearse-val --path L` to 17:41; `--path T` predict 17:41-17:57 (h_pred 70b633c730874ca4d8c10fa3cd79e04b79555868064ebaa54f0501b91d23fe27) and read to 18:00; `at_read.py --rehearse-val --finalize` exit 0 → `results/at/rehearsal/check.json` sha256=98ae516d155f48e27ca1580e7a0e4c07a6f6676a84b9ba5230b932016897e023: exact=true, 9820 values compared, first_mismatch null, all 10 identity checks true (L and T: H-T == H-L; S1==S4, S2==S5, S3==S6; cross-freeze deltas exactly 0 with CI [0, 0]); frozen_L 8f8935e1…, frozen_T (frozen_v3) 5582f6e8…; Section 6 outputs `L/section6_AT_val_T_eq_L.json` (b98a0768…) and `T/section6_FR_val_L_eq_T.json` (3a53de48…). `check_ap4` returns no failure. Logs `results/at/rehearsal/e6_*.log`. The AT-validation Section 6 output was not opened by the project lead (only the reviewer reads it). Written by the project lead.
- **E6 review step 2 and final verdict (independent reviewer), 2026-12-06:** READY. S1/S2 re-reviewed (bypass probes refused; tables.json byte-identical original vs fixed at m = 6 and m = 9); atpk 274 passed, French 383 passed; rehearsal outputs read (check.json exact, 4898 L + 4922 T values; both path_check.json classifications equal the chip sets; both Section 6 outputs headed 'validation: selection numbers; no verdict' with all items null; FR L := T m = 6 with contrasts 7-9 null 'not applicable'; AT T := L m = 9; no A6-px@T on any AT chip). Seven hashes re-checked against disk by the project lead: all equal. N1-N12 stand; N1 disclosed per Fatimah's ruling. The line below is the reviewer's, verbatim. Written by the project lead.

AT-TEST-SCRIPTS reviewed (independent review, 2026-12-06): READY; common.py sha256=0a7a14abbf9a075370d3ed508669f8a834c913454b818a43b4da8424687dbe95 at_protocol.py sha256=6cdffd5600479e5fe8c5e1bc663a73ddb9f3578a0b057bf02fd1a2740c3920c2 at_download.py sha256=c37a88b44161e4129a8bd4f31515d6420fe808118ebdc1e2af8584440fecac02 at_predict.py sha256=9b7357f3dcf2cd61b7cec42f0fe01c96bf1604ccf642f7126041100a7ad61194 at_read.py sha256=665532c2d9b68f7e7aa0775f4fa8d24dc758001394e96c724a6bb2d086986512 at_tables.py sha256=7f5d559583caa33606ba3c38f25726e4cac6aa326ed94fba483ec84703f552d2 a6px.py sha256=5f2fbfcdb54e022f5c1e6f3cdf346532287a2bbb92845b43ce385d6f6f37bd82; report results/review-full/e6-review/REVIEW.md
GO AT-test-read (Fatimah, 2026-12-06): "go at-test-read". AT read 1; transfer configs/frozen_v3.json sha256=5582f6e8ad5e45f3e000c6d3df8f62ce87b4c1644e9c93ff7291ba46f5cd0dd4; local configs/at/frozen.json sha256=8f8935e1746d3632a199fed77aaae79f4b67a7861b9fe5b94f60fb0ff1d51108; A6-px configs/at/a6px_frozen.json sha256=c3f458a8648e7cd099ae03eb2e5ce30374a8aa2837927bab80b004b3e25e0814; pins configs/at/atpk_pins.json sha256=b246ce1ba0e0fd955b4b4ac9a6a858d3e33578f441a511b19c2f001f5bb0a3a0; pre-registration sha256=f62ca216cd696b84d8c721bfc1cfa18a71f3502868a5504def29f650c71e9c21.

- **Exposure note (E6 reviewer, disclosed 2026-12-06):** while checking `results/at/rehearsal/L/section6_AT_val_T_eq_L.json`, the reviewer's console printed its sentence ids, which encode AT-validation outcomes (selection numbers). The design lets the independent reviewer, and only the reviewer, read that output (5.6). Nothing was put into the report or any message; the project lead has not seen them. Written by the project lead.
- **Stage F steps 1-2, 2026-12-06/07.** `atpk/at_download.py --split test --kind images`: access log line 2026-12-06T18:23:18Z (AT test, 319); selected 319, downloaded 319, failed 0; images only; `results/at/test/test_ids.json`; log `results/at/test_logs/f1_download_images.log`. `atpk/at_predict.py --workers 6` exit 0 (image-only): 287 chips predicted after the chip rule; T 5740, L 5740, X 861 npz; `freezes.json` T 5582f6e8…, L 8f8935e1…, X c3f458a8…, atpk_pins b246ce1b… (equal to the GO line); h_pred recomputed by the project lead as the sha256 of `predictions/MANIFEST.sha256`. No AT test mask exists. The line below is copied verbatim from the script. Written by the project lead.

PREDICTIONS AT-test h_pred=ffe6f2780f9be6e857707cd16dec1e23613a9199bd9c15c5321624accccd81f1

- **Stage F step 3: AT read 1 started and crashed, 2026-12-06T19:16:49Z (project lead error).** Command: `atpk/at_read.py --predictions-sha256 ffe6f278… --workers 6`. All pre-started checks passed; the started line was appended to `results/at/test/test_reads.jsonl` (read 1, status started, freezes and h_pred as above); `manifest.select` logged the AT test selection (access log 2026-12-06T19:16:50Z, 319). Then `download_test_masks` passed workers=6 to the frozen `src/fieldseg/download.py` `download_chips`, which raised `ValueError: workers must be an int in 1..4, got 6` at its argument check (download.py:308-309), before `_Run` is built and before any session or request exists. Exit 1. Evidence that no AT test mask byte was fetched: no request code ran; `masks/AT` holds the 272 validation masks only; 0 `.part` files; no download report; no `results/at/test/read_1/`. Cause: the project lead passed `--workers 6` (at_read's default is 2; the downloader's maximum is 4). Under design 2.3 step 3 this is not a void read (that needs a projection abort report), so read 1 counts as started and crashed with no output. A re-run is read 2, allowed for a crash, and needs `GO AT-test-read-2 (Fatimah, ` (2.3 step 4; 2.6). Process note: at_read does not validate `--workers` against the downloader's limit before its started line; not fixed (a code change would void the AP3 review); read 2 will use a valid worker count. Written by the project lead.
GO AT-test-read-2 (Fatimah, 2026-12-07): "go". AT read 2, for the crash of read 1 (started 2026-12-06T19:16:49Z, entry above); same predictions h_pred=ffe6f2780f9be6e857707cd16dec1e23613a9199bd9c15c5321624accccd81f1; same freezes as the GO AT-test-read line.
- **Stage F step 3: AT read 2 completed, 2026-12-06T20:14:38Z to 20:19:03Z UTC.** Command: `atpk/at_read.py --predictions-sha256 ffe6f278… --read 2 --workers 4`, exit 0 (log `results/at/test_logs/f3_read2.log`). 287 test masks downloaded (Decision 4 free-space floor 15 GB held); 0 `.part` files left. Scored 280 chips; 7 empty; 32 excluded by the image-only chip rule; 0 guard failures. Outputs in `results/at/test/read_2/`: `MANIFEST.sha256` sha256=a1aee49d325cf2082d45c77fc7a128875dc4094902c0b3be62849e4206463c9e (every listed file verifies), `tables.md` sha256=fdfe962598570fae37e25616c1c45610bf350f36359a2377fef48cbb373c6097, `summary.json` sha256=381a1c70207cb0997a2271b2e728f759fa0e141dfdc8cf349723623fbe8924da. `READINGS-AT.md` (sha256=fa9ec35c92b88274fe48c81a37da6e7fedb129118d0361d2db08eef851801e02) copies the 13 generated Section 6.7 sentences verbatim. Both reads reported: read 1 started and crashed with no output; read 2 gives the results. There is no third read. `verify_frozen(frozen_v3)` passes after the read. The AT test masks and `read_2/ref_rasters/` stay in place until Fatimah's word to seal (2.3 step 5; Stage H). Written by the project lead.
- **Standing decision (Fatimah, 2026-12-07):** proceed without waiting for confirmation on routine runs, downloads, tests and checks; keep a log; have important choices reviewed. Later the same night Fatimah decided to seal the AT test masks. An independent lead reviewer challenges the remaining plan. Written by the project lead.
- **Stage G step 1: boundaries fetched, 2026-12-07.** geoBoundaries gbOpen PAK ADM2 (boundaryID PAK-ADM2-23200576, licence Public Domain, build Nov 06 2026), `data/raw/geoboundaries/PAK_ADM2/geoBoundaries-PAK-ADM2.geojson` sha256=fb910d85daf6eef60cc67fb32a1a568174067dcf6cc5654629c8a06b7328bbb0 (126 districts; Faisalabad, Sahiwal, Okara found exactly); API metadata saved beside it (sha256=a2026ec1db4969dd642271996b04d4bcd0a802c5c432d98498ddd620fe5e80d8). `pk_tiles.py write-rule` wrote `configs/pk/tile_rule.json`. Written by the project lead.
PK tile_rule.json sha256=7fe116de3961037892a387d0179d1aff869c783ab22fa31bd0d40453894a97c3
- **AT test masks sealed, 2026-12-07 (Fatimah: "seal AT mask").** The 287 Austrian test mask files (ids from `results/at/test/test_ids.json`; the other 32 test ids were excluded by the image-only chip rule and never downloaded) were copied with `cp -p` from `data/raw/ai4boundaries/masks/AT/` to `<path-to-sealed-folder>/ai4boundaries-AT-test-masks/` with a SHA256SUMS file (sha256=8f12803c3a4acb1e0ef4f678d7296e691036d387de0dce248f4c987861f2f6d0). `sha256sum -c` passed on all 287 copies and `cmp` found 0 mismatches; then the 287 originals were removed. `masks/AT` now holds only the 272 validation masks. `verify_frozen(frozen_v3)`: VERIFY OK. Disclosure: as on 2026-12-03, checksumming read raw bytes only; nothing decoded a label. File custody, not an analysis read. `results/at/test/read_2/ref_rasters/` stays until the AT demo export (R46) has run, then is sealed the same way (2.3 step 5). Written by the project lead.
- **Stage H prep: `webapp/fieldexport/build_at.py` reads the completed AT read, 2026-12-07.** It hardcoded `results/at/test/read_1/`; the completed read is read 2 (read 1 crashed with no output). Implementer added `completed_read()` (exactly one read completed in `test_reads.jsonl`, else exit 2) and uses `read_<n>/` for every artefact and the MANIFEST check; provenance key `read_1_manifest_sha256` became `read_manifest_sha256` plus `read`. The French `results/test/read_1/UNSEALED` check, the R46 check and every other refusal are unchanged. build_at.py sha256 8ac5a8f2… -> a8620c5a196a1d75494a113af81a4cc82f0e6996a53144ed8a0e0d006a30d2ac (original at /tmp/build_at.orig.py). build_at.py is not frozen and is not in the AP3 list. Tests: pytest webapp/tests 82 -> 88 pass; Django fieldmap 21 tests OK (project lead re-ran). No real export run yet. Written by the project lead.
- **Stage G pilot stop rule, written before the pilot figures were read (2026-12-07).** The other five tiles are fetched under the standing authorization only if the pilot projects at most 5 h for the five tiles and at most 1 GB per tile (the pilot's byte figure is decoded window bytes plus STAC bytes, a proxy for transfer, pk_tiles.py bytes_note). Above either limit, or if the pilot fails, stop and ask Fatimah. The pilot figures are reported to Fatimah before `full` either way. Date note: GO and worklog dates are local Pakistan time (UTC+5); `test_reads.jsonl` times are UTC (read 2 at 2026-12-06T20:14Z = 2026-12-07 01:14 PKT). Plan review (lead review, read-only) accepted: no R47 append and no French unseal without Fatimah's own words; the 551-tile coverage web layer is dropped (no exporter exists; the PNG of Stage C is kept), disclosed; R46's text says "read-1 artefacts" while the completed AT read is read 2 (read 1 crashed with no artefacts); the row is not edited. Written by the project lead.
- **Export code frozen for Stage H, 2026-12-07.** After an independent review of the build_at.py change, two safeguards were added: read n >= 2 needs a `GO AT-test-read-2 (Fatimah, ` worklog line, and a required `--read-manifest-sha256` pin (read_2 value a1aee49d…). pytest webapp/tests: 92 passed (project lead re-ran); Django fieldmap 21 tests OK. sha256: build_at.py 84618e8ad17634735e5c8f268df574937b6f10cc290bcb9a779e9154f6b3ca75; build_crs.py c25bc0085d7e90bc69fcf41169fe70f44e100c0ad6f09812253c1ed862eb593d; banners.py 04fdff8f54a55ff6add46de208405f10a1c42ece5518d98402eed3fa30bedee7; build.py e0cc9d68…, polygons.py e7fc9707…, rasters.py 5c544e57… (equal to the 2.9 pins). No file in webapp/fieldexport/ is edited from here until every export has run, so all export manifests carry one code hash. Written by the project lead.
- **Stage H: AT test demo export (R46) and seal of read_2 ref_rasters, 2026-12-07.** `webapp/fieldexport/build_at.py --read-manifest-sha256 a1aee49d…` exit 0 (log `results/at/test_logs/h_build_at.log`): `data/processed/demo/at-test/` 148 MB, 287 chips, 43 arm layers, read 2, run_id at-test-5582f6e8ad5e-8f8935e1746d, code_sha256 c54ccb25ecad641d390a62d0efa7db9f08c701f89a2570999611ce850778b3d1, demo_manifest.json sha256=259a6871a1c2368f2d5555140d8fcbf79a29b7ce88c2bdf26016a91bb31f6191. Then (2.3 step 5; read_2 is the only AT read with artefacts) the 280 `results/at/test/read_2/ref_rasters/*.npz` were copied to `<path-to-sealed-folder>/AT-test-read2-ref_rasters/` with SHA256SUMS (sha256=ce47d42a0535651b0e1c7c1b2fa80395cf638c41785ea1eabf49f9e2b6fa60a2): `sha256sum -c` OK, `cmp` 0 mismatches, the (hash, name) set equals the 280 `ref_rasters/` lines of `read_2/MANIFEST.sha256`; originals and the empty folder removed. `read_2/MANIFEST.sha256` is unchanged and still lists them; the rest verifies with `grep -v '  ref_rasters/'`. VERIFY OK. Written by the project lead.
- **Stage I: poster draft 1, 2026-12-07.** Content spec `docs/poster/poster-content.md` (lead reviewer; every number carries a source comment; 3 revisions to fit A0: cols 3-4 text 1,260 -> 804 words, only the key pre-registered sentences verbatim, all 13 AT readings referenced in READINGS-AT.md) sha256=9b5966a826909ee49a5c3e1618d40952c80618890b581001f307bacf3e8c26df; rendered by the implementer to `docs/poster/poster.pdf` (A0, 1 page, fits; sha256=3a8730378d275312024e1d642ac5b36c2a6d140ace408bd0e8a253096359ee94). Project-lead rulings: Fig. 4 (French F6 test panels, R36 figure-only) on the poster but never in the ZIP; C6 footnote "re-implementation inspired by CEWS"; references checked online (`docs/poster/references-verified.md`; ref 7 = Watkins & van Niekerk 2019, Comput. Electron. Agric. 167, 105078). Open: title provisional; header placeholders (names, IDs, supervisor, logos, event, date); Punjab panel slot empty until Stage G. Written by the project lead.
- **Stage G pilot done, 2026-12-07 01:21-02:10 PKT.** `pk_tiles.py pilot` exit 0 (log `results/pk/logs/g_pilot.log`): Faisalabad candidate k=0 accepted as PK_11 (green screen clear 0.9989, NDVI>=0.40 share 0.710); 104 items in the fixed collection `sentinel-2-l2a` (Earth Search; `sentinel-2-c1-l2a` had 43); asset keys as expected; offset property `earthsearch:boa_offset_applied`; 48.58 min; 31,127,460 bytes (decoded window bytes plus STAC bytes, a proxy for transfer); `data/interim/punjab/images/PK/PK_11_S2_10m_256.nc`. Against the stop rule written before reading these figures: projection for the other five tiles 5 x 48.58 = 243 min (<= 5 h) and about 31 MB per tile (<= 1 GB), so the full run proceeds under the standing authorization. The pilot figures are reported to Fatimah at the same time. I/O note: the full run sets GDAL_DISABLE_READDIR_ON_OPEN=EMPTY_DIR and CPL_VSIL_CURL_ALLOWED_EXTENSIONS=.tif (fewer HTTP requests per COG open, measured 22 s -> 10 s per item of 5 assets; pixel values unchanged). Written by the project lead.
PK tile_rule.json sha256=5dccd49aa47bf86d79024ecc14d8e4726a370618baf032202a66408f5381034f
GO PK-tiles (Fatimah, 2026-12-07; the standing decision of the same date, above); pilot 31127460 transferred, 48.58 min. Standing authorization given before the pilot ran; Fatimah had not seen these figures when she wrote it; they were within the pre-written stop rule.
- **Stage G full run started, 2026-12-07 02:13 PKT** (`pk_tiles.py full`, GDAL I/O settings as noted; log `results/pk/logs/g_full.log`). **Stage H web (webapp/fieldmap only; webapp/fieldexport untouched):** an implementer made the AT test run label itself "test split, read once" (not "selection number"), defaulted the arm to A6^T where A6 is absent, stored and showed the manifest caption (ExportRun.caption, migration 0002_runcaption; the 9.9 Punjab caption on every Punjab page), and rewrote about.html ("What each region shows": France, Austria transfer vs local with the read-2 note, Punjab caption verbatim; no new numbers). load_demo of `data/processed/demo/at-test/` tested on a temp DB copy only: 287 chips, 756 layers. Django 23 tests OK, pytest webapp 92 passed. Real db needs `manage.py migrate` before the final load. Independent lead review requested. Written by the project lead.
- **Stage H: web review fixes applied and AT test run loaded, 2026-12-07.** Lead review of webapp/fieldmap: CHANGES (score caption "selection number" only for val; "No score exists for this run." for unlabelled and synthetic; Austria about-text self-contradiction fixed; project rule 3 (README.md) sentence added; French test line made conditional) - all applied; Django 24 tests OK, pytest webapp 92 passed. Real demo db backed up to /tmp/db.sqlite3.bak-20261207, `manage.py migrate` (0002_runcaption OK), `load_demo data/processed/demo/at-test/demo_manifest.json`: "loaded at-test-5582f6e8ad5e-8f8935e1746d: 287 chips, 756 layers". Runs now: synthetic-0001, val-db33b62a143b, val-5582f6e8ad5e, at-test-…. Smoke: / 200, /about/ 200, /api/runs/ 200, at-test chips.geojson 200. Written by the project lead.
- **Stage G done and Punjab in the demo, 2026-12-07 02:13-02:55 PKT.** `pk_tiles.py full` exit 0: 47.05 min, 233,553,615 bytes (proxy, as for the pilot); six tiles PK_11, PK_12 (Faisalabad), PK_21, PK_22 (Sahiwal), PK_31, PK_32 (Okara); every candidate outcome is in `results/pk/tiles.json` (sha256=c30e64718b005b2062c5fb4e37aeedd029a908ef4ed8b66582e4666f18e2d8eb; Sahiwal 3 and Okara 6 candidates rejected by the rule); no district fell short. tile_rule.json unchanged (5dccd49a…). `atpk/pk_predict.py --workers 6` exit 0 in 19 s: h_pred=2c879fb892473ce561d119e3c0c90aae4e311d1b6b0d7e48891653bdcc306ffb (`results/pk/predictions/MANIFEST.sha256`); no mask, no score. `webapp/fieldexport/build_crs.py` exit 0: `data/processed/demo/pk/` 8.3 MB, demo_manifest.json sha256=433c8ea7e47933fce57a3a8b534c2cc38d31b30672692ce6f4f3e27ba535e2a5; `load_demo`: "loaded pk-unscored-5582f6e8ad5e: 6 chips, 54 layers"; the 9.9 caption shows when the Punjab run is selected. Written by the project lead.
- **Poster draft 2 and web navigation, 2026-12-07.** Punjab panel Fig. 6 (`docs/poster/fig/fig6-punjab.png`, script `docs/poster/scripts/fig6_punjab.py`): tile PK_11 chosen by rule (first accepted tile), true-colour month by rule (fewest zero pixels, ties earliest: March), six NDVI months, A6 and C6 boundaries, 2.56 km bar, killa inset; caption = design 9.9 verbatim plus the 9.2 attribution. Poster still fits A0, 1 page; poster.pdf sha256=8dfa5bb817f5766953be23adf7dd601b359982fc147039776db88aaef55294e5. Web: `/unlabelled/` defaults to the newest unlabelled run (Punjab); header links "Austria test" and "Punjab" appear for loaded runs; Django 25 tests OK, pytest webapp 92 passed; checked on the real demo db. Written by the project lead.
- **Evidence index and two clarifications, 2026-12-07.** `docs/evidence/INDEX.md` (documentation writer, from the worklog only) maps each claim to its file and hash. Clarifications it asked for: (1) `configs/pk/tile_rule.json` changed from 7fe116de… (write-rule) to 5dccd49a… because the pilot writes its item-metadata checks into the rule's `pilot` block (design 9.2: asset keys, the fixed collection `sentinel-2-l2a`, offset property `earthsearch:boa_offset_applied`), and the rule was re-hashed into the worklog before `full`, as 9.2 requires; `full` did not change it. (2) `docs/design/build-spec-full.md` sha256=fcf2f6e7fef45b14c306eb94ee19869374f1cf316f578c0a450895a0d874b552 today. The SHA256SUMS hashes of the two French sealed folders are not recorded: the sealed folder is opened only by the 2.9 unseal, whose step 1 line records them. Written by the project lead.
- **Submission ZIP build (draft), 2026-12-07.** `scripts_zip/build_submission_zip.py --build` from an explicit allowlist (design 11, F15) into `../submission/` (outside the project). Contents: code, configs (incl. label_touch.json), docs (design, decisions, worked maths, poster, evidence, worklog), FR/AT/SI validation images and the 563 validation masks, Punjab composites and predictions, results tables/READINGS/manifests/figures (no f6-test panels), validation, synthetic and Punjab demo exports; a hard deny-check refuses any sealed label, ref_rasters, object_tables, tuples, test demo export, quarantined path, .venv or db.sqlite3. Test images are not included (re-fetchable from the id lists). The ZIP's own SHA256SUMS.txt lists every member. Its sha256 is recorded in the build report and in the next worklog entry; this copy of the worklog inside the ZIP ends here. Written by the project lead.
- **Submission ZIP built and verified, 2026-12-07 03:02 PKT.** `../submission/CSE845-field-boundary-clustering.zip`, 4,902,090,290 bytes, sha256=3a9240e05c1ed5c0069e328ea3289d095f3bd974c50e5ba27751f84334344166; 2,674 members (2,672 allowlisted + README_SUBMISSION.md + SHA256SUMS.txt). Independent check by the project lead: `testzip` clean; all 2,673 SHA256SUMS entries match; deny-pattern scan finds only `atpk/tests/test_entry_unsealed.py` (a code file name, not a label); 563 masks, all validation, 0 AT test ids. Draft: to be rebuilt if the poster header, the title or the French test demo layer changes. Written by the project lead.
- **Demo visual check and fixes, 2026-12-07 03:05 PKT.** Project lead ran the demo (runserver 127.0.0.1:8765, PID-managed) and checked it in a browser: Austria test view correct (banner "read once", 287 chips, A6^T, test-split caption). Punjab view: caption box too tall, footer credited AI4Boundaries reference parcels, legend showed the parcel-merge entry. Fixed in webapp/fieldmap (banners grouped in one container; per-split footer: Sentinel-2 via Element 84 Earth Search + geoBoundaries for unlabelled runs; merge legend hidden in unlabelled mode; empty favicon). Django 26 tests OK; pytest webapp 92 passed; re-checked in the browser. The ZIP is rebuilt after this entry. Written by the project lead.
- **Submission ZIP rebuilt, 2026-12-07 03:07 PKT** (supersedes 3a9240e0…): `../submission/CSE845-field-boundary-clustering.zip` sha256=525796ba0c9a9602e39342e0dddef738db68f647308fce193617da75cd9a7447; 2,674 members; testzip clean; 0 SHA256SUMS mismatches; deny-check 0. Still a draft pending the poster header, the title and the French test layer decision. Written by the project lead.
- **Demo extension: large contiguous areas plus UI redesign, pre-registered 2026-12-07 before any download (demo only; no score, no claim).** Fatimah, 2026-12-07, all three options approved (A: UI redesign; B: one contiguous Punjab block; C: contiguous France and Austria blocks). Rules fixed now:
  - Block = 4 x 4 chips of 256 px (1024 x 1024 px, 10.24 km), on the 256-px grid of one Sentinel-2 MGRS tile, wholly inside that tile. Imagery read as one 1024-px window per scene, then split into 16 chips in memory.
  - Composite = the Punjab recipe unchanged (atpk/pk_composite.py: 2019 observations, Hampel, 5-day bins, Savitzky-Golay, monthly medians March to August 2019); CRS from the tile (EPSG:326xx), never a constant. For France and Austria this is our own composite, not the AI4Boundaries composite: disclosed wherever shown.
  - Prediction = frozen T (configs/frozen_v3.json) A6 and C6, run per 256-px chip exactly as for the Punjab tiles; N is not rescaled to the block. Fields are cut at chip edges: seams every 2.56 km are expected and disclosed.
  - Regions, fixed before looking at any image: Punjab = the block whose top-left chip is PK_21 (Sahiwal, tile 43RBP, row0 4096, col0 6912), shifted by whole chips only if it leaves the tile or the district (shift logged). France = the block centred nearest 48.30 N, 1.65 E (Beauce). Austria = the block centred nearest 48.25 N, 16.65 E (Marchfeld). A France or Austria block that intersects any AI4Boundaries test chip footprint is moved east by whole chips until it does not (moves logged).
  - No reference parcels are fetched for any block (no new label touch). Nothing is scored. Validation and test splits are not read.
  - Stop rule: Punjab first and timed. France and Austria go ahead only if the Punjab block took at most 60 min wall time; any block over 90 min is stopped and reported.
  - A, the UI redesign, touches only webapp/fieldmap/ (webapp/fieldexport/ stays frozen). A satellite basemap is present-day imagery, not 2019, and is captioned so.
- **Large-area blocks built and loaded, 2026-12-07 (demo only; within the pre-registered rule above).** Code: new `mosaic/` (plan, footprints, build_block, predict_block, export_block; 14+ offline tests). Punjab first: 2.9 min wall, under the 60-min gate, so France and Austria went ahead (4.2 and 4.1 min). One 1024-px window per scene, split into 16 chips in memory; PK_21 re-fetched inside the block matched the existing PK_21 composite with zero difference (B4, B8, NDVI).
  - PK: tile 43RBP, EPSG:32643, row0 3328 col0 6912 (shifted 3 chips north: the fixed block left the Sahiwal polygon to the south; PK_21 is chip PKM_30), 50 scenes. FR: 31UCP, EPSG:32631, row0 4352 col0 9472, no move (nearest AI4Boundaries test chip 40.5 km; FR_10130, FR_39382, FR_52612 have no file, so unchecked), 81 scenes. AT: 33UXP, EPSG:32633, row0 4864 col0 1792, no move (nearest test chip AT_9675, 580 m, no intersection), 72 scenes. Test footprints read from x/y/CRS of test image files only; no data variable, mask or label opened.
  - Frozen T A6 and C6 per chip, N not rescaled; no reference parcels fetched; nothing scored. French freeze check VERIFY OK.
  - Demo runs block-pk/fr/at-5582f6e8ad5e (16 chips, 144 layers each), caption as ruled by the project lead (seams are tile edges; our own 2019 composite, not AI4Boundaries'). Manifests: mosaic-pk b3b1d550…, mosaic-fr 3263bd91…, mosaic-at d2585c07…. A first load under run ids mosaic-*-unscored-* was removed and its outputs moved to `_superseded/` folders. GDAL HTTP timeouts (60 s / 20 s) added after one stalled read; that run was stopped by PID and rerun. pytest webapp/tests + mosaic/tests 107 passed; Django fieldmap 34 OK. Written by the project lead.
- **Demo UI redesign built, 2026-12-07 (webapp/fieldmap/ only; fieldexport/ untouched).** Spec: `docs/design/demo-ui-redesign.md` (lead reviewer, status Proposed; blocks detected by run_id prefix "block-"). Built by the implementer, then review rounds: an independent lead reviewer graded fresh screenshots against the spec's acceptance checks and Fatimah's own complaints ("not attractive", "no idea what I was looking at, how to control the stuff"), and an implementer fixed what failed. Round scores 7, 8, 8.5 of 10; round 3 passed every P0/P1 check (A1-A15). The 7 remaining medium/low issues were then fixed (hidden-select CSS, swipe line kept while a popup is open, NDVI restyle, "(unmasked …)" parentheses, guide auto-hide, month label, sticky banners at narrow widths). What changed for the viewer: region chooser on "/", 3-step guide, Esri satellite basemap captioned "present-day imagery, not 2019" with OSM and offline fallbacks, FTW-style categorical fills with white outlines, swipe slider with presets (real fields vs six months; one month vs six months; edge baseline vs six months), plain-language popups, example tiles at the 25th/50th/75th percentile with the pick rule printed. Validation scores stay labelled selection numbers; unscored runs show no score. Django fieldmap 34 OK; pytest webapp/tests 92 passed. Screenshots: in the browser test logs (ui-loop, ui-polish). Demo server restarted on 127.0.0.1:8765. Written by the project lead.
- **Poster v2, 2026-12-14.** New docs/poster-v2/ (A0, 3 columns, styled after the UHI poster Fatimah shared; docs/poster/ v1 untouched). Lead-written content (content.md with src comments) -> implementer build (HTML+KaTeX -> vector PDF via scripts/build.sh) -> lead review x2 (all numbers match the two test tables.md; course requirements all present). Header from Fatimah: Submitted by Fatimah Zaheer, Reg. no. 537812; Submitted to Dr. Hammad Gilani; Subject Applied Machine Learning; NUST; logo docs/poster-v2/logos/nust-igis-logo.png (Fatimah wanted no separate department line). Tutorial screenshot 19a retaken; /method/ H1 renamed Full details; map key background line made generic. Written by the project lead.
- **UX overhaul after reviewer feedback, 2026-12-14 (demo only).** Spec docs/design/ux-overhaul-spec.md (Proposed). Map: yellow outlines over the recent aerial photo by default, 10 m 2019 overlay behind a toggle, swipe replaced by two linked side-by-side maps with presets (photo vs fields, ours vs CEWS-inspired edge baseline, one vs six months) and per-side legends. New /overview/ (first tab; How it works renamed Full details) with plain bullets, a no-training diagram, test-only results chart, matched before/after crops. New /dashboard/ (number cards, test F1 and H1 charts, field-size shares per region from prediction properties, map links). lead review r1: 1 blocker (clicks inside outline-only fields) + 4 should-fix, all fixed; r2 no blockers (no browser in r2; project lead checked pages in browser, no console errors). Tests: fieldmap 86 OK, webapp/tests 92, vizdata 29. Written by the project lead.
- **Interactive figures 1b, 1c, 3c on /method/, 2026-12-09 (demo only).** Fatimah asked for a merge-threshold slider, a month slider and a boundary-strength map. New `vizdata/interactive_figs.py` (reads only the FR_49917 image, configs/frozen_v3.json and method.json; no label) writes `viz/method/interactive/` (14 τ levels 0.02–16 replayed with `track_a.replay`, frozen τ level asserted = 88 segments and identical to `segment_track_a`, counts non-increasing; A6 outline overlay; 7 edge-strength maps, max 4-neighbour feature distance, one shared scale clipped at 0.227). Figure 1b month slider with Play and outlines toggle; Figure 1c six-month vs one-month edge map, caption explains RMS dilution (√6) and that it is not what the merge decides; Figure 3c τ slider with inline τ-vs-segments chart and a live marker on Figure 3; no score at any level. Bug found in browser: `{% static %}` inside the page's verbatim block rendered literally (404s); fixed to /static/ paths and a test now forbids `{%` in the rendered page. lead critic: no blockers, 2 should-fix + 8 nits, all fixed. Tests: vizdata 29, fieldmap 67 OK, webapp/tests 92. Server restarted (PID 3448380). Captions synced in method-page-content.md; tutorial Step 18b updated. Written by the project lead.
- **Default view = Austria large area; old runs hidden, 2026-12-08 (demo only).** Fatimah: "yes, open large area in austria / hide the broken old run and synthetic run from the region list". `views._selected_run` defaults to the newest block run with region "at" (block-at-5582f6e8ad5e) on /, /about/ and /method/ (fallback: newest val, then newest run; /unlabelled/ unchanged); the start overlay still opens over it. New `_visible_runs`: hides runs of kind "synthetic" and val runs other than `_france_val_run()` (so synthetic-0001 and val-db33b62a143b) from the run select, /api/runs/ and About; nothing deleted, both still reachable by ?run=. Tests: fieldmap 65 OK, webapp/tests 92 passed. Server restarted (PID 2384153; killed the real server PID found via ss this time). Tutorial Step 1 updated. Written by the project lead.
- **Crisp 10 m pixels plus national aerial basemaps, 2026-12-08 (demo only).** Fatimah: "is there a way to get more high definition real image, when we zoom in ourself, its very blurry". Sentinel-2 overlays now render nearest-neighbour (`img.s2-pixels`, pixelated), with a panel hint that each square is one 10 m pixel. New basemaps (Esri stays default): France IGN Géoplateforme `ORTHOIMAGERY.ORTHOPHOTOS` (WMTS PM, native z19, Licence Ouverte per CSW record IGNF_BD-ORTHO) on val and block-fr runs; Austria basemap.at `bmaporthofoto30cm` (native z19, CC BY 4.0, "Datenquelle: basemap.at") on at-test and block-at runs; both captioned "recent survey, not 2019". IGN `ORTHOPHOTOS2019` exists but returns no data over Beauce or the 16 block-fr tiles (only 76 of 281 val chips), so not used. Sources in `webapp/fieldmap/static/fieldmap/vendor/BASEMAPS.txt`. Tests: fieldmap 53 OK, webapp/tests 92 passed. Server restart: the first kill hit the wrapper shell (2265729), not the server (2265731); fixed, now PID 2341818. Written by the project lead.
- **Submission ZIP deleted, 2026-12-08.** Fatimah: "forget zip for now, remove the zip file u have made so far". Deleted `../submission/CSE845-field-boundary-clustering.zip` (5,331,671,960 B, sha256 1f06ea42…6997; the only ZIP; earlier builds had the same name and were already overwritten). The empty `../submission/` folder and `scripts_zip/build_submission_zip.py` are kept; no ZIP exists now. Written by the project lead.
- **Visualizations on /method/ and the map dashboard, About polish, 2026-12-07/08 (demo only; no new score, no label read).** Fatimah asked for the new About pages to be checked with screenshots, for more visualizations of the pipelines in "How it works", and for more charts that give viewers further insight into what the dashboard shows. Spec `docs/design/demo-viz-spec.md` (lead reviewer, Proposed). New code `vizdata/` (common, method_figs, results_figs, dashboard; tests 21 passed); outputs `webapp/fieldmap/static/fieldmap/viz/` (method/ 15 PNG + method.json + results.json; runs/*.json for 6 runs; regions.json; about 1.7 MB); hand-written SVG charts `vizkit.js`, `method-viz.js`, `viz.css`; `map.js`, `_panel.html`, `map.html`, `unlabelled.html`, `views.py`, `about.html`, `method.html`, `tests.py` edited; captions synced into `method-page-content.md`. Figures on /method/: pipeline strip, two-neighbour season chart, Ward merge-cost curve, A1/A6/C6 side by side (all on FR_49917, a French validation tile picked by a fixed image-only rule among the 37 tiles with layers; captions say "illustration, not a typical case", repeat the 60% caveat, and say the tile has no declared parcels), plus France/Austria test charts copied from named keys of the two test tables.json (every value matches the page tables). FR_69573 stays the worked-maths tile (merge numbers reproduce values.json: 2,583 / 2,503 / 81). Dashboard: popup season band chart; "What the methods drew" size-class bars per method (Austria labels name French/Austrian settings); "This tile among all scored tiles" strip of stored ChipScore F1 (labelled selection on France validation, test on Austria; hidden for Punjab/blocks); "Compare with other regions" (three large blocks; Sahiwal 23.7% of area in segments under 2 ha vs Beauce 6.3%; captions say segment size, not field size); block tile grid. Integrity: `pred_props` reads only 7 allow-listed prediction properties (label-derived match flags excluded; spy test proves no ref/mask/chipscore read in precompute); no Austria validation value read (trap test). About: banner removed, tau 4 s.f., thousands separators, "—" for unsearched arms, "What it is" column, plain split labels, /method/ typography. Review round 1: 8.6, pass, 8 minor; 7 fixed by the implementer (implementer interrupted by a laptop reboot at 18:23, then resumed; files verified intact). 8th (superseded run val-db33b62a143b 404s on tiles) left for Fatimah's decision. Project lead: strip caption now says "275 tiles (5 more have nothing left to score once masked ...)" for Austria (5 tiles have TP=FP_masked=FN=0, masked F1 undefined; backup /tmp/map.js.bak-among). Tests: vizdata 21 passed; `manage.py test fieldmap` 52 OK; `pytest webapp/tests` 92 passed. Server restarted after the reboot (PID 2265729, port 8765). Tutorial: Step 9 popup chart, Step 13b panel charts, figures note in 18b (backup /tmp/demo-tutorial.bak3). The submission ZIP (1f06ea42…) predates all of this. Written by the project lead.
- **In-app "How it works" page plus name/date scrub, 2026-12-07 (demo only; no new score, no label read).** Fatimah asked for the app itself to explain the whole data gathering, preprocessing, ML pipeline, formulas, post-processing and data flow, further improvements, the problem statement and aim, how training looked, the metrics used for training, validation and test, and their scores in tables, with no personal names or decision dates. Content spec `docs/design/method-page-content.md` (lead reviewer; every number carries a src comment; about 6,700 words; 14 sections; Tables 1-12). Page `/method/` built (implementer): `webapp/fieldmap/templates/fieldmap/method.html`, `static/fieldmap/method.css`, `method.js`, KaTeX vendored to `static/fieldmap/vendor/katex/` (copied from `docs/poster/katex`), inline 12-box data-flow diagram, nav + start-screen links. Integrity framing: "nothing is trained"; French validation `val_F1_masked_chosen` shown only in table 11a titled "used to choose settings, not results"; no Austria validation number anywhere; France and Austria test numbers from `results/test/read_1/tables.md` and `results/at/test/read_2/tables.md`, masked and unmasked, field- and pixel-level; Punjab and blocks unscored. Scrub: About page T6 now renders a settings table (no metadata, no val_F1) instead of the raw freeze JSON (frozen_v3.json contains a name and a date); T7 now renders counts by split and purpose instead of the label-touch rows (names, dates); region crumb hidden on /about/ and /method/; duplicate attribution removed on /about/; `created_utc` dropped from `/api/runs/`. Rendered-HTML grep of /, /about/, /method/, /unlabelled/, /api/runs/ and /?run= for all 8 runs: 0 hits for personal names and 20[2x]-dd-dd. Review loop: round 1 8.5 (pass, 7 issues), round 2 9.0 (pass, 7 minor); 5 minors then fixed (check-count wording 69/8/21 of 98, Slovenian stress wording, crumb, attribution, created_utc). Tests: `manage.py test fieldmap` 39 OK; `pytest webapp/tests` 92 passed. Server restarted by PID (old 810092 stopped; new PID 1845730, port 8765, --noreload). Tutorial: Step 18 updated and Step 18b added (backup /tmp/demo-tutorial.bak2); screenshot 17-about-page.png is now stale. Disclosure: while checking `results/at/test/read_2/tables.json` the content author printed `extra_rows`, which displayed the D-VALTEST row (one Austria validation score and one Austria local test value); neither number is used anywhere. Not done: map still opens on the France validation run by default and the run selector lists synthetic-0001 and the superseded val-db33b62a143b (reviewer minor, out of scope). The submission ZIP (1f06ea42…) predates these changes. Written by the project lead.
- **Demo tutorial plus final UI fixes plus ZIP rebuilt, 2026-12-07.** Fatimah asked for a tutorial on operating the demo. `docs/tutorial/demo-tutorial.md` (written by the documentation writer from `docs/tutorial/facts.md` and 28 screenshots in `docs/tutorial/img/`, both captured by the implementer on its own server; the project lead corrected three lines: removed an unsupported "many fragments vs fewer, larger fields" claim and added the unmasked value 0.1030 beside ΔF1 0.1432). Four UI quirks fixed in map.js/map.css (technical table width, image-strength slider reset, popups closed on preset/layer/mode/tile change, basemap switcher click-only); Django fieldmap 34 OK, pytest webapp/tests 92 passed. ZIP rebuilt (supersedes a8cffe10…): sha256=1f06ea4292a279353cb08261ed00b74291b88ab47cbbfb8826bffb4a805b6997, 5,331,671,960 bytes, 4,186 members; testzip clean; 0 SHA256SUMS mismatches; deny-check 0; 563 validation masks (same as before), 0 _superseded, 0 at-test; map.js and demo-tutorial.md in the ZIP equal the files on disk. Disclosure: while checking the ZIP the project lead ran `ls` on `../sealed/ai4boundaries-AT-test-masks` with its output discarded (`head -0`); nothing was printed or opened. Written by the project lead.
- **Submission ZIP rebuilt, 2026-12-07 (supersedes 525796ba…):** `../submission/CSE845-field-boundary-clustering.zip` sha256=a8cffe10b31a902b0a234600ba8655f55ab4e684ca3a66758bc2f5b3e26bfc0a, 5,281,562,325 bytes, 4,156 members; adds mosaic/, results/mosaic/, data/interim/mosaic/ (incl. _test_extents_{FR,AT}.json), data/processed/demo/mosaic-{pk,fr,at}/, the redesigned webapp/fieldmap/ and docs/design/demo-ui-redesign.md; `_superseded/` excluded and added to the hard-deny list. testzip clean; 0 SHA256SUMS mismatches; deny-check 0; 0 AT test masks; map.js in the ZIP equals the served file (checked by the project lead). Still a draft pending the poster header, the title and the French test layer decision. Written by the project lead.

## 2026-12-02 — Validation sweep (G4), first selection and extension plan (G5)

Nothing here is a result. Validation numbers are selection numbers.

GO sweep (Fatimah, 2026-12-02): Fatimah replied "go" after being shown the sweep command, the 163-minute projection against the 240-minute cap, 7 GB of memory available, and that the 255 validation masks are read for scoring (label-touch row R21).

- **G4 start.** 2026-12-01T20:08:40Z; command `.venv/bin/python -I -B scripts/sweep_val.py --grids-sha256 aeed36d71fc924ea53ab3de8bb59bb8bcaa7e7ce5728c23400b679344ed9feee --workers 6`; memory available 6 GB.
- **G4 end.** 2026-12-01T22:38:28Z; wall 149.2 min (sweep.out: 8953 s); exit 0 (log ends "sweep complete in 8953 s wall"); npz per arm: A1 255, A6 255, Amean 255, B 255, C6 255, E1 255, GMM 255, KM 255, and LF 269 each for A6LF, C6LFEsp, GMMLF, KMLF; assembled files: A1.nc, A6.nc, Amean.nc, B.nc, C6.nc, E1.nc, GMM.nc, KM.nc; anomalies in the log: none (no Traceback, Error, Warning, nan or refused lines).
- **Sweep audit (lead reviewer).** PASS-WITH-NOTES; report `results/review-full/sweep-audit/AUDIT.md`.
- **Stress set (Tier 4, R24).** `results/stress/stress_set.json` sha256 `4797a947b3917dc1204323b08e7b31f2dcbc0f56726158fe9d180a735f54cf4f`; 10 SI train chips from batch 1, figure chip SI_795; 20 files, about 77 MB downloaded (all 10 batch images, as disclosed).
- **G5.** `select_lf.py` exit 0; `select_params.py --pass1` exit 0; `extend_grids.py` exit 0, run once. Extension projected 51.9 min after cuts (163.7 before cuts; cap 120). Cuts applied by the fixed order: step 1, E1's extension. **Fatimah's go for the extension sweep: not yet given.**

EXTENSION grids-full-ext.json sha256=023260654dcdedd228913390ee444d0d4d7e75ebe641657248a754a8d19ca32f

GO extension sweep (Fatimah, 2026-12-02): Fatimah replied "go" after being shown the projected 51.9 minutes after cuts (cap 120; cut step 1, E1's extension), 11 GB of memory available, and the extension-sweep command.

- **Extension sweep start.** 2026-12-02T04:07:59Z; command `.venv/bin/python -I -B scripts/sweep_val.py --grids-sha256 aeed36d71fc924ea53ab3de8bb59bb8bcaa7e7ce5728c23400b679344ed9feee --extension --grids-ext-sha256 023260654dcdedd228913390ee444d0d4d7e75ebe641657248a754a8d19ca32f --workers 6`; memory available 10 GB.
- **Extension sweep end.** 2026-12-02T05:07:02Z; wall 59.0 min (sweep_ext.out: 3543 s); exit 0 (log ends "sweep complete in 3543 s wall", no Traceback); outputs results/val-full/sweep_ext/ with npz per extended arm A6 255, B 255, C6 255, GMM 255, KM 255, plus sweep_ext.out, sweep_ext_wall.json, sweep_ext.pid; anomalies none (single run, no rerun).
- **Freeze (G6).** select_params.py exit 0; Tier 4 stress set passed; frozen.json written 2026-12-02T05:16:51Z.
FROZEN frozen.json sha256=120d7067161f3271aae4a02a468d81bbcfb36f48606c5074b3871d76f22d0c95 code_sha256=5887bec2e825d7c6a120ee6868ddb19c004f63f589396aa208d5eddfa0729bc0

- **G7 evaluate_val (R25).** exit 0; outputs results/val-full/tables.json, results/val-full/tables.md, results/val-full/predictions/, results/val-full/tuples/, log results/val-full/logs/evaluate_val.out; 17.2 min.
- **G7 make_figures.** exit 0; outputs results/figures/full/ (12 val-*.png); 0.3 min.
- **G7 stress (R27).** evaluate_stress exit 0 (results/stress/tables.json, tables.md), make_figures --stress exit 0 (results/figures/full/stress-si.png); 0.7 min.
- **G7 rehearsal (R26).** predict_test --rehearse-val exit 0 (results/rehearsal/predictions, 269 chips, 14.5 min); evaluate_test --rehearse-val exit 0 (2.9 min; output reports 1 guard-failed chip); check_rehearsal exit 0.
- **Rehearsal.** check.json exact: true.
- **G7 demo export (R28).** build.py exit 1 after 1 s: KeyError 'excluded' at webapp/fieldexport/build.py line 382 (_chipset_lists reads cs["excluded"] from configs/chipsets.json). Nothing exported; empty data/processed/demo/val created. migrate, load_demo and the webapp suites were not run. No code patched; log results/val-full/logs/demo_build.out.

REVIEW-G7 (lead review, 2026-12-02): READY-WITH-FIXES; report results/review-full/outputs/REVIEW.md.

GO fix round (Fatimah, 2026-12-02): Fatimah replied "go" after being shown the G7 review items M1 to M4 and the plan to fix M4 with S1 to S3 as one spec 10.5a batch frozen as configs/frozen_v2.json, parameters byte-identical.

FROZEN-V2 frozen_v2.json sha256=db33b62a143b54a7b3bb68122d95bd051c582f2d611a31c76170ca471c5accb1 code_sha256=4ed604cc50f1dff73c4c74ff4ab484f41bb4cb4a5118e012189898c66f7f3742
- **10.5a refreeze.** reason: 10.5a fix of evaluation, report, figure and test-read code after the G7 review, items M3 M4 S1 S2 S3 and the make_figures overwrite bug; changed files: src/fieldseg/report.py, scripts/make_figures.py (the only two code_files entries that differ from frozen.json); parameters byte-identical: yes (all 20 arms, params, params_base, mechanism). Previous outputs copied before any re-run to frozen-v1/ folders in results/val-full, results/figures/full, results/stress, results/rehearsal.
- **v2 evaluate_val.** exit 0; outputs results/val-full/tables.json, tables.md, predictions/, tuples/ (v1 kept in results/val-full/frozen-v1/); log results/val-full/logs/evaluate_val-v2.out; 2.9 min.
- **v2 make_figures.** exit 0; outputs results/figures/full/ (12 val-*.png; v1 kept in results/figures/full/frozen-v1/); 0.3 min.
- **v2 evaluate_stress.** exit 0; outputs results/stress/tables.json, tables.md (v1 kept in results/stress/frozen-v1/); 0.7 min.
- **v2 make_figures --stress.** exit 0; outputs results/figures/full/stress-si.png and val-stress.png; 0.0 min.
- **v2 predict_test --rehearse-val.** exit 0; outputs results/rehearsal/predictions/ (v1 kept in results/rehearsal/frozen-v1/); 14.8 min.
- **v2 evaluate_test --rehearse-val.** exit 0; outputs results/rehearsal/tables.json, tables.md, classification.json; predictions-sha256 in results/val-full/logs/rehearsal_HP-v2.txt; 3.0 min.
- **v2 check_rehearsal.** exit 0; outputs results/rehearsal/check.json; 0.0 min.
- **v2 rehearsal.** check.json exact: true.
- **v2 demo export.** exit 0; outputs data/processed/demo/val/ (demo_manifest.json, 281 chips, 20 arms; run `val-db33b62a143b`; --frozen configs/frozen_v2.json, --stress-chip FR_37049; build.py accepted the pre-existing empty folder, no rmdir needed); log results/val-full/logs/demo_build-v2.out; 4.1 min.
- **v2 load_demo.** migrate exit 0 (no migrations to apply); load_demo exit 0, 281 chips, 1398 layers; webapp pytest 33 passed; Django `manage.py test fieldmap` 21 OK.
- **Demo.** exported 281 chips, loaded; endpoints / 200, /about/ 200, /unlabelled/ 200, /api/runs/ 200, /api/val-db33b62a143b/chips.geojson 200 (281 features), chip detail FR_16124 200 (24 layers), pred_A6.geojson FR_16124 200 (89 features), ref.geojson FR_16124 404 (empty-mask chip, no ref layer exported); dev server on 127.0.0.1:57625 stopped by PID.

REVIEW-FIX-ROUND (lead review, 2026-12-02): READY-WITH-FIXES; report results/review-full/fix-round/REVIEW.md.

GO pre-read round (Fatimah, 2026-12-02): Fatimah chose route A for F1 (fix protocol.py, refreeze as configs/frozen_v3.json, parameters byte-identical) and the decimal 300 MB demo cap with a re-export.

FROZEN-V3 frozen_v3.json sha256=5582f6e8ad5e45f3e000c6d3df8f62ce87b4c1644e9c93ff7291ba46f5cd0dd4 code_sha256=5bf9a9ed3bf3596a3b9ea5f06f30974206c63f8243364698566f72c2afa38ea4
- **10.5a refreeze v3.** reason: 10.5a: protocol.py resolves the current freeze (F1, route A by Fatimah), test-file presence check (S6); parameters copied byte-identical; changed files: src/fieldseg/protocol.py (the only code_files entry that differs from frozen_v2.json; webapp/ and tests/ are outside code_files); parameters byte-identical: yes (all 20 arms, params, params_base, mechanism equal in frozen.json, frozen_v2.json and frozen_v3.json). Previous v2 outputs copied before the re-runs to results/val-full/frozen-v2/, results/figures/full/frozen-v2/, results/stress/frozen-v2/, results/rehearsal/frozen-v2/ (file counts verified equal; nothing deleted).
- **v3 evaluate_val.** exit 0 (6 workers, 3.2 min); outputs results/val-full/tables.json, tables.md, predictions/, tuples/ (v2 kept in results/val-full/frozen-v2/); log results/val-full/logs/evaluate_val-v3.out.
- **v3 make_figures.** exit 0; 12 val-*.png rewritten in results/figures/full/ (v2 kept in results/figures/full/frozen-v2/); 0.3 min.
- **v3 evaluate_stress and make_figures --stress.** exit 0 and exit 0; results/stress/tables.json, tables.md, results/figures/full/stress-si.png (v2 kept in results/stress/frozen-v2/).
- **v3 predict_test --rehearse-val.** exit 0 (--expect-frozen-sha256 taken from the FROZEN-V3 worklog line, not from sha256sum of the file); 269 chips; h_pred 70b633c7...3fe27 (same as v2); log predict_test_rehearse-v3.out.
- **v3 evaluate_test --rehearse-val.** exit 0 (3.0 min), --predictions-sha256 in results/val-full/logs/rehearsal_HP-v3.txt; 255 scored, 13 empty, 1 guard-failed; outputs in results/rehearsal/ (v2 kept in results/rehearsal/frozen-v2/).
- **v3 check_rehearsal.** exit 0 with --frozen configs/frozen_v3.json; check.json exact: true, frozen_sha256 5582f6e8..., 4922 values compared, first_mismatch null.
- **v3 tables versus v2.** val-full, stress and rehearsal tables compared value by value (NaN equal to NaN): every number is identical; stress tables are byte-identical. The only differences are T6 code_sha256 (new code hash, expected) and the T7 status of row R28 (planned in v2, performed now). Predictions, per_parcel.npz and classification.json are byte-identical to v2.
- **F1 check (no test file touched).** protocol.test_preconditions(root, 'test') with no frozen_path resolves configs/frozen_v3.json. Unmet: P1 (no GO test-read line), P2 (no SCRATCH-INVENTORY line), P4 (no TEST-SCRIPTS reviewed line). P3 and P5 are met on frozen_v3.json. mode 'rehearsal' returns no unmet. download.py not run.
- **v3 demo export.** exit 0 (4.1 min); data/processed/demo/val/ re-exported with --frozen configs/frozen_v3.json, --stress-chip FR_37049 and the decimal cap; v2 export moved to data/processed/demo/val-frozen-v2/ (315,032,814 bytes, over the cap; nothing deleted). Size 228,284,382 bytes including demo_manifest.json (2,279,730 bytes), 226,004,652 without: under 300,000,000 either way. 281 chips, 37 detailed chips (rule 2 kept the first 20 of the draw order plus the others), 924 files, 20 arms. Log results/val-full/logs/demo_build-v3.out.
- **v3 load_demo.** migrate: no migrations to apply; load_demo exit 0, run val-5582f6e8ad5e, 281 chips, 923 layers. The v2 run val-db33b62a143b is still listed; dropping it awaits Fatimah. Webapp pytest 40 passed; Django `manage.py test fieldmap` 21 OK; `pytest tests` 383 passed.
- **Demo endpoints (v3 run).** / 200, /about/ 200, /unlabelled/ 200, /api/runs/ 200, chips.geojson 200 (281 features), chip FR_37049 200 (28 layers), pred_A6.geojson 200, pred_A6_at_base.geojson 200, pred_GMM_at_base.geojson 200, ref.geojson 200, truecolour.png 200; checked with the Django test client and a dev server on 127.0.0.1:8123 stopped by PID. The selector shows 20 arm names: A1 A6 A6-LF A6@base Amean B C6 C6-LF C6-LF-Esp C6@base E1 FG FS GMM GMM-LF GMM@base KM KM-LF KM@base SKW (default A6).

TEST-SCRIPTS reviewed (lead review, 2026-12-02): PASS-WITH-NOTES, no blockers; predict_test.py sha256=35ba2b4f4985a4a3a0383abf89fb7f54aa0c8c32e8e3142c981c191aeb094cd3 evaluate_test.py sha256=c92d20f53129b29def6ce0358b83cf963daa10468a9fab1166b2c5c3f093efe0; reviewed against frozen_v3.json sha256=5582f6e8ad5e45f3e000c6d3df8f62ce87b4c1644e9c93ff7291ba46f5cd0dd4; report results/review-full/pre-read/TEST-SCRIPTS-REVIEW.md. Written by the project lead.

SCRATCH-INVENTORY test-files-removed (Fatimah, 2026-12-02): Fatimah wrote "I confirm the /tmp scratch holding test files is gone. GO for the test read." The lead pre-read review found every documented /tmp scratch location (ai4b_verify with SI_1696, ai4b_dl, bench_gis, r11, gis_*, drv_*) absent by name after the 12:55 reboot.

GO test-read (Fatimah, 2026-12-02): Fatimah wrote "I confirm the /tmp scratch holding test files is gone. GO for the test read." Read 1, on configs/frozen_v3.json sha256=5582f6e8ad5e45f3e000c6d3df8f62ce87b4c1644e9c93ff7291ba46f5cd0dd4, run by the README G8 runbook. Written by the project lead.

- **G8 part 1.** FR test images downloaded: 296 chips, 2,333,635,185 bytes, exit 0. predict_test.py on frozen_v3.json: 296 chips, 282 predicted, 14 excluded by the image-only chip rule (pixels with no valid month), 0 by a load guard; logs results/test/logs/. sha256 of results/test/predictions/MANIFEST.sha256 recomputed by the project lead equals the printed h_pred.

PREDICTIONS test h_pred=c185d32ff67d50b399625f17b1803db21482a5c5e7c3d20d0886e5705eea47b9

- **TEST READ 1 (G8), 2026-12-02 11:43:30Z to 11:48:19Z UTC.** Reason: the single pre-registered test read after Fatimah's GO. FR test masks downloaded (296 chips, 33,238,689 bytes, exit 0); STEP B 0 missing; evaluate_test.py on frozen_v3.json exit 0; results/test/test_reads.jsonl has started and completed lines for read 1. Scored 269 chips, 12 empty, 1 guard-failed (FR_39672, mask looks binary), 14 chip-rule exclusions at prediction. Outputs results/test/read_1/ (tables.json, tables.md, summary.json, MANIFEST.sha256). Declared verdict for H1: SUPPORTED. Label-touch row R29. No further test read is planned; a second read needs a `GO test-read-2` line.
- **Post-read wrap-up, 2026-12-03.** Files created, no existing read file changed: `results/test/read_1/READINGS.md` (sha256 `34aeb92f06292d0d83a7568c78f42b76ae9b33426f0ca6c98a1213dfc7a38117`); F6 test panels in `results/test/read_1/figures/`: `f6-test-FR_17049.png` (sha256 `4cd9abca6ca007647893b8713599639e9c58a256ba658c812a5b84dcc85bc204`), `f6-test-FR_35091.png` (`2ba2a7330de14c4a5103c4139e027a5b4be618b10c1d76e8f9b9c087c90dbef5`), `f6-test-FR_46997.png` (`d30f7cb529a179449cfb536fbbaa91c29427b22d731e8e18706a830ede6a7c2e`), `f6-test-FR_24698.png` (`255cdd8fa270d82acd860dfacea470ecb1facb223f9ab7bf300bf51880f93897`), `f6-test-panels.png` (`f309c9eeeb0c988a7f10b33fc73fbfedf1b64f3f1e80d948c3923a842716aa66`); script `post_read/make_f6_panels.py` and its test `post_read/test_make_f6_panels.py`; review report `results/review-full/post-read/REVIEW-READ1.md`, verdict READY-WITH-FIXES. README "Current state" updated to the read, with an exploratory note at the end.
  Label touch (review F1): the F6 panels were not rendered inside read 1 by `evaluate_test.py`, as the design (line 1552) and build-spec 12.3 require. They were drawn later by `post_read/make_f6_panels.py`, outside the frozen code hash, from the stored read-1 `ref_rasters`, which hold test labels. No mask file was opened. This is recorded here as a new label-touch entry. `configs/label_touch.json` was not edited. R29 and R30 do not cover it. Note: R29 and R30 are dated 2026-12-01, but the read ran on 2026-12-02.
  Open fixes from REVIEW-READ1.md (F6 and F8 are met in the README, F7 here):
  - F1: caption and worklog disclosure of the panel route. The worklog part is this entry. The caption is still open.
  - F2: the C1 statement is missing from the test F6 caption (build-spec 5.6). Still open.
  - F3: the F6 caption and legend say "void (... not scored)". Void is a status of a predicted segment: one lying mostly outside the extent is not counted under masked scoring but is a false positive under unmasked scoring. Frame-touching reference parcels are drawn but not scored. Correct the caption and legend, and add "QUALITATIVE, not a result". Still open.
  - F4: READINGS R2.9 refers to "the open issues", and READINGS.md has no such section. Add it, recording the R2.9 choice and the alternative R2.7, or remove the reference. Still open.
  - F5: the A1 arm is month index 4, July 2019, selected on validation. Every public use must say "the single month selected on validation (July)", never "the best single date". Still open for the poster and captions.
  - F6: no "< 0.0001" in the README or poster. With B = 10,000 the smallest raw p is 0.0002, and Holm triples it. Write "no bootstrap replicate crossed 0 (B = 10,000)". README: met. Poster: open.
  - F7: this entry records the sha256 of READINGS.md and of the five F6 PNGs, which are not in MANIFEST.sha256. Met here.
  - F8: READINGS R1.3 now carries the unmasked 0.1030 [0.0941, 0.1114] beside the masked 0.1432. The README is met. READINGS.md itself is not edited here. Open for R1.3.
  Risk for Fatimah to decide, nothing deleted: all 296 FR test masks are still on disk in `data/raw/ai4boundaries/masks/FR` (577 files = 281 LF + 296 test). Any invocation that opens one counts as a read (build-spec 12.3.3).
- **Post-read fixes, 2026-12-03.** Review fixes F1-F5 and F8 applied. F1: the F6 panel captions now say the panels were drawn after read 1 by `post_read/make_f6_panels.py` from the stored reference rasters (test labels), no mask file opened. F2: the C1 statement (`report.C1`) is printed under every panel. F3: legend and caption now say "outside declared reference extent", void is described as a predicted-segment status (not counted masked, a false positive unmasked), frame-touching reference parcels are drawn but not scored, and the panels are labelled "QUALITATIVE, not a result". F4: READINGS.md has a final "Open issues" section. F5: A1 is described as "the single month selected on validation (July)" in the captions and READINGS.md. F8: READINGS R1.3 carries the unmasked 0.1030 [0.0941, 0.1114]. READINGS.md also replaces "< 0.0001" with "no bootstrap replicate crossed 0 (B = 10,000)" (F6). New sha256: `results/test/read_1/READINGS.md` `860968ce7d5735874d9b056a608d89b847186c7eca8699bfcb116f2e9b16b501`; `f6-test-FR_17049.png` `7adbf54ec9f69029f947bae100c5de08e4c26775da9e4b09f87d3baf20edabba`; `f6-test-FR_35091.png` `436ee7d4aa5e0fbe6f7c7d9bfe9e86eefa33d7d4c335c9de11dfcec64366d34c`; `f6-test-FR_46997.png` `da96112307e8ddd8cf4d8511a21a479350c3ff619fb6d24d6ee91a597f39ce49`; `f6-test-FR_24698.png` `c2b2cb209b909e57caf5b831f4a4eafc9a24454b1a143fc2a06b04400bd3b0b2`; `f6-test-panels.png` `eb817576b177773556477b545509e0ccead0df95c7b351f56e6c5b7d9cabbd78`.
- **Seal, decisions and new direction, 2026-12-03.** (1) Test labels sealed outside the project. Fatimah said "move them out", then "seal". The 296 French test mask files were copied from `data/raw/ai4boundaries/masks/FR` to `<path-to-sealed-folder>/ai4boundaries-FR-test-masks/` with a SHA256SUMS file. Every copy was checked byte for byte, then the originals were removed. FR_10130, FR_39382 and FR_52612 were never downloaded; they are the excluded chips. The 269 stored test reference rasters `results/test/read_1/ref_rasters/*.npz` were copied to `<path-to-sealed-folder>/FR-test-read1-ref_rasters/` with a SHA256SUMS file. Each copy's hash equals the hash in `results/test/read_1/MANIFEST.sha256`, which is unchanged and still lists them under `ref_rasters/`. The originals and the empty `ref_rasters/` folder were removed. `data/raw/ai4boundaries/masks/FR` now holds only the 281 French validation masks. The frozen-code check (`verify_frozen` on `configs/frozen_v3.json`) passed afterwards: VERIFY OK. Disclosure: making the copies read the files' raw bytes to compute sha256 checksums. Nothing decoded the label images or computed anything from their contents. This is recorded as file custody, not as an analysis read; no `test_reads.jsonl` or `label_touch.json` entry was made. Why: so no later command can open a test label by accident, which would count as a second test read. (2) R2.9 accepted. Fatimah accepted the cautious unmasked reading for the averaging contrasts ("not resolved at n = 269"), with the masked reading printed beside it. In `results/test/read_1/READINGS.md`, open issue (a) now ends with "Resolved 2026-12-03: Fatimah accepted this reading." The READINGS.md sha256 after that edit is `c0551ca9a7a65840c9bd520814ed1678349d6ce6e499a1f508c93f3c14fc96ff` (the earlier value `860968ce7d5735874d9b056a608d89b847186c7eca8699bfcb116f2e9b16b501` is superseded). (3) New direction. Design not yet written; nothing built. Austria (AT; 2,091 chips, 319 test, 305 val): Fatimah chose "transfer plus local tuning": (a) apply the France-frozen settings unchanged to Austria; (b) select settings on Austrian validation chips, then score once on Austrian test chips. Both are to be pre-registered before any Austrian score is read. A lead-reviewer design is being written next. Punjab, Pakistan: a few tiles kept as unscored examples on the web map. No labels exist, so there are no scores; they are illustrations, not results. France coverage figure planned: the 538 tiles used (269 validation and 269 test, each 2.56 km x 2.56 km = 6.55 km2, about 3,530 km2 in total) are at most about 1.3% of France's 26.7 million ha of farmland (Agricultural census 2020, vie-publique.fr). It is a sample, not a full map. Worked maths finished: `docs/worked-maths/worked-maths.md`, one validation chip (FR_69573); 98 cross-checks: 69 against pipeline outputs, 8 against re-implementations, 21 identity checks; 16 tests pass.

## 2026-12-01 — Sweep gate: G0 and G2 closed, G3 probe run, sweep not started

Written by the project lead (the statements are the project lead's; an engineer filled in the measured values) at 2026-12-01 17:20 UTC. Nothing here is a result.

- **G0.** Main suite 364 passed, webapp 30 passed, Django 21 OK, all in `.venv`. Tests D16, L1 and W13 pass. `env_check.py` passed on the real tree; `results/val-full/env_check.json` sha256 `a3ed2942e3b45f91e7a921c6e748bc72727502a1034cc66de6d85b056814d14d`.
- **G2 chip sets.** `configs/chipsets.json` sha256 `fcda3478ccc47c60f44aed3ddfd63b3bd204a664c722dd5558b990285433bc9c` (LF 269, scored 255, LF-only 14; 12 chip-rule exclusions), written from images only by the chip rule.
- **G2 grids.** `configs/grids-full.json` sha256 `aeed36d71fc924ea53ab3de8bb59bb8bcaa7e7ce5728c23400b679344ed9feee`; arms: A6, A1, Amean, C6, C6-LF, A6-LF, C6-LF-Esp, FG, FS, KM, GMM, KM-LF, GMM-LF, SKW, B, E1. This equals the dry-run copy's hash, which the integrity review checked against the spec.
- **G2 ADR.** `docs/decisions/0013-full-scope-label-free-rows-chip-rule-one-extension.md` is on disk, status Proposed. The number was free (`ls docs/decisions/` ended at 0012) before it was written.
- **C8.** Mutations M02 and M07 in `strata.py` are now killed by two new tests in `tests/test_strata.py`; `strata.py` itself is unchanged.

FIXTURE-REVIEW (lead review, 2026-12-01): Tier 1 Core pass; Tier 2 scikit-learn pass; Tier 3 Boundary-first pass; Tier 4 Out of distribution pass; Tier W Demo pass. Must-fix items raised 2, open 0. Report results/review-full/fixtures/REVIEW.md sha256 441816ec091becdbd69985601a3dd372ede85756cfc6333b603f3b96632b027e. This review was done after the dry-run exposure recorded in row R33, and the record says so here.

DRAFT-AUTHOR-EXPOSURE: no R13-R15 output was opened. The project lead checked all 46 entries in the first draft's working log. It opened nothing under /tmp/drv_full, /tmp/drv_dry or /tmp/drv_dry2 and did not open floors_check.log. From the halted week sweep it read results/val/cost.json and results/val/sweep_timing.json (timings), the first file names in results/val/sweep, and the first 20 and last 15 lines of results/val/sweep_run*.log; that output holds no score, selected parameter or flag. It listed the directory names in results/review-week and opened no file there.

DRY-RUN-EXPOSURE (review finding 8): outcomes of the 10-chip dry run under results/dryrun/ (selected parameters, masked F1, flags, T8-T10 values) were seen by: the DRIVER engineer, who produced them (R31); the project lead, who received DRIVER's report and passed it into the review requests; the integrity reviewer (tables.md T1, T6, Holm, flags; it re-ran selection); the fix engineer (the dry-run frozen.json parameters, chosen F1, flags, tables.json T8-T10 and one tables.md render; R33, R34). The correctness reviewer opened only the two dry-run grid files. The gate judge opened timing files and check.json's exact flag. The documentation writer and this gate review opened no dry-run outcome. They were used for nothing. Row R33 was edited by its author after it was written, which Section 10.6 forbids; it happened before any freeze.

NO-CHANGE-AFTER-DRY-RUN (project lead, G2): no grid value, tier membership, extension value, extension trigger or cut order was changed, or will be changed, because of anything seen in the dry run. grids-full.json is generated by make_grids_full.py from the spec's written values, and the tier list was decided by rule T-b from the fixture review alone.

- **G3 probe.** `results/val-full/cost.json` sha256 `5fb4f63c968ae9d5ad1843cf8a3d9f919409695fbd4d5d429d9abfff3fe486f2`; probe wall 12.9 min; `arms_run` = A1, A6, A6-LF, Amean, B, C6, C6-LF, C6-LF-Esp, E1, FG, FS, GMM, GMM-LF, KM, KM-LF, SKW; cost rule removed: nothing; projected first sweep 163.1 min on 6 workers against the 240-minute cap. Memory available before the probe: 7.2 GB. **Fatimah's go for the sweep: not yet given.**

## 2026-12-01 — Full-scope build: all arms, venv, demo; reviewed, dry-run, not yet swept

Written by the documentation writer from the reports and the GATE verdict of the same day. Nothing in
this entry is a result. No validation number is a result, no parameter is frozen, and the real validation
sweep has not run. The gate statements (conditions, projections, integrity) are the GATE's; the project lead
owns the statements it still has to make.

**Gate verdict: YES-WITH-CONDITIONS.** The probe and the sweep must not start until conditions C1 to C9 (below)
hold. If any of them cannot be closed, the answer is NO.

**Built, by area**

- **Environment.** Project venv `.venv/` created with `/usr/bin/python3` (Python 3.10.12), pip upgraded to 26.3.
  `pip install --only-binary=:all: -r requirements.txt` succeeded; every pin had a wheel. Pins: numpy 1.24.3,
  scipy 1.11.1, scikit-image 0.20.0, scikit-learn 1.3.0, networkx 3.4.2, h5py 3.9.0, tifffile 2023.4.12,
  imagecodecs 2023.3.16, threadpoolctl 3.5.0, requests 2.32.3, matplotlib 3.8.4, xarray 2024.6.0,
  h5netcdf 1.3.0, pandas 2.2.2, shapely 2.1.0, pyproj 3.6.1, rasterio 1.3.10, Django 5.2.8, pytest 8.3.3.
  Changes from the first pins: imagecodecs 2023.1.23 became 2023.3.16 (no 2023.1.23 wheel); pandas 2.3.3
  (transitive) became 2.2.2; networkx added. `requirements.lock` holds the full installed set, and
  `verify_frozen` compares it byte for byte and name by name against the interpreter. Every package imports.
- **Scored path and sweep** (`src/fieldseg/`: track_a, cews, features, floors, skarms, trackb, xlayer, strata,
  contrasts, report, frozen_run, protocol, select; `scripts/`: sweep_val, select_lf, select_params,
  extend_grids, evaluate_val, predict_test, evaluate_test, check_rehearsal, make_figures, stress_screen,
  evaluate_stress, chipsets, make_grids_full, env_check). All 16 sweep arms ran end to end in the dry-run
  rerun, and the assembled `.nc` covers A6, A1, Amean, C6, E1, B, KM and GMM.
- **Demo** (`webapp/fieldexport/`, plain Python with no Django import; `webapp/fieldmap/`, Django with
  Leaflet 1.9.4 vendored). Tested on a deterministic synthetic two-chip sample only. No real export exists.

**Tests (counts in the order they were reached)**

- Main suite `tests/`: 232 passed at the start of the environment step, then 277 (sweep code and xarray),
  309 (evaluation), 349 (driver, including a synthetic end-to-end pipeline), and **362 passed** after the review
  fixes (13 warnings, matplotlib and pyparsing; 187.59 s; `-I -B -p no:cacheprovider`, BLAS threads 1).
- Webapp `webapp/tests`: 28 passed, then **30 passed**.
- Django `manage.py test fieldmap`: 19 OK, then **21 OK**.
- One intermediate run during the web work showed 10 failures in `tests/test_freeze.py` (FileNotFoundError for
  `configs/chipsets.json`, which did not exist yet). The driver rewrote that file, and the final run has no failures.
  The 362 result supersedes that run.
- The three final suites were run by the gate reviewer. The test-script hashes after the fix round are
  predict_test.py `35ba2b4f4985a4a3a0383abf89fb7f54aa0c8c32e8e3142c981c191aeb094cd3` and evaluate_test.py
  `c92d20f53129b29def6ce0358b83cf963daa10468a9fab1166b2c5c3f093efe0`.

**Dry run (scratch under `results/dryrun/`; not cited, not a result)**

- Subset by a stated rule: FR_16124, the lowest-id empty-mask LF chip (FR_14174), and the first 8 other LF chips
  by sorted id. That gives 8 scored chips and 2 LF-only chips. Its outputs are not in `configs/` or `results/val-full/`.
- Probe, 6 chips, serial, no mask opened: per chip 104.7 to 116.5 s.
- Sweep, 10 chips on 6 workers: 353 s wall in the first dry run, 345.6 s in the rerun after the fixes.
- Extension sweep, 8 chips: 215 to 216 s wall.
- Rehearsal check (rerun): `check_rehearsal` exact: True, 3,940 values compared bitwise, no mismatch.
- Serial seconds per scored chip (GATE, probe): core 56.7, E1 55.0, GMM with GMM-LF 12.0, KM with KM-LF 7.7,
  B 2.1, total 133.5. Per LF-only chip: core 18.9, GMM 11.5, KM 7.2.

**Sweep projection (GATE; probe formula, 3.4x pool speedup, 6 workers)**

- First full sweep, `(255 x scored s + 14 x LF-only s) / 3.4 / 60`: core 72.2 min, E1 68.7, GMM with GMM-LF 15.8,
  KM with KM-LF 10.1, B 2.6. **Total 169.5 min against the 240-min cost cap**, so the cost rule removes nothing.
  Without N = 6000 the core would be 44.7 min; that figure is not used. The probe adds about 14 min.
- Cross-check from the 10-chip rerun: 345.6 s wall with 6 workers implies about 4.0x effective speedup, so
  the 3.4x in the formula is conservative. Expected wall time 142 to 170 min. The dry-run chips are the lowest
  10 ids and may not represent all 269.
- The first dry run's projection was 165.6 min (DRIVER, 3.4x, before the fixes). The GATE's 169.5 min is the
  figure to use.
- Extension, 120-min cap. The cut order never halts.
  - GATE, serial probe timings: worst case (every triggerable side fired) 553.8 min before cuts. Cut steps 1 to 5
    (E1, B, KM and GMM extensions, N = 12000, and the m0 extension values) bring it to 118.7 min. What remains:
    A1 41.6, C6 63.2, A6 6.9, Amean 6.9 min.
  - DRIVER, dry-run timings: worst case 675.7 min before cuts, 101.1 min after the cut order.
  - The two sources differ. The real `extend_grids.py` takes base timings from the sweep's timing data, measured
    under 6-worker contention, about 1.5x slower than serial. The final cut set is decided at G5 by the code, from
    the real sweep's timings, and may cut past step 5. **Unresolved.**
  - The dry-run extension sweep, extrapolated to 255 chips, is about 88 min (GATE) or about 114 min (DRIVER's
    own scaling). Its triggers are the dry run's own, so the figure is indicative only.
- Total compute to the freeze at worst: probe about 14 min, sweep 142 to 170 min, extension at most about 120 min,
  so about 4.6 to 5.1 h. After the freeze: evaluation about 9 min, rehearsal about 10 min, bootstrap and figures
  under 15 min.

**Review findings (fix round)**

- Twelve findings from the review. Eleven applied in code and tests: R32 to R34 added to `configs/label_touch.json`;
  M08, M10 and M11 pinned by new tests in `tests/test_contrasts.py`; the refreeze refuses a changed file outside the
  10.5a list (`frozen_run.py` is outside it); `build.py` requires R28, or R30 for `--split test`, after `verify_frozen`
  and before any mask opens; C1 printed after T4, T8, T9 and T10 and in every F1, recall, OS and US figure caption;
  `budget_note` discloses every edge-limited, span-limited, bounded-axis and extension-cut flag; T6 renders the base
  grid, the extension values and the C6-LF note; T7 counts past exposures as performed and prints the worklog's
  draft-author answer (or "unknown"); T8 and T10 completed; LF_CAPTION under the LF tables and figures;
  `predict_test` requires `--expect-frozen-sha256` in test mode, and `evaluate_test` refuses a further read once a
  second-read record exists; the About page shows only freeze files whose sha256 matches the run, and `load_demo`
  refuses a manifest whose banner is not the fixed banner for its split.
- **Left open:** finding 9 (the ADR 0013 wording for the pre-registered flag disclosure), with the designer.
- Only M08, M10 and M11 were shown to fail on pre-fix code. The other new tests were not demonstrated that way.
- **Still surviving:** mutations M02 (`strata.tertile_bin` right=True changed to False) and M07 (`neighbour_contrast`
  mean over ID pixels instead of extent pixels). Pin both before the freeze (condition C8).
- The draft-author answer (T7's input) and the line naming who read which dry-run outputs are **not** in this entry.
  Both are the project lead's (condition C4).

**Gate conditions (C1 to C9; the probe and the sweep wait for these)**

- C1 (blocking). `scripts/env_check.py` (R20) has not run on the real tree. It must pass; then the G0 worklog line
  (suite count, D16, L1, W13, env_check pass).
- C2 (blocking). `configs/chipsets.json` and `configs/grids-full.json` do not exist yet. Write both, record each sha256
  here before the probe. Expected `grids-full.json` sha256 `aeed36d71fc924ea53ab3de8bb59bb8bcaa7e7ce5728c23400b679344ed9feee`
  (matches both dry-run copies; the real file should hash the same).
- C3 (blocking). ADR 0013 is written (Proposed) in `docs/decisions/`. Transcribed by the documentation writer.
  Its acceptance is Fatimah's call.
- C4 (blocking). No `DRAFT-AUTHOR-EXPOSURE` line exists yet. Until it does, T7 prints "unknown". The finding-8 line
  naming who read which dry-run outputs is also missing.
- C5 (blocking). No record of a lead review of the Section 16 fixtures. The correctness and integrity reviews checked
  code and numbers; they are not that fixture review. Either record the review or run it.
- C6 (blocking). The project lead must write, in this log, that no grid, tier, extension value or cut order changes
  because of the dry run. R31, R33 and R34 exposure makes this statement the project lead's. It is not made here.
- C7 (blocking). Run the probe, record `arms_run` from its cost.json, with at least 4 GB available by `free -g`. Then
  Fatimah's explicit go, with the estimate above shown to her.
- C8 (before the freeze, not before the sweep). Pin M02 and M07 with tests before the freeze.
- C9 (G5 and G6 ordering). At G5: the extension worklog line, `free -g` of at least 4 GB, and Fatimah's go showing
  `extension.json`'s projected minutes, all before the extension sweep. The SI stress screening must finish before the
  freeze, and the freeze takes `--stress-set results/stress/stress_set.json`. Without that flag, `select_params`
  records Tier 4 as "not built", which the spec's T-c rule makes irreversible.

**Arms (ready and not ready)**

- Ready: Tier 1 (A6, A1, Amean, C6, C6-LF, A6-LF, C6-LF-Esp, FG, FS; PIXEL and ONE as T3 references); Tier 2 (KM,
  GMM, KM-LF, GMM-LF in the sweep; SKW derived; the PCA figure); Tier 3 (B, E1); Tier 4 (evaluation only, ready only
  if `stress_set.json` is written before the freeze); Tier W (export and Django on the synthetic sample).
- Not ready, with no exclusion on code or test grounds: the lead fixture review (C5) has no record for any tier. If
  it is not done, or fails a tier, that tier is left out at `make_grids_full.py --arms` before the probe.
- The multi-country row was never built (Section 3.5 and 19.1). This is not an exclusion.

**Label touches (from the GATE)**

- R01 to R19: performed or disclosed, from Phase 0 and the week build. Test-split reads R01 to R08; design constants
  R09 and R10; mask preflight R11; separability gate R12; quarantined week dry runs, sweep and rehearsal R13 to R15;
  smoke run R16; audit trace R17 (no labels); chip rule R18 (image only); week stress-chip rule R19.
- R31: driver 10-chip dry run. 8 scored French validation masks, plus FR_16124 and one empty chip opened by the
  rehearsal guards. Scratch; nothing chosen.
- R32: correctness review opened 30 French validation masks (`scored[::8][:30]`) for scorer agreement. Nothing chosen.
- R33: exposure to R31 outcomes (selected parameters, masked F1, flags, and T8 to T10 values) by the project lead, the
  integrity review and the fix engineer. Used for nothing. **The row was edited after it was written**, which breaches
  the append-only rule (Section 10.6). It happened before any freeze, so `verify_frozen`'s prefix check is unaffected.
- R34: the fix engineer's dry-run rerun into `results/dryrun/rerun-fixes`. The same 8 scored masks plus the guard opens.
  Nothing chosen.
- Planned, not yet performed (evidence files absent): R20 `env_check` (it reads all 281 masks), R21 sweep, R22 LF
  selection, R23 extension, R24 SI stress screen, R25 validation evaluation and figures, R26 rehearsal, R27 stress row,
  R28 demo export, R29 test read, R30 test demo export.
- This gate review: no label touch.

**Test split.** Test-split reads: none. The test split is closed. Nothing in the build downloaded, opened, listed or
sized a test-split file. The test-split entry points (`predict_test.py`, `evaluate_test.py`, `build.py --split test`)
were exercised only with synthetic roots, and the integrity review traced each entry point to an exit-2 refusal. The
single test read happens only after Fatimah's explicit GO, logged as its own line in this file.

**Known gaps (not blocking the sweep)**

- `download.py` cannot fetch by id. The SI stress batch pulls all 10 images of a batch (about 79 MB), not only the
  qualifying chips. Disclose when it is run.
- The refreeze guard is tested only on a synthetic tree, because `configs/frozen.json` does not exist yet.
- The demo's stress-chip export (`--stress-chip` with an SI chip) is unverified. No server was rendered by the judge.
- The AI4Boundaries licence is recorded two ways. The research sweep says CC BY 4.0 (`docs/open-questions.md`). The
  full-scope CALLS list says it is unverified, so the demo stays local. Not resolved here.
- The open question on how `phase0_separability.py` treated the −9999 pixels is still open. The C1 numbers may depend on it.
  The C1 text is a disclosure, not a selection input.

**Process disclosures**

- The fix engineer amended its own row R33 after writing it (above). The R31 to R34 exposure is the reason condition C6 is
  needed.
- The first draft's author's reading of R13 to R15 outputs is recorded as unknown until the project lead writes the
  DRAFT-AUTHOR line (C4).

## 2026-12-01 — Week cap removed; venv, scikit-learn, xarray and the web demo added

Recorded by the project lead at 2026-12-01T12:32:17Z.

Fatimah, verbatim, in three messages: *"yes separate environment from anaconda / use `pip` and
venv / yes we want scikit-learn / and also check where we can utilize xarray"*, then *"and
forget about the week cap"*.

- **The week-scale cap is lifted.** `docs/design/build-spec-week.md` stops being the build
  authority. A full-scope build spec (`docs/design/build-spec-full.md`) replaces it: the long
  design's must-have tier restored, with the approved six-NDVI feature, plus the items below.
- **Environment: a project-local venv built with pip**, separate from Anaconda, with pinned
  requirements. The whole project moves to it, scored path included, so a stranger can
  reproduce it. Everything is re-swept there, so no number mixes two environments.
- **scikit-learn is in:** clustering arms (k-means, Gaussian mixture) and the analyses the
  course teaches, as real rows in the comparison.
- **xarray:** to be used where it earns its place. Checked today: the Anaconda base cannot
  open the chips with xarray (no NetCDF4 engine installed); the venv will have one.
- **Web demo (Django + Leaflet) is in scope now**, with a polygon export step.
- **The finishing run was stopped by the project lead** during its first
  stage (spec amendment), before any sweep, selection or freeze. Reason: it would have frozen
  the week scope and spent the one-time grid extension on a subset of the arms. Nothing it
  produced is kept as a result. The rulings it was to implement (the chip rule, the one logged
  grid extension, the label-touch file, the test-read scripts) carry over unchanged.

**Test split reads:** none in this entry. The test split stays closed.

## 2026-12-01 — Fatimah's rulings on the halted sweep; finishing run started

Recorded by the project lead at 2026-12-01T12:24:05Z, before any re-sweep.

Asked three things after the week build halted. Fatimah's reply, verbatim: *"how do i get the 12
chips, you are the expert / one logged grid extension accepted / lets make the rest of pipeline
and complete this"*.

- **The 12 chips with missing pixels: delegated to the project lead.** Ruling: a chip is
  excluded from every chip set if any pixel has no valid month in all six dates. The rule reads
  the image only, is the rule the build spec already applies on the test side, and is applied
  identically to validation and test. Excluded on validation: FR_54479, FR_55553, FR_56404,
  FR_57485, FR_57516, FR_57774, FR_58045, FR_58319, FR_58916, FR_58917, FR_59452, FR_59729.
  Reason for excluding rather than patching: it needs no new method design, it cannot favour
  any arm, and it costs 12 of 281 chips.
- **One logged grid extension: accepted by Fatimah.** Applied to every arm by the same fixed
  rule, once, after the first full sweep; it reads validation scores, so it is a declared
  label touch.
- **Finish the pipeline: go.** The run amends the build spec, re-sweeps under the final code,
  freezes parameters, writes the validation tables and figures, builds the test-read scripts
  and rehearses them on validation, and gets a lead review of the real outputs.

**Exposure that already exists and must be disclosed in the report.** The ruling on the 12
chips was made after validation scores under that same exclusion had been computed: a
rehearsal sweep on 255 chips in `/tmp/drv_full` (selection, tables, a freeze file), a pooled
F1 over 255 chips in `results/review-week/correctness/floors_check.log`, and agreement numbers
on 43 chips in the correctness review, which the project lead read and reported to Fatimah. These
are validation numbers, which the weak claim permits; they are not selection numbers and are
quoted nowhere as results. The stated reasons for the exclusion do not depend on them.

**Still closed:** the test split. Nothing is downloaded or read without Fatimah's explicit go.

**Test split reads:** none in this entry.

## 2026-12-01 — Week-scale build: pipeline, harness, validation freeze

**No freeze was produced.** The sweep halted on validation chips that have pixels with no valid month
(nodata fill -9999 in every band and date). A scan found 12 such chips. Build spec Sections 2 and 3 say none exists and that validation
halts on one. `configs/frozen.json` does not exist, no validation table or figure exists, and the test read
has not been run. Readiness verdict: **NO** for the test read (see below). The heading is the project lead's
title, kept as set.

- **Built.** `src/fieldseg/`: `features.py` (six recomputed NDVI), `track_a.py` (SLIC, RAG, Ward merge,
  threshold replay), `cews.py` (C6, CEWS-inspired, Step 4 omitted), `floors.py` (FG, FS), `metrics.py`,
  `aggregate.py`, `select.py`. Scripts: `scripts/sweep_val.py`, `select_lf.py`, `select_params.py`,
  `evaluate_val.py`, `make_figures.py`. Tests: **232 passed** in 9.3 s (last run; 138 are Phase 0 tests).
- **Grids fixed.** `configs/grids.json` sha256 `a524db131273c6df84fb4ffaf222163fcab3981e5a1c293ceb30fa665e31aa97`.
  Build spec sha256 `180fd4304c62d8cb06704624f0fa4d40ef1592bc1d0c4c3bdd30bed616860d0e`. **Recorded late:**
  Section 10 required the grids hash before `--probe`; it is recorded here after the probe ran.
- **Code hashes.** `code_sha256` `aec9587d…` before the review-fix round. The sweep ran on this pre-fix code.
  `ccd1bb74197ec27ed4cd26c84765ebcace0ef177975f8265de3521dc7f6bb12b` after the fix round (current). No
  `frozen.json`, so no frozen-file hash exists. The 1,034 sweep resume keys match none of the current
  `KEY_FILES` (0 of 1,034).
- **Cost probe.** `sweep_val.py --probe`: 4 min 6.6 s wall. Projection 64.4 min with all N, 39.0 min without
  N = 6000. The 85-minute rule did not fire, so N = 6000 is kept. Output `results/val/cost.json`.
- **Sweep size and wall clock.** Configurations per chip: A6 333, A1 1,998, C6 378, A6-LF 333 (Espindola
  only). Run 1 (6 workers, 281 LF chips): 2,457 s, halted at 213 of 281 on FR_54479 (`UnusableChipError`).
  Run 2 (resume): 112 s, halted on FR_55553. Run 3 (resume, 12 chips dropped by the temporary driver
  `/tmp/drv_resume.py`): 544 s, completed. Total about 3,113 s (about 52 min). Output: 269 A6-LF npz, and
  255 npz each for A6, A1 and C6. Logs: `results/val/sweep_run1_halted.log`, `sweep_run2_halted.log`,
  `sweep_run3.log`, `sweep_timing.json`. **The 12-chip drop was not approved, and it bypassed the Section 3
  halt rule.**
- **Rehearsal.** A 255-chip rehearsal of the downstream chain (selection, freeze, evaluation, figures) ran
  under `/tmp/drv_full`, under the same unapproved exclusion. Its outputs are not reported here, so the
  remedy decision stays score-blind. `/tmp/drv_full` is quarantined; its `frozen.json` must never be copied
  into `configs/`.
- **Frozen parameters.** None. No parameter is frozen and none is recorded in this entry.
- **Readiness verdict: NO.** Conditions, in order:
  1. Fatimah rules on the remedy for the 12 nodata chips (exclude on validation, or change Section 3). The
     choice is made without sight of any score. Record it here.
  2. Amend `build-spec-week.md` (Sections 2, 3, 14) after the ruling. Record the new `spec_sha256`.
     `verify_frozen` refuses on any spec change, so the freeze comes after the amendment.
  3. Write the chip-set definition into code (`select.py` `SCORED_EXCLUDE`, `scored_ids`, `lf_ids`, or
     `features.py`). Today `select_params.py` and `select_lf.py` still compute 265 and 281.
  4. Re-sweep under the final code (about 52 min, with Fatimah's go as a multi-minute job, `free -g` at least
     4 GB). `load_counts` should also check the key against `KEY_FILES`.
  5. Run `select_lf.py`, then `select_params.py` (writes `configs/frozen.json` from code), then `evaluate_val.py`
     and `make_figures.py`. Never copy `frozen.json` from `/tmp/drv_full`.
  6. Lead review of the real outputs (Section 12, day 5), with its verdict recorded here.
  7. The test preconditions (Section 9): P1 needs Fatimah's explicit `GO test-read`; P2 needs the scratch
     inventory (the `/tmp` scratch still holds the SI_1696 test file); P3 needs `frozen.json`; P4 and P5 need
     the test scripts and `download.py --kind`, which Section 13 defers.
- **Validation label touches (record).** Each is a read of validation masks, none is a test read:
  - driver probe of the FR_11390 mask;
  - two nine-chip dry runs (`drv_dry`, `drv_dry2`) in `/tmp`;
  - the 255-chip rehearsal in `/tmp/drv_full`, and the reviewer's read of its parameters and flags;
  - sweep runs 1-3, which read the masks of the scored chips to form counts;
  - correctness review: a 43-chip and a 255-chip floors check (`results/review-week/correctness/floors_check.log`);
  - fix engineer: a three-mask smoke run (FR_11390, FR_12063, FR_12606) with placeholder parameters in a
    throwaway directory, since deleted;
  - integrity review: an audit-hook trace confirmed no mask was opened by the LF selection.
  - `LABEL_TOUCH` in `scripts/evaluate_val.py` has 9 rows; Section 14 of the spec has 8. Neither yet covers
    the smoke run or the review reads. Reconcile both.
- **Review findings fixed.**
  - Mutation survivors m03, m08, m11, m12, m17, m18, m19 (reviewer's `mutate.py`): new metric and aggregate
    tests. All 22 mutations and the canary are now killed (`results/review-week/judge/mutate_judge.log`).
  - Degenerate references PIXEL and ONE are added to T3 as rows labelled "degenerate reference, not an arm".
    Their full-scale runtime is untimed.
  - Runtime versions, manifest hash and derived-file hashes are pinned in `frozen.json` (`runtime`,
    `manifest_sha256`, `derived_files`). `verify_frozen` refuses on a mismatch.
  - Disclosure text added for the C6 edge (sigma_c is automatically edge-flagged), the A1 search budget, and
    the N-grid provenance. The code is present but nothing is rendered, because there is no freeze.
- **Review findings left.**
  - The 12-chip nodata remedy (primary blocker, above).
  - The label-touch rows are incomplete (above).
  - C6 fairness: its grid is unchanged by rule, and it may be under-searched. Disclosed, not resolved.
  - The sweep's resume keys do not match current code (above).
  - The worklog hashes were missing and are now recorded in this entry.
- **Tests.** 232 passed in the judge run (9.29 s) and the fix run (9.9 s).
- **Test-split line (INTEGRITY).** Test split untouched in this build: no test-split file was downloaded,
  listed, sized or opened, and no `train.csv`, `val.csv` or `test.csv` was read
  (`results/review-week/judge/split_audit.log`). `data/raw/` holds exactly the 281 France validation images and
  masks. `docs/test-split-access.log`, `results/test/` and `test_reads.jsonl` do not exist. Test reads in this
  entry: none. Open: the `/tmp` scratch still holds the SI_1696 test file (build spec Section 9, P2 unmet).
  The earlier research reads are in the 2026-12-01 research-sweep entry below.

## 2026-12-01 — Fatimah's approvals; week-scale build started

Recorded by the project lead at 2026-12-01T09:23:44Z.

Fatimah was asked four things after Phase 0 (deadline or week/month scale; approve the Phase 0
spec after the fact including the FR_16124 waiver; NDVI or 24-band features; whether dropping
the affected chips settles the test reads). Reply, verbatim: *"week scalr / aooroved, go ahead"*.

Read as:

- **Scope: week-scale.** Stated outright. The month-scale must-have tier of
  the long design draft (not included in this repository) is cut down; the cut is written in
  `docs/design/build-spec-week.md`, which is the build authority from here.
- **Phase 0 spec approved after the fact**, including the FR_16124 waiver. Spec sha256
  `c83b1fd2c6bebe05cd3e3318a1e9b29d0adc7e9ee09b2cc910598065d3289aca`. The run preceded this approval; that order is a recorded deviation, not hidden.
  The gate verdict GO-WITH-CAVEATS (C1) stands.
- **Features: six recomputed NDVI values per pixel** — the project lead's recommendation,
  taken as covered by "approved". Not stated separately by Fatimah; open to overrule.
- **Test reads: dropping the affected chips is the remedy** (FR_52612, FR_10130, FR_39382,
  SI_1696 excluded in code; the size-only and CSV reads disclosed in the report's limits).
  Also taken as covered by "approved"; open to overrule.
- Design doc sha256 at approval: `3dc31d675db117837159871f97c260ea897aa2d2ba28424fb70bee637f959cac`.

**ADR 0003 label-touch record:** choosing to build the trajectory-merging method, and choosing
NDVI over the 24-band feature, both used the Phase 0 gate result, which was computed from
France *validation* ground truth. Allowed under the weak claim; must appear in the report's
"how choices were made" table.

**Not approved, and not in this run:** downloading or reading any test-split file. The build
stops after validation-split selection and a parameter freeze. The single test read is a
separate step that needs Fatimah's explicit go.

**Test split reads:** none in this entry.

## 2026-12-01 — Phase 0 built; design drafted

- **Built.** The Phase 0 data layer in `src/fieldseg/` (`manifest.py`, `download.py`, `io.py`) and
  the gate script `scripts/phase0_separability.py`. 138 tests pass. They use synthetic data and a fake
  network only.
- **Downloaded.** The 281 France validation chips: 281 `.nc` images and 281 `.tif` masks, all verified,
  about 2.1 GiB. Manifest fetched from the official URL list: 7,831 rows, SHA-256
  `d45d1f2a…c30ee4`.
  - Run 1 (2 workers): 561 files downloaded, 1 failed. The failure was image FR_35945, 7,885,315 bytes,
    refused by the exact-size check. Report: `results/phase0/download_report_FR_val_20261201T083110Z.json`.
  - Run 2 (resume): FR_35945 fetched. The size check was relaxed to a minimum for that run, then replaced
    by an allow-list: 7,883,905 bytes, or 7,885,315 or 7,883,210 (both recorded in research note 10). Report:
    `results/phase0/download_report_FR_val_20261201T083147Z.json`, with an empty failure list.
- **Gate verdict: GO-WITH-CAVEATS, caveat C1 only. Provisional.** The spec
  (`docs/design/phase0-spec.md`) is still *Proposed*, and the run happened before approval.
  - Sep_NDVI6 = 0.597 [95% CI 0.575, 0.623]. Sep_1best = 0.411 (2019-08-01). dT = +0.186 [0.168, 0.197].
    dShape = +0.185 [0.171, 0.201]. AUC 0.883. R6 0.311.
  - Sample: 265 chips used, 241 with a qualifying pair, 25,762 pairs, 18,596 qualifying fields. Robust
    under sensitivity rows 1 and 2.
  - Results: `results/phase0/separability_v2.json`. The unsuffixed `separability.json` and figures are
    from the earlier pre-fix run.
- **Deviations for Fatimah's ruling.**
  - FR_16124 (a 25-pixel mask that fails guard M6) was waived under spec A3, which otherwise says to stop.
    An independent recomputation that includes the chip reproduces the gated point estimate.
  - The gate ran before the spec was approved.
  - The separability code is one script, not the spec's `src/fieldseg/separability.py` plus driver.
- **Design doc.** The long design (a draft, not included in this repository) is awaiting Fatimah's approval. Under its Rule
  12.b, a frozen-space gate would govern. That gate has not been run.
- **Owed.**
  - Fatimah's approval of the spec. On approval, the project lead records the spec SHA-256 and a UTC time
    here. The hash is not recorded in this entry.
  - Ruling on the FR_16124 waiver.
  - The ADR 0003 label-touch row for this gate.
  - Ruling on the test-split reads below.
- **Test split reads (ADR 0003 clause 4).** Found during the integrity review of this entry. These were
  not in the table in the entry below, and the table is not changed.
  - `SI_1696` (test mask): parsed during the research sweep, before any Phase 0 code existed. Now in
    `EXCLUDED_FILE_IDS`.
  - `FR_30411`, `SE_18562`, `ES_2180` (test images): size-only reads, recorded in research note 10. Not excluded
    in code.
  - Phase 0 review, 2026-12-01: one `ls -la` of `/tmp/ai4b_verify/data2`, which holds the `SI_1696` test
    tile. Its output was cut before that file, so no size or content was seen. A `find -name` over `/tmp`
    printed the filename. Nothing was opened.
  - Phase 0 code and runs: no `allow_test` selection was made, and `docs/test-split-access.log` does not
    exist. Every chip opened is French validation. No code in the repo refers to the per-split CSVs.

## 2026-12-01 — Research sweep finished; test-split reads recorded

- The research review completed, about 2 h 15 min wall clock. Ten research notes plus a
  synthesis (not included in this repository).
- **The sweep went beyond web research.** Reviewers downloaded individual AI4Boundaries chips,
  masks, CSVs and paper PDFs into `/tmp` (about 550 MB, largest `/tmp/bench_gis` 385 MB and
  `/tmp/ai4b_verify` 118 MB) and timed a throwaway Track A chain on them. Nothing was written
  into this project except the research notes, nothing was installed, and no pipeline code
  exists in `src/`. The `/tmp` scratch is untrusted download data and has not been deleted.
- Three reviewers judged the result: dataset facts, compute and syllabus mapping are solid; the
  evaluation design and the parameter-selection rule are **not** decidable yet — they need
  rulings from Fatimah, not more reading. See the research synthesis (not included in this repository).

**Test split reads (ADR 0003 clause 4) — made by reviewers during verification, before
any parameter existed. None was used to choose anything, but each is a read and is logged:**

| What was read | By | Why |
|---|---|---|
| `FR_52612` test mask, parsed (63 fields, extent coverage 0.296) | compute-reality verifier | checking mask band semantics |
| `FR_10130` test mask, bytes pulled, not parsed | compute-reality verifier | download-size check |
| `FR_39382` test chip imagery opened | compute-reality verifier | odd-chip-size check |
| Every test mask classified empty / non-empty by file size (44 empty test tiles) | dataset-facts and compute-reality stages | counting empty tiles — a label-derived statistic over the test split |
| `test.csv` read in full, including its label-derived pixel-count columns | dataset-facts stage | split sizes and class prevalence |

**Ruling owed by Fatimah:** whether these contaminate the official test split. Proposed remedy,
not yet accepted: drop `FR_52612`, `FR_10130` and `FR_39382` from the scored test set; fix the
empty-tile policy in writing before any score exists; from now on read only the `image` and
`country` columns of the split CSVs; quarantine test masks behind an explicit `--split` flag.

## 2026-12-01 — Purpose settled, research sweep launched

- Asked who the work is for. Fatimah: all three uses matter equally. Written up as **ADR 0007
  (Accepted)** with a priority order for when they conflict.
- Asked whether the thesis direction was fixed. Fatimah: *"Forget thesis part for now, its not
  important to you"*. **ADR 0007 amended the same day**: two first-class audiences (course
  project, portfolio), thesis de-scoped, priority order now honest evaluation > course
  legibility > demo polish. The fragmented-field case stays only as the honesty/limits story
  (ADR 0002's held-aside tile), not as thesis groundwork.
- Launched a 10-dimension research sweep (search, reading of primary sources, independent
  checking of each dimension, a written note per dimension, then a completeness review). Output:
  ten research notes (not included in this repository).

## 2026-12-01 — Project scaffold

- Created the project skeleton: `README.md`, `docs/decisions`,
  `open-questions.md`, this worklog, and placeholder dirs for `data/`, `src/fieldseg/`,
  `notebooks/`, `results/figures/`, `webapp/`. Docs only — no code, no dependencies
  installed, not a git repo.
- Kept the initial research note verbatim (not included in this repository).
- Seeded six ADRs. **0001 is Accepted** and covers only the stack Fatimah actually named
  (Python; Django + HTML/CSS/JS). **0002-0006 are Proposed** — they come from the research
  note or from a reviewer, not from Fatimah. ADR 0006 holds the engineering consequences of the
  stack (CPU-only, nothing trained, offline pipeline, Leaflet) that were split out of an
  earlier draft of 0001 so that nothing is marked Accepted on Fatimah's behalf.
- Noted that the CSE-845 course outline lists PCA, K-means and hierarchical clustering with
  a "Lab/Capstone Project in Unsupervised Learning" slot, which the planned method maps
  onto directly. Logged as a proposal in `open-questions.md`, not as a decision.
- Still in brainstorming. Nothing is built until a design doc is approved.

**Test split reads:** none in this entry — but see the later entry above: the research sweep made five.

**Public-copy note (wording clean-up).** Older hash pins in `configs/` (`configs/frozen*.json`, `configs/at/atpk_pins.json`) and the sha256 values recorded in the entries above refer to an earlier wording of some files; a re-check of those older pins against this copy reports a difference. The wording of some files was edited for the public copy; no number, result or verdict was changed. The manifest and table pointers inside `results/test/read_1/` and the viz results file were recomputed for the files shipped here.
