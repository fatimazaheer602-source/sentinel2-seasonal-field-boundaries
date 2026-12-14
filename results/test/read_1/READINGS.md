Test read 1 readings, applied by hand from tables.json sha256=e6a761d86cb5d080dff35b1f2fadb239c442d1a3a5f225a7c513b96d52ea6106; pre-registered wording from docs/design/build-spec-full.md, the long design draft (LD; not included in this repository), docs/design/build-spec-week.md and the project rules (README.md).

Scope and conventions
- Every number below comes from `results/test/read_1/tables.json` (the sha256 above), cross-checked
  against the rendered cells of `tables.md`. No mask, reference raster, object table or
  `per_parcel.npz` was opened. Numbers have 4 decimals and CIs are written [lo, hi]. A p-value that
  rounds to 0 at 4 decimals is written "no bootstrap replicate crossed 0 (B = 10,000)".
- n = 269 scored French test chips; 28888 scored reference parcels (a further 9114 frame-touching
  parcels are excluded). IoU > 0.5 strict. F1 is object F1.
- Each reading line carries a tag:
  - **[PR file:line]**: a pre-registered sentence, used verbatim with only its slots filled.
  - **[rule file:line]**: a pre-registered decision rule applied, with no fixed sentence.
  - **[descriptive, no pre-registered wording]**: a plain factual line.
- Headline arms are "training-free, validation-tuned" (build-spec-full.md:63).

---

## 1. H1 and the declared verdict

H1 (build-spec-full.md:875-876): holding the track, the per-date feature, the selection rule and the
scoring fixed, six NDVI dates delineate French fields better than the best single date (A1 is the single month selected on validation, July).

The four computations of Δ = F1(A6) - F1(A1). Each is SUPPORTED if CI_low > 0, NULL if the CI
contains 0, and REVERSED if CI_high < 0 [rule build-spec-full.md:883-884]:

| # | Computation | ΔF1 [95% CI] | Outcome |
|---|---|---|---|
| 1 | masked, tile bootstrap | 0.1432 [0.1320, 0.1540] | SUPPORTED |
| 2 | unmasked, tile bootstrap | 0.1030 [0.0941, 0.1114] | SUPPORTED |
| 3 | masked, block bootstrap (250 clusters, largest 6) | 0.1432 [0.1313, 0.1540] | SUPPORTED |
| 4 | unmasked, block bootstrap (250 clusters, largest 6) | 0.1030 [0.0926, 0.1125] | SUPPORTED |

Gate caveat C1 (Phase 0, France validation, reference parcels used as an oracle): with six NDVI
dates, 59.7% of adjacent qualifying parcel pairs (95% CI 57.5–62.3%) differ by more than
within-parcel noise; with the best single date (August), 41.1% (95% CI 39.6–43.7%). No gate size bin
(core pixels: small 20–49, medium 50–199, large ≥ 200) reaches a lower CI bound of 60% (54.3%,
59.1%, 55.4%), so this table supports no field-level claim in any size bin. Heavy under-segmentation
is expected. The gate bins are not this table's XS/S/M/L bins. [PR build-spec-full.md:830-835,
printed verbatim under field-level tables per build-spec-full.md:829]

R1.1 **Declared H1 verdict: SUPPORTED.** This is the least favourable of the four computations, and
all four are SUPPORTED. [rule build-spec-full.md:885-886; LD 2.2.a, long design draft:153-162]

R1.2 The quoted Δ is computation 1. All four computations give the same outcome, so the LD 2.5 tie
rule ("ties: computation 1") applies by analogy. The quoted Δ is ΔF1 = 0.1432, 95% CI
[0.1320, 0.1540]. [rule long design draft:230-231]

R1.3 On French parcels, with training-free, validation-tuned parameters, six NDVI dates delineated
better than the single month selected on validation (July): ΔF1 = 0.1432, 95% CI [0.1320, 0.1540]
(masked, tile bootstrap, n = 269 chips); unmasked 0.1030 [0.0941, 0.1114]. [descriptive, no pre-registered wording: LD 2.5 fixes sentences only for NULL and
REVERSED. This line follows H1's own phrasing and does not use the word "phenology", which the
design allows only after a frozen-space ΔShape gate that is not in tables.json
(long design draft:1528-1529).]

R1.4 The LD 2.5 NULL sentence ("On French parcels, six monthly composites did not measurably
improve ...") and its REVERSED form do not apply, because the declared verdict is SUPPORTED.
[rule long design draft:221-231]

R1.5 "The verdict depends on the evaluation mask" does not apply. The masked verdicts (computations
1 and 3) and the unmasked verdicts (computations 2 and 4) are all SUPPORTED, so masked and unmasked
do not differ. [rule long design draft:168-170; build-spec-full.md:889-890]

R1.6 No secondary metric qualifies this verdict. Sections 2 to 7 are reported separately, and none
of them is joined to the H1 sentence. [rule LD 2.2.c, long design draft:177-182;
build-spec-full.md:887-888]

R1.7 Budget note for H1, printed beside it: "A6: 444 configs over 3 free axes (N, m0, tau); A1:
1998 configs over 4 free axes (month, N, m0, tau) Flags: A6: edge-limited (N)."
[rule build-spec-full.md:927-932; text from tables.json h1_four.budget_note]

R1.8 Frame-off sensitivity row: ΔF1 (A6 - A1) is 0.1386 [0.1287, 0.1482] masked and 0.0982
[0.0903, 0.1059] unmasked. "It never changes the declared verdict." [PR build-spec-full.md:853;
values from tables.json sensitivity.frame_off]

---

## 2. Holm family S (masked object F1; unmasked printed beside it)

Caption [PR build-spec-full.md:896-897]: "the Amean row, and with it A6 − Amean and Amean − A1, was
cut (week spec) and restored (this spec) after reading the validation-label separability gate
(R12)".

A contrast "excludes 0 after Holm" iff its adjusted p < 0.05 [rule build-spec-full.md:902].
"Indistinguishable" means the 95% CI contains 0; it never means "equal", "the same" or "≈"
[PR long design draft:197].

| Contrast | masked Δ [95% CI] | masked [1 - 0.05/3 CI] | masked p_raw | masked p_holm | unmasked Δ [95% CI] | unmasked [1 - 0.05/3 CI] | unmasked p_raw | unmasked p_holm |
|---|---|---|---|---|---|---|---|---|
| A6 - Amean | 0.1503 [0.1400, 0.1604] | [0.1377, 0.1627] | no replicate crossed 0 | no replicate crossed 0 | 0.1191 [0.1107, 0.1270] | [0.1088, 0.1287] | no replicate crossed 0 | no replicate crossed 0 |
| Amean - A1 | -0.0071 [-0.0149, 0.0008] | [-0.0170, 0.0025] | 0.0788 | 0.0788 | -0.0162 [-0.0214, -0.0109] | [-0.0226, -0.0099] | no replicate crossed 0 | no replicate crossed 0 |
| A6 - C6 | -0.0210 [-0.0319, -0.0095] | [-0.0341, -0.0069] | 0.0006 | 0.0012 | 0.0186 [0.0103, 0.0270] | [0.0084, 0.0289] | 0.0002 | 0.0002 |

Budget notes [rule build-spec-full.md:927-932; text from tables.json holm.rows[].budget_note]:
- A6 - Amean: "A6: 444 configs over 3 free axes (N, m0, tau); Amean: 333 configs over 3 free axes
  (N, m0, tau) Flags: A6: edge-limited (N)."
- Amean - A1: "Amean: 333 configs over 3 free axes (N, m0, tau); A1: 1998 configs over 4 free axes
  (month, N, m0, tau)".
- A6 - C6: "A6: 444 configs over 3 free axes (N, m0, tau); C6: 1008 configs over 4 free axes
  (sigma_c, q_hi, sigma_g, k) A6 also got design work that C6 did not (the m0/r compactness scaling
  and the sqrt(D) feature divisor). Flags: A6: edge-limited (N); C6: edge-limited (sigma_c); C6:
  edge-limited (q_hi); C6: baseline under-searched; C6: baseline under-searched."

### 2.1 Per contrast: the less favourable to A6 [rule build-spec-full.md:903]

R2.1 A6 - Amean: excludes 0 after Holm, A6 > Amean, both masked (no bootstrap replicate crossed 0, B = 10,000) and unmasked
(no bootstrap replicate crossed 0, B = 10,000). The less favourable to A6 is the unmasked value, 0.1191 [0.1107, 0.1270].
[descriptive, no pre-registered wording; selection by rule build-spec-full.md:903]

R2.2 Amean - A1: masked, does not exclude 0 after Holm (p_holm 0.0788); the 95% CI
[-0.0149, 0.0008] contains 0, so Amean and A1 are indistinguishable on masked F1. Unmasked, it
excludes 0 after Holm in the direction Amean < A1 (no bootstrap replicate crossed 0 (B = 10,000); -0.0162 [-0.0214, -0.0109]).
A6 is not in this contrast; it enters the reading through the pattern in 2.2.
[descriptive, no pre-registered wording; "indistinguishable" per long design draft:197]

R2.3 A6 - C6: masked, excludes 0 after Holm in the direction A6 < C6 (p_holm 0.0012). Unmasked,
excludes 0 after Holm in the direction A6 > C6 (p_holm 0.0002). The less favourable to A6 is the
masked value, -0.0210 [-0.0319, -0.0095]. [descriptive, no pre-registered wording; selection by rule
build-spec-full.md:903 and long design draft:171-172]

R2.4 LD 2.3.b applies, because the masked 95% CI of A6 - C6 lies wholly below 0. Quoting the less
favourable of the two: "the published-method baseline outperformed the designated method
(ΔF1 = -0.0210, CI [-0.0319, -0.0095])". [PR long design draft:211-214]

R2.5 Printed beside R2.4: the unmasked A6 - C6 is 0.0186 [0.0103, 0.0270]. "A6 also got design work
that C6 did not (the m0/r compactness scaling and the sqrt(D) feature divisor)." C6 carries the
flags edge-limited (sigma_c), edge-limited (q_hi) and baseline under-searched.
[PR build-spec-full.md:930-932 for the design-work sentence; text from tables.json holm.a6_c6_note]

R2.6 The masked and unmasked A6 - C6 CIs each exclude 0, in opposite directions. [descriptive, no
pre-registered wording. The "depends on the evaluation mask" sentence is pre-registered for H1 only;
for A6 - C6, LD 2.2.b asks only that both be printed and that the less favourable be read.]

### 2.2 The LD 2.3 reading table, applied (long design draft:199-209)

R2.7 Masked pattern: A6 > Amean (excludes 0 after Holm), and Amean - A1 does not exclude 0. Matching
row: "A6 > Amean, Amean − A1 not excluding 0". Reading: "Not resolved; A6 beats the average, the
average vs one month is indistinguishable". [PR long design draft:206]

R2.8 Unmasked pattern: A6 > Amean and Amean < A1, both excluding 0 after Holm. No named row matches,
so the "Any other pattern" row applies. Reading: "not resolved at n = 269; CIs [0.1107, 0.1270]
(A6 − Amean, unmasked), [-0.0214, -0.0109] (Amean − A1, unmasked)". [PR long design draft:209
and 200-201]

R2.9 **Reading chosen under the less-favourable rule: R2.8, "not resolved at n = 269; CIs
[0.1107, 0.1270] (A6 − Amean, unmasked), [-0.0214, -0.0109] (Amean − A1, unmasked)".** It credits A6
with nothing, while R2.7 credits "A6 beats the average". R2.7 is printed beside it.
[rule build-spec-full.md:903-904; this choice is the reader's application, see the open issues]

R2.10 The "A6 − A1 (H1) NULL and both ... not excluding 0" row does not apply, because H1 is
SUPPORTED. The rows "Temporal trajectory information helps beyond averaging" and "Consistent with
noise averaging" do not apply, because Amean > A1 is not shown on either mask. [rule
long design draft:205-208]

---

## 3. Descriptive contrasts

Caption: "descriptive, no multiplicity correction" [PR build-spec-full.md:906-907]. These contrasts
are outside every family. "Excludes 0" below means only that the 95% paired CI does not contain 0.

Label-free rows caption, applying to every row with A6-LF, C6-LF, C6-LF-Esp, KM-LF or GMM-LF
[PR build-spec-full.md:67-69]: "label-free selection: parameters chosen by an internal criterion
that reads no mask (C6-LF: fixed constants, no selection); the NDVI feature was chosen after the
validation-label separability gate, and the grids were fixed by authors who knew label-derived
field-size statistics."

### 3.1 Tier 1, including what the labels bought (like-for-like rows)

| Contrast | masked Δ [95% CI] | unmasked Δ [95% CI] | Caption |
|---|---|---|---|
| A6@base - A6-LF | 0.0158 [0.0096, 0.0215] | -0.0019 [-0.0069, 0.0028] | "This is the like-for-like row: both sides searched the same configurations, one with labels and one without" |
| A6 - A6-LF | 0.0180 [0.0121, 0.0233] | -0.0008 [-0.0056, 0.0037] | "includes the label-triggered extension" |
| C6@base - C6-LF-Esp | 0.0557 [0.0444, 0.0665] | 0.0027 [-0.0056, 0.0108] | "This is the like-for-like row: both sides searched the same configurations, one with labels and one without" |
| C6 - C6-LF-Esp | 0.0858 [0.0737, 0.0972] | 0.0252 [0.0158, 0.0345] | "includes the label-triggered extension" |
| A6-LF - C6-LF-Esp | 0.0468 [0.0366, 0.0572] | 0.0445 [0.0367, 0.0525] | the fully label-free comparison; "A6 also got design work that C6 did not" |
| A6-LF - C6-LF | 0.1384 [0.1265, 0.1501] | 0.0922 [0.0810, 0.1030] | "A6 also got design work that C6 did not" |
| A6 - FG | 0.2591 [0.2439, 0.2741] | 0.1813 [0.1683, 0.1936] | floor |
| A6 - FS | 0.2839 [0.2675, 0.3001] | 0.1988 [0.1846, 0.2122] | floor |

(Like-for-like captions: build-spec-full.md:921-924. Design-work sentence: build-spec-full.md:930-931.)

R3.1 A6@base - A6-LF, the like-for-like row: on masked F1 the labels bought 0.0158 [0.0096, 0.0215],
and this CI excludes 0. On unmasked F1, -0.0019 [-0.0069, 0.0028]: indistinguishable.
[descriptive, no pre-registered wording]

R3.2 A6 - A6-LF ("includes the label-triggered extension"): masked 0.0180 [0.0121, 0.0233], excludes
0. Unmasked -0.0008 [-0.0056, 0.0037]: indistinguishable. [descriptive, no pre-registered wording]

R3.3 C6@base - C6-LF-Esp, the like-for-like row: masked 0.0557 [0.0444, 0.0665], excludes 0.
Unmasked 0.0027 [-0.0056, 0.0108]: indistinguishable. [descriptive, no pre-registered wording]

R3.4 C6 - C6-LF-Esp ("includes the label-triggered extension"): masked 0.0858 [0.0737, 0.0972] and
unmasked 0.0252 [0.0158, 0.0345]; both exclude 0. [descriptive, no pre-registered wording]

R3.5 "Choice unchanged by the extension" is not printed for any pair. In every pair, X@base is a
different frozen arm from X: their T1 counts differ (A6@base TP 6421 vs A6 TP 6508; C6@base TP 7408
vs C6 TP 7803; KM@base TP 2164 vs KM TP 6550; GMM@base TP 3742 vs GMM TP 6905).
[rule build-spec-full.md:925-926]

R3.6 A6-LF - C6-LF-Esp, the fully label-free comparison: masked 0.0468 [0.0366, 0.0572] and unmasked
0.0445 [0.0367, 0.0525]; both exclude 0 in A6-LF's favour. "A6 also got design work that C6 did not
(the m0/r compactness scaling and the sqrt(D) feature divisor)." [descriptive, no pre-registered
wording; design-work sentence PR build-spec-full.md:930-931]

R3.7 A6-LF - C6-LF: masked 0.1384 [0.1265, 0.1501] and unmasked 0.0922 [0.0810, 0.1030]; both
exclude 0. C6-LF uses fixed constants (0 configs searched). The same design-work sentence is printed
beside it. [descriptive, no pre-registered wording]

R3.8 Floors: the masked and unmasked paired 95% CIs of A6 - FG (0.2591 [0.2439, 0.2741]; 0.1813
[0.1683, 0.1936]) and of A6 - FS (0.2839 [0.2675, 0.3001]; 0.1988 [0.1846, 0.2122]) all lie above 0.
So the LD 4.3.b sentence "A6 did not beat a <regular grid | unmerged SLIC> floor with the same
segment count" is not triggered, and tables.json floor_wording is empty for both. [rule
long design draft:576-579; build-spec-full.md:379-381]

### 3.2 Tier 2

| Contrast | masked Δ [95% CI] | unmasked Δ [95% CI] | Caption |
|---|---|---|---|
| A6 - KM | 0.0434 [0.0340, 0.0536] | 0.0578 [0.0511, 0.0647] | |
| A6 - GMM | 0.0266 [0.0175, 0.0358] | 0.0413 [0.0342, 0.0482] | |
| KM@base - KM-LF | 0.0062 [0.0037, 0.0089] | -0.0007 [-0.0019, 0.0005] | "This is the like-for-like row: both sides searched the same configurations, one with labels and one without" |
| KM - KM-LF | 0.2109 [0.1968, 0.2246] | 0.1267 [0.1140, 0.1391] | "includes the label-triggered extension" "and the label-selected a" |
| GMM@base - GMM-LF | 0.0118 [0.0097, 0.0141] | 0.0045 [0.0036, 0.0055] | "This is the like-for-like row: both sides searched the same configurations, one with labels and one without" |
| GMM - GMM-LF | 0.2385 [0.2248, 0.2520] | 0.1511 [0.1374, 0.1644] | "includes the label-triggered extension" "and the label-selected a" |
| A6 - SKW | 0.0011 [-0.0014, 0.0037] | -0.0002 [-0.0020, 0.0016] | |

R3.9 A6 - KM and A6 - GMM: all four CIs exclude 0 in A6's favour. KM and GMM are flagged "span-limited
(no k reaches <= 10 segments)" and "opponent under-searched". [descriptive, no pre-registered
wording]

R3.10 KM@base - KM-LF, the like-for-like row: masked 0.0062 [0.0037, 0.0089], excludes 0. Unmasked
-0.0007 [-0.0019, 0.0005]: indistinguishable. The non-like-for-like KM - KM-LF (0.2109 masked,
0.1267 unmasked) also includes the label-selected a. [descriptive, no pre-registered wording]

R3.11 GMM@base - GMM-LF, the like-for-like row: masked 0.0118 [0.0097, 0.0141] and unmasked 0.0045
[0.0036, 0.0055]; both exclude 0. [descriptive, no pre-registered wording]

R3.12 A6 - SKW: masked 0.0011 [-0.0014, 0.0037] and unmasked -0.0002 [-0.0020, 0.0016]; both CIs
contain 0, so A6 and SKW are indistinguishable on both masks. This is not a statement that they are
equal. (SKW agreement with A6 over 269 chips: VI mean 0.6429, median 0.5752; ARI mean 0.8258, median
0.8460.) [descriptive, no pre-registered wording; "indistinguishable" per
long design draft:197]

R3.13 The KM - GMM budget note is printed although no KM - GMM contrast row exists: "KM: 91 configs
over 2 free axes (k, a); GMM: 91 configs over 2 free axes (k, a) Flags: KM: span-limited (no k
reaches <= 10 segments); GMM: span-limited (no k reaches <= 10 segments)." [rule
build-spec-full.md:927-929]

### 3.3 Tier 3

| Contrast | masked Δ [95% CI] | unmasked Δ [95% CI] |
|---|---|---|
| B - C6 | -0.0216 [-0.0304, -0.0124] | 0.0256 [0.0178, 0.0336] |
| A6 - B | 0.0006 [-0.0077, 0.0089] | -0.0071 [-0.0140, -0.0001] |
| C6 - E1 | 0.1738 [0.1599, 0.1867] | 0.0855 [0.0735, 0.0972] |

R3.14 B - C6: masked -0.0216 [-0.0304, -0.0124] (C6 higher) and unmasked 0.0256 [0.0178, 0.0336]
(B higher); each excludes 0, in opposite directions. [descriptive, no pre-registered wording]

R3.15 A6 - B: the masked 0.0006 [-0.0077, 0.0089] contains 0, so A6 and B are indistinguishable on
masked F1. The unmasked -0.0071 [-0.0140, -0.0001] lies wholly below 0 (B higher). LD 2.3.b is
pre-registered for A6 - C6 only, so it is not applied here. B is flagged "opponent under-searched".
[descriptive, no pre-registered wording]

R3.16 C6 - E1: masked 0.1738 [0.1599, 0.1867] and unmasked 0.0855 [0.0735, 0.0972]; both exclude 0.
E1 is flagged "extension cut by cost rule (E1 extension)", "edge-limited (sigma_c)", "edge-limited
(q_hi)", "span-limited" and "control under-searched". [descriptive, no pre-registered wording]

Budget notes for every descriptive row are printed verbatim in tables.md (the T4 descriptive table,
"budget" column) and in tables.json descriptive.rows[].budget_note [rule build-spec-full.md:927-932].

---

## 4. Validation-to-test drop (LD 2.4)

R4.1 "Whether this favours or disfavours A1 on test is not known." [PR long design draft:217-218]

R4.2 The two selection-space counts after the extension: A1 1998 configurations over 4 free axes
(month, N, m0, tau); A6 444 configurations over 3 free axes (N, m0, tau). They come from the
h1_four budget note. (LD 2.4's own text gives the pre-extension counts, 1,674 vs 279.)
[rule long design draft:218-219, "The report states the two counts (after any extension)"]

Drop = val F1 masked - test F1 masked: positive means test is lower. The validation column holds
selection numbers, not results (project rules, README.md; build-spec-full.md:1443).

| Arm | val F1 masked (selection number) | test F1 masked | drop (val - test) |
|---|---|---|---|
| A6 | 0.2722 | 0.2840 | -0.0117 |
| A1 | 0.1387 | 0.1408 | -0.0021 |
| Amean | 0.1327 | 0.1337 | -0.0010 |
| C6 | 0.2870 | 0.3050 | -0.0179 |
| C6-LF | 0.1334 | 0.1276 | 0.0058 |
| A6-LF | 0.2588 | 0.2660 | -0.0072 |
| C6-LF-Esp | 0.2126 | 0.2192 | -0.0066 |
| FG | 0.0242 | 0.0249 | -0.0007 |
| FS | 0.0001 | 0.0001 | -0.0000 |
| KM | 0.2217 | 0.2406 | -0.0189 |
| GMM | 0.2448 | 0.2574 | -0.0126 |
| KM-LF | 0.0281 | 0.0297 | -0.0016 |
| GMM-LF | 0.0167 | 0.0189 | -0.0021 |
| SKW | 0.2695 | 0.2829 | -0.0134 |
| B | 0.2664 | 0.2833 | -0.0170 |
| E1 | 0.1357 | 0.1312 | 0.0045 |
| A6@base | 0.2697 | 0.2818 | -0.0121 |
| C6@base | 0.2521 | 0.2748 | -0.0228 |
| KM@base | 0.0331 | 0.0359 | -0.0028 |
| GMM@base | 0.0273 | 0.0307 | -0.0034 |

(Drops were computed from the unrounded tables.json values and then rounded. FS's drop is
-0.0000054.)

R4.3 Every arm scored higher masked F1 on test than on validation (negative drop) except C6-LF
(+0.0058) and E1 (+0.0045). The drop for A6 is -0.0117 and for A1 is -0.0021. [descriptive, no
pre-registered wording]

---

## 5. Stratified analysis: EXPLORATORY

Every line in this section is EXPLORATORY. "It cannot change or qualify the H1 verdict."
[PR long design draft:233-235; build-spec-full.md:934, 951]

| Tertile (0 = lowest contrast) | n parcels | recall A6 | recall A1 | Δrecall [95% CI] | p_holm |
|---|---|---|---|---|---|
| 0 | 8809 | 0.1996 | 0.0509 | 0.1487 [0.1327, 0.1651] | no replicate crossed 0 |
| 1 | 8806 | 0.2139 | 0.0864 | 0.1275 [0.1131, 0.1419] | no replicate crossed 0 |
| 2 | 8808 | 0.3001 | 0.2075 | 0.0925 [0.0804, 0.1051] | no replicate crossed 0 |

R5.1 EXPLORATORY. Tertile cuts on the neighbour contrast (min |Δ mean NDVI| to a scored neighbour, in
A1's frozen month): 0.0194 and 0.0592. Of the 28888 scored parcels, 2465 have no scored neighbour,
so they have no contrast and are in no tertile. [descriptive, no pre-registered wording]

R5.2 EXPLORATORY. The lowest-contrast tertile's Holm-adjusted p is no replicate crossed 0, below 0.05, so a
pattern may be described. The fallback sentence "no tertile shows a distinguishable difference" does
not apply. [rule build-spec-full.md:948-949; long design draft:253-255]

R5.3 EXPLORATORY. In each of the three tertiles, A6's recall exceeds A1's, and each CI excludes 0
after Holm (no bootstrap replicate crossed 0 (B = 10,000) in each). [descriptive, no pre-registered wording]

R5.4 EXPLORATORY. The point estimates are 0.1487, 0.1275 and 0.0925 from low to high contrast. No
between-tertile test was pre-registered, so this is not a claim that the gain changes with
contrast. [descriptive, no pre-registered wording]

---

## 6. Exclusions and exposure

R6.1 Scored test chips: 269. Excluded, identically for every arm:
- 12 empty chips with no declared reference parcels: FR_14448, FR_15860, FR_16660, FR_34160,
  FR_36344, FR_36648, FR_37199, FR_43147, FR_47810, FR_49738, FR_51116, FR_60088.
- 1 guard-failed chip: FR_39672, "MaskIntegrityError: [M6] ... distance band has at most 2 distinct
  values (looks binary)".
- 14 chip-rule exclusions at prediction time (at least one pixel with no valid month): FR_14710 (13
  px), FR_19648 (8), FR_27116 (28), FR_54750 (8), FR_56961 (65), FR_57237 (67), FR_57502 (235),
  FR_57783 (25), FR_57796 (986), FR_58039 (920), FR_58641 (14), FR_58895 (105), FR_59180 (425),
  FR_59448 (1777).

The chip rule is image-only and the same on every split (project rulings, README.md). [descriptive, no
pre-registered wording]

R6.2 S-empty: on the 12 empty chips every non-frame-touching segment is an FP. For example, A6's
unmasked F1 with them included is 0.1953 and A1's is 0.0938 (tables.json sensitivity.s_empty).
[descriptive, no pre-registered
wording; definition build-spec-full.md:847-851]

R6.3 Exposure: 26 of the 269 scored test chips lie within 2,560 m of a validation chip (gap <= 2560
m), and 0 overlap a validation chip footprint (gap <= 0 m). [descriptive, no pre-registered wording]

R6.4 Block bootstrap on test: 250 clusters, the largest with 6 chips. The block CIs of H1
(computations 3 and 4) give the same outcome as the tile CIs. [descriptive, no pre-registered
wording]

---

## 7. What this read does not show

R7.1 "Easy fields prove the pipeline. Large, clean French parcels are pipeline validation, not a
solution to fragmented fields." This read is a French test read. Neither the fragmented or
smallholder case nor the Slovenian stress set is in it. [PR long design draft:1435-1436; project rule 3 (README.md); scope sentence "easy fields are pipeline validation", long design draft:1533]

R7.2 "Gate caveat C1 (Phase 0, France validation, reference parcels used as an oracle): with six NDVI
dates, 59.7% of adjacent qualifying parcel pairs (95% CI 57.5–62.3%) differ by more than
within-parcel noise; with the best single date (August), 41.1% (95% CI 39.6–43.7%). No gate size bin
(core pixels: small 20–49, medium 50–199, large ≥ 200) reaches a lower CI bound of 60% (54.3%,
59.1%, 55.4%), so this table supports no field-level claim in any size bin. Heavy under-segmentation
is expected. The gate bins are not this table's XS/S/M/L bins." This applies to every field-level
table above. [PR build-spec-full.md:830-835; string from tables.json T1.c1]

R7.3 Size-bin weakness: A6's recall on XS parcels (< 50 px, n_b = 10072) is 0.0197 [0.0155, 0.0239],
against 0.2376 [0.2224, 0.2526] on S, 0.4970 [0.4766, 0.5169] on M and 0.4911 [0.4372, 0.5427] on
L. A1's XS recall is 0.0163 [0.0134, 0.0193]. The method recovers almost none of the smallest
parcels. [descriptive, no pre-registered wording; values from T5]

R7.4 Under-segmentation: A6's area-weighted US is 0.8051 [0.7745, 0.8368] and its count ratio is
0.5866 [0.5392, 0.6401] (T2). "Under-segmentation shows as high US and a count ratio below 1.
Neither is a defect of the evaluation." [PR build-spec-full.md:837-838; values descriptive]

R7.5 "A1 is one NDVI scalar per pixel, so A6 vs A1 tests dates of NDVI, not one multispectral image
against six." H1 SUPPORTED is about six NDVI dates against one NDVI date. It is not a claim about
multispectral imagery, and it does not establish "phenology" (long design draft:1528-1529).
[PR build-spec-week.md:347-348 / tables.md Limits]

R7.6 "Masked scoring is optimistic (unmasked beside it)." Every masked number above has its unmasked
counterpart beside it. [PR build-spec-week.md:346 / tables.md Limits]

R7.7 "Labels are farmer declarations; 8.8% (8-conn) / 15.4% (4-conn) of IDs are multipart." "France
only, 2019, one season." "C6 is a CEWS-inspired re-implementation, never 'CEWS'." The LD 2.3.b
wording in R2.4 calls C6 "the published-method baseline". C6 is the CEWS-inspired
re-implementation, and it carries the "baseline under-searched" flag. [PR tables.md Limits, fixed
list; the C6 line is descriptive]

R7.8 The stratified analysis (Section 5) is EXPLORATORY and does not qualify H1. The validation
numbers in Section 4 are selection numbers, not results. This is the single test read; no
validation-split number is presented as a result. [rule long design draft:233-236; project rules, README.md]

## Open issues

(a) R2.9: the unmasked reading-table result was chosen as less favourable to A6 over the masked row "Not resolved; A6 beats the average, the average vs one month is indistinguishable". The spec does not say how the less-favourable rule maps onto reading-table patterns. Awaiting Fatimah. Resolved 2026-12-03: Fatimah accepted this reading.

(b) R2.6: the A6 - C6 masked and unmasked CIs exclude 0 in opposite directions. "The verdict depends on the evaluation mask" was read as pre-registered for H1 only. Awaiting Fatimah on whether it also goes on the README first screen.

(c) No pre-registered SUPPORTED sentence exists (LD 2.5 fixes only NULL and REVERSED), so R1.3 is descriptive.

(d) LD 2.3.b calls C6 "the published-method baseline"; C6 is a CEWS-inspired re-implementation flagged baseline under-searched. Awaiting Fatimah on the first-screen caveat.

(e) A6 - B unmasked lies wholly below 0; no pre-registered sentence exists for B, so it is descriptive only.

(f) R4.2 after-extension counts (A1 1998, A6 444) come from the tables.json budget notes.

(g) READINGS.md is not in MANIFEST.sha256, which stays untouched.

(h) Stratified Δrecall decreases from the low to the high contrast tertile; there is no between-tertile test and no trend is claimed.
