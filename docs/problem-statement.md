# Problem statement: drawing French farm field boundaries from a season of satellite images, with no model trained (settings tuned on validation)

**Status:** Draft for Fatimah's approval, 2026-12-02. Not a decision until she approves it.

**In one paragraph:** we split each 2.56 km Sentinel-2 chip of French farmland into small
superpixels, then merge neighbours whose six-month greenness curves look alike. No model is trained;
three settings are tuned on labelled French validation chips. The test is whether six months beat the
best single month. Expect neighbouring fields to merge often. Large, clean French parcels prove the
pipeline; they do not settle the small-field problem.

Feeds the report introduction, opening slides, README and demo landing text. [6, C17] means source 6,
claim C17 in research note 11; a tag such as [11, Methods] means a passage
checked at the source on 2026-12-02 that has no claim id yet. These tags are for checking only. The report,
README and slides use author-year citations instead. No validation or test score appears here; the
only data figures are the Phase 0 percentages, given as "about".

## 1. The problem

Field boundaries are at the core of many farm applications, such as crop-type mapping and yield
estimation [1, C01], and they support pest surveillance and carbon programme reporting [11, C25].
Drawing them by hand from satellite images is slow and costly, and must be repeated as land use
changes [11, C44]. Boundary datasets are expensive to collect and do not exist for most of the world
[16, C40, C39]. Registers are good in parts of Europe but missing or restricted elsewhere [11, C49].
Supervised models need large labelled sets, which are often unavailable, hard to collect or full of
errors [10, C41].

Transfer helps. Pretraining on France cut the labels needed in India by up to 20 times when label sets
were small [12, C46]. That study's best model still fine-tunes on India labels, although a
France-trained model worked moderately well in India with no India labels [12, Introduction, contribution 4]; models
pretrained on many countries did better zero-shot in unseen ones [16, C47]. Most regions lack a large
local label set [18, C48]. A preprint has already released an open global 10 m field map from a model
trained on many countries [11, Abstract]. So this project does not fill a gap in coverage.

It asks a narrower, measurable question. With no model trained, and three settings chosen on labelled
French validation chips, does a season of six monthly images separate neighbouring fields better than
the best single month? Five comparison rows choose their settings by a rule that reads no field mask; only those
are called label-free. The idea behind the question: one image often cannot show a border, but
neighbouring fields often change differently over a season [P1].

## 2. Use cases

No source gave a numeric accuracy requirement for any use case. Fit judgements are reasoned, not
measured. A pre-registered check on French validation, which used the reference parcels as an oracle,
found about 60% of neighbouring parcel pairs separable with six dates, against about 41% with the best
single date [P1]. This measures the feature, not the method, and supports no claim in any field-size
bin. The method is therefore expected to merge neighbouring fields often (caveat C1).

### 2.1 EU farm subsidies: parcel register and area monitoring

- **Who and what for:** paying agencies and farmers. The register (LPIS) identifies every farm parcel
  [2, C05], and farmers mark the areas they claim on a map [2, C06]. An area monitoring system,
  required from 2023 [3, C09], tracks agricultural activity with Copernicus Sentinel or equivalent data
  [7, C19; 4, C10]. The parcel is the unit throughout.
- **Accuracy needed:** no boundary tolerance found. The 2016 audit's two 2% figures are a materiality
  level and an update rule, not tolerances [5, C12, C13]. Parcels under 0.2 ha are hard to detect
  [7, C20].
- **Fit for this project's method:** poor. A merged polygon spans two claims that are checked parcel by
  parcel. The auditors also say 10 m Sentinel data are not suited to measuring parcel area, which paying
  agencies measure on the register's sharper imagery [6, C17] (2020 audit, earlier CAP rules). A vendor
  suggests flagging changed parcels [8, C21, vendor claim]; untested here.
- **Fit after the test read:** [RESULT PLACEHOLDER].

### 2.2 Crop-area and farm-structure statistics

- **Who and what for:** statistics offices, for survey design [11, C24], sampling and area estimation
  [9, C22]. Field size feeds yield and food-security estimates [10, C23].
- **Accuracy needed:** none found, and no source says whether merged neighbours are tolerated.
  Indirect pointers only. The open global preprint says its 10 m polygons can merge adjacent small
  fields [11, C37; 11, Methods], and that field-level uses such as stratified survey design do not
  require a perfect product [11, Discussion]. One CGAP brief moved from single farms to larger insured
  land units [21, C53].
- **Fit for this project's method (a hypothesis to check, not a finding):** merges join neighbours whose
  six-date greenness curves look alike. If those are often the same crop, crop-area totals could
  tolerate them. But look-alike neighbours can be different crops, which moves area between crops, and
  any merge lowers the field count and raises field size, which harms field-size statistics [10, C23].
  Evidence: the under-segmentation rate, a predicted-to-reference count ratio below one, recall by size
  bin (descriptive only: the C1 statement says no size bin supports a field-level claim), and the
  stratified analysis by neighbour contrast (exploratory, run in the test read, and unable to change the
  H1 verdict). Whether merged neighbours share a crop cannot be checked: the AI4Boundaries authors name
  crop type only as a possible future addition, and list no attributes for the parcel file [1, Sections 3
  and 4], although each reference parcel is a declared one-crop polygon [1, C03]. That needs a
  crop-labelled dataset, out of scope.
- **Fit after the test read:** [RESULT PLACEHOLDER].

### 2.3 Per-field services: farm software and carbon programmes

- **Who and what for:** farm-software vendors, agronomy providers and carbon operators. Advice and
  analytics are delivered per field [12, C26]. One vendor says every precision-farming service starts
  from boundaries [13, C27, vendor statement]. One platform offers automatic field creation, a selection
  layer in some regions, or upload [15, C30]; another says drawing boundaries by hand can be
  time-consuming [14, C29, vendor statement]. Carbon projects record practices per field [19, C50].
- **Accuracy needed:** no number found. One carbon operator allows zero overlap between a new boundary
  and fields already in its programme [20, C52]; one guide says boundaries should exclude roads and
  buildings [19, C51]. Insurance evidence points the other way: one CGAP brief moved from single farms
  to larger insured land units [21, C53].
- **Fit for this project's method:** poor as a finished boundary, since a merged polygon is the wrong
  field for each farmer. The output is a partition, so its own segments never overlap, but that says
  nothing about overlap with fields already in an operator's database [20, C52]. It also covers roads and
  buildings, because no step decides which segments are fields. Use as an editable draft is untested; no
  source gives time saved.
- **Fit after the test read:** [RESULT PLACEHOLDER].

### 2.4 Regions with no parcel register

- **Who and what for:** food-security agencies and governments in Africa and South Asia, for crop and
  yield models and field-size statistics [10, C23; 9, C22].
- **Accuracy needed:** no stated requirement found. Half the fields in Africa's smallholder systems are
  under 1 ha [10, C32]. One Indian set has a median field of 0.24 ha, against 1.3 ha in that study's
  French set [12, C35].
- **Fit for this project's method:** mostly not resolvable at 10 m, where a 0.24 ha field is about 24
  pixels, most of them on its edge. Only the largest Indian fields can be delineated at 10 m; most need
  4.8 m or 1.5 m imagery [12, C34; 12, Section 4.1]. Labels are scarce in Africa [9, C33; 17, C38]. The method is
  expected to be weakest here.
- **Fit after the test read:** [RESULT PLACEHOLDER].

**Taken together**, these judgements say the project is a measurement, not a deployable tool. The
conditions where a 10 m, training-free method could plausibly help are fields large enough to resolve
at 10 m in places with no open register. No source here measures that case, and this project does not
test it.

## 3. Why training-free matters, and the honest limit

Surveys, farmer submissions and very high resolution imagery are all expensive and labour-intensive
[12, C42]. In one illustrative calculation, 1,000 images of 1 ha fields at 4.8 m would mean about
150,000 fields to draw [12, C43]. Two expert reviewers agreed on a 5-point label-quality rating 46.8% of
the time over 190 overlapping reviews (74% on a pass/fail version), so even judging label quality is
partly subjective [17, C45]. This project's own labels are farmer declarations, so some fields may be
missing from the reference, which is why scoring is masked, and the H1 verdict takes the less favourable
of masked and unmasked scoring [1, C04].

In a region with no labels, the validation-tuned A6 could not be re-tuned. Only the label-free rows'
selection rule, or settings frozen on France, could be applied there, and the project tests neither
outside France beyond the Slovenian stress row.

The limit: the scoring uses large, clean French parcels, one region, one season. That is a pipeline
validation, not an answer to the small-field problem. The approach is tested where it is least needed,
because that is where labelled scoring exists. Smaller, more fragmented European parcels get one stress
figure and one out-of-distribution row on Slovenian chips, with French-frozen settings, never used for
selection and never summarised as performance on the smallholder problem. They are not African or South
Asian smallholder land.

## 4. The project's question

**The rows, in brief.**

- **A6**, the designated method: SLIC superpixels, then neighbours merged by six-date NDVI similarity
  (Ward-style). Three settings, tuned on validation. **A1**: the same code on one month; the month is a
  fourth setting chosen on validation. **Amean**: the same code on the six-month average.
- **C6**: a re-implemented multi-date edge baseline in the style of a published method (edge votes
  across dates, then watershed). **E1**: C6's machinery on one month. **Track B**: a boundary-first
  watershed on the same six-date feature.
- **KM, GMM**: scikit-learn k-means and Gaussian mixtures on each pixel's six-date curve, with no
  spatial term. **SKW**: scikit-learn's neighbour-constrained Ward, a cross-check on A6's merge.
- **Label-free rows** (A6-LF, C6-LF, C6-LF-Esp, KM-LF, GMM-LF): settings chosen by a rule that reads no
  field mask, or fixed (C6-LF). **Floors**: FG, a regular grid with A6's segment count; FS, A6's
  superpixels left unmerged.
- **Object F1**: a predicted segment matches a reference field when they overlap with IoU above 0.5;
  object F1 combines the share of predicted segments matched and the share of reference fields matched.

**H1, in plain words:** with method, settings rule and scoring held fixed, do six monthly images draw
French field boundaries better than the best single month picked on validation? A6 meets A1 on the test
split by object F1. The difference gets a paired bootstrap interval (chips resampled many times, the
A6 minus A1 difference recomputed on the same chips each time): above zero is supported, containing zero
is null, below zero is reversed. The declared verdict is the least favourable of four computations
(masked or unmasked scoring, tile or block bootstrap; build spec Section 9.3). Pixel-level and boundary scores are reported beside it for every
row; they do not enter the verdict.

**Other comparisons.** Besides H1, only three contrasts are tested, with a Holm correction: A6 vs
Amean, Amean vs A1, and A6 vs C6. Every other comparison below is descriptive.

- **A6 vs Amean:** season shape, or just averaging noise? **Amean vs A1:** does averaging beat one date?
- **A6 vs C6:** against the multi-date edge baseline, which may score higher.
- **C6 vs E1:** does a temporal gain show for edge methods too?
- **A6 vs KM and GMM:** what superpixels and neighbour-only merging add over per-pixel clustering.
- **Track B and SKW:** boundary-first on the same feature; a cross-check of the merge.
- **FG and FS:** the floors.
- **Label-free rows vs the labelled choice over the same search space:** what the validation labels
  bought.

**What a yes or a no would mean.** Supported means six dates measurably helped this method, on easy
fields only. Reversed means the best single month did better. A null would read: "On French parcels,
six monthly composites did not measurably improve training-free, validation-tuned delineation over the
best single month (ΔF1 = [x], 95% CI [a, b])." That is absence of evidence, not equality. Every outcome
is reportable: the metric, the verdict rule and these sentences were fixed before any test score
existed. The arm list and the three-contrast comparison family were set after a superseded validation
rehearsal had been read, and the Amean row, which carries two of the three contrasts, was restored
after the Phase 0 check had been read; the label-touch log (rows R12, R15, R18, R23) records this. No
winner is declared between arms.

[RESULT PLACEHOLDER: H1 verdict, ΔF1 and CI, after the single test read.]

## 5. What this project does not claim

- No competition with the best supervised methods; no published number goes in its tables.
- Nothing about smallholder fields; no claim for any country but France (the Slovenian row is a stress
  test only).
- No model is trained; three scalar settings (four for A1) are selected on labelled French validation
  chips.
- No pretrained segmentation model or land-cover product is used as input, and the reference mask bands
  are never an input.
- Nothing is chosen after seeing a test score: no setting, month, arm, chip, metric or displayed row.
- It does not decide which segments are fields; every arm splits the whole chip.
- Validation numbers are selection numbers. No test number is a best-of-many pick.
- No novelty claim.

## 6. Claim for the report

**Original (design Section 1.1, verbatim):**

> We delineate agricultural fields in the AI4Boundaries France subset from six monthly Sentinel-2
> composites, with no model trained. Every free parameter was either fixed before any score existed or
> selected on the official French validation split. No test-split score informed any parameter, threshold
> or design choice. Before any constant was fixed, reviewers read aggregate test-label statistics
> (the `test.csv` pixel counts, an empty-mask census, and one parsed mask); all five reads are listed in
> Limits. A second configuration, whose selection reads no mask (the grid itself was designed with
> label-derived size statistics known), is reported beside it, so the reader can see what the validation
> labels bought.

**Proposed, awaiting Fatimah:**

> We draw French field boundaries from six monthly Sentinel-2 images (AI4Boundaries, March to August
> 2019). No model is trained. The method's three settings were chosen on [N] labelled chips of the
> official French validation split holding [P] reference parcels, from [K0] configurations before the
> one logged grid extension and [K1] after it, so we call it training-free and validation-tuned. The
> single-date comparison A1 also chooses its month on validation (four settings). Every other constant
> was fixed before any score existed or selected on validation, with these exceptions: the
> chip-exclusion rule, the decision to allow one logged grid extension, and that extension's triggers
> were made after a superseded validation rehearsal had been read. The extension values were fixed
> earlier, and none of these used a test score. No test score influenced any setting, threshold or
> design choice. Five comparison rows (A6-LF, C6-LF, C6-LF-Esp, KM-LF, GMM-LF) choose settings by a rule
> that reads no field mask (C6-LF uses fixed constants), and only these are called label-free. Their
> search ranges were still set by people who knew label-derived field sizes, and the NDVI feature was
> chosen after a check on validation labels. Showing both lets the reader see what the validation labels
> bought. Before the test protocol was coded, reviewers touched the test split, and one later
> review saw a test file name: two test masks were parsed (one French, one Slovenian), one mask was
> downloaded unparsed, one chip's imagery was opened, every test mask was classed empty or non-empty by
> file size, the test index file with its label pixel counts was read in full, three test images were
> sized by file size only, and one directory search printed a test file name (label-touch rows R01 to
> R08). No score was computed. Some constants, such as the size bins and search ranges, were set by
> people who knew those statistics. The four chips whose masks or imagery were opened or downloaded are
> never used. Of the three images read only for their file size, FR_30411 stays in the French test
> set; the other two are outside the France subset. Every touch is listed in the label-touch log and in the report's Limits.

## 7. Audiences

**Course examiner:** one controlled experiment changing one thing, the number of dates. Course methods
named honestly: SLIC as spatially constrained k-means, the merge as agglomerative hierarchical clustering
limited to neighbours, k-means, Gaussian mixtures, PCA for one figure. Settings from validation only, one
test read, both metric families, stated limits. *Served by:* the report (claim, H1 table, label-touch log,
limits) and the slides.

**Hiring engineer:** what it does in one sentence, the verdict whichever way it fell, and careful
engineering: pinned environment, synthetic-data tests, offline pipeline, a working map. *Served by:* the
README's opening screen and the demo. The demo shows chips coloured by validation selection score, with a
fixed banner: "Selection numbers used to choose settings, not results". It also shows each arm's
segments styled by match type, including merged fields, an NDVI time slider, the C1 statement, and the
freeze and label-touch log. Today it runs on synthetic data; the real export uses validation chips after
the freeze and stays local until the dataset licence is checked. Suggested landing line: "French farm
field borders drawn from a season of satellite images. No model is trained; three settings are tuned on
labelled validation chips. See how it does, and where neighbouring fields merge."

## 8. Sources

1. d'Andrimont et al. (2023), AI4Boundaries, ESSD 15, 317-329. C01, C03, C04; Section 3 (crop type as a
   possible future addition) and Section 4 (no attributes listed for the parcel file), checked at the source
   2026-12-02. https://essd.copernicus.org/articles/15/317/2023/
2. European Commission, managing CAP payments. C05, C06 (checked at the source, summary only). https://agriculture.ec.europa.eu/common-agricultural-policy/financing-cap/assurance-and-audit/managing-payments_en
3. Regulation (EU) 2021/2116, Art. 70. C09 (re-checked 2026-12-02). https://eur-lex.europa.eu/eli/reg/2021/2116/2024-05-25/eng
4. Implementing Regulation (EU) 2022/1173, Art. 10. C10 (re-checked 2026-12-02). https://eur-lex.europa.eu/eli/reg_impl/2022/1173/oj/eng
5. European Court of Auditors, special report 25/2016 on LPIS (earlier CAP rules). C12, C13. https://www.eca.europa.eu/lists/ecadocuments/sr16_25/sr_lpis_en.pdf
6. European Court of Auditors, special report 04/2020 (earlier CAP rules). C17, para 14 (both sentences
   re-checked at the source 2026-12-02). https://op.europa.eu/webpub/eca/special-reports/new-tech-in-agri-monitoring-4-2020/en/index.html
7. EUSPA, Copernicus and CAP eco-schemes. C19, C20. https://www.euspa.europa.eu/copernicus-cap-eco-schemes
8. Planet, field delineation marker (vendor documentation). C21. https://docs.planet.com/data/area-monitoring/markers/field-delineation/
9. Nakalembe and Kerner (2023), Environ. Res. Lett. 18 041002. C22, C33 (C33 re-checked against the PDF text 2026-12-02). https://api.drum.lib.umd.edu/server/api/core/bitstreams/580693f8-46f4-4825-ad18-d24ed5237640/content
10. Estes et al. (2022), Frontiers in AI. C23, C32, C41. https://www.frontiersin.org/journals/artificial-intelligence/articles/10.3389/frai.2021.744863/full
11. Robinson et al. (2026), arXiv preprint 2605.11055: an openly released global 10 m field boundary map
    from Sentinel-2, made by a U-Net trained on the FTW dataset; it includes a French inset (Beauce).
    Preprint; its accuracy claims are not checked here. C24, C25, C37, C44, C49; Abstract, Methods
    ("adjacent small fields may be merged when their separating boundaries are not resolved at 10 m
    resolution") and Discussion ("These analyses do not require a perfect product"), checked at the source
    2026-12-02. https://arxiv.org/abs/2605.11055
12. Wang, Waldner and Lobell (2022), arXiv preprint 2201.04771 (journal version: Remote Sensing 14(22),
    5738). C26, C34, C35, C42, C43, C46; Introduction, contribution 4 ("Even without seeing any fields in India, a
    model trained on downsampled France imagery can delineate fields in India moderately well") and the
    Section 4.1 ("the largest fields can be delineated even with Sentinel-2 imagery"), checked
    against the PDF text 2026-12-02. https://arxiv.org/pdf/2201.04771
13. DigiFarm, ESA Business Applications project page (vendor statement). C27. https://business.esa.int/projects/digifarm
14. Regrow, selecting fields from the map (vendor). C29 (re-checked 2026-12-02). https://www.regrow.ag/post/select-your-fields-from-the-map
15. EarthDaily Agro, field boundaries documentation (vendor). C30 (re-checked 2026-12-02: no hand
    drawing mentioned). https://docs.earthdaily.com/agro/digital_ag/Field_boundaries/
16. Fields of The World (FTW) paper, arXiv version 2409.16252v2. C39, C40, C47. https://arxiv.org/html/2409.16252v2
17. Estes et al. (2024), arXiv preprint 2412.18483. C38, C45 (190 overlapping assignments and the 74%
    binary figure re-checked 2026-12-02). https://arxiv.org/html/2412.18483v1
18. Kerner et al. (2024), arXiv preprint 2404.00179. C48. https://arxiv.org/html/2404.00179v1
19. The Nature Conservancy, agricultural land management carbon guide. C50, C51. https://www.nature.org/content/dam/tnc/nature/en/documents/c/m/CM-TNC-Agricultural-Land-Management-Decoder.pdf
20. Agreena, the importance of data verification. C52 (re-checked 2026-12-02: overlap means a new
    boundary overlapping fields already in the programme). https://agreena.com/news/the-importance-of-data-verification/
21. CGAP brief (2018), using satellite data to scale smallholder agricultural insurance. C53. https://www.cgap.org/research/publication/using-satellite-data-to-scale-smallholder-agricultural-insurance

**Project documents**

- [P1] `docs/design/build-spec-full.md` Section 9.1, the C1 statement (Phase 0 check, France validation,
  reference parcels used as an oracle to define neighbouring pairs).

## 9. Review objections not adopted

Not adopted: none. Every fatal, major and minor objection was adopted.

### Adopted with changed wording

These were adopted with wording that differs from the reviewer's text:

- **Fatal, "fixed before any score" (§4).** Adopted; R12 added to the cited rows, with a clause that
  the Amean row (two of the three Holm contrasts) was restored after the Phase 0 check, as spec
  Section 6.4 records.
- **Fatal, test-split touches (§6).** Adopted with three corrections from the record. Only four of the
  seven chips touched are excluded; the three sized-only images stay in the test set, one French, and
  this is now said. Timing checked against the worklog: R01 to R07 were research-sweep reads and R08 a
  Phase 0 review, so the claim says "before the test protocol was coded" and names the later review.
  "Listed in Limits" became "the label-touch log and the report's Limits", because design Limits item 8
  lists only five reads.
- **Major, "every other constant" (§6).** Adopted as a list of exceptions, and the extension's triggers
  were added: spec Section 0 says they too were fixed after the rehearsal; only the values predate it.
- **Major, configuration counts (§6).** Adopted. The placeholders are [K0] and [K1], not [C0] and [C1],
  so they cannot be confused with caveat C1.
- **Minor, area monitoring (§2.1).** Adopted without "on parcels": the EUSPA sentence (C19) does not
  mention parcels, and C10 is about which conditions can be monitored.
- **Minor, repetition (§1, §3).** Adopted; the bootstrap mechanics are one sentence pointing to build
  spec Section 9.3.
- **Minor, insurers (§2.3).** Insurers dropped from the who line and title; the CGAP sentence kept as
  the counter-pointer.
- **Major, one-minute test.** Adopted; the row glossary runs to five bullets plus the object F1
  definition, because the four tiers of rows need more than five one-liners.
- **Title.** Adopted, with "French" added (project rule 3: easy fields prove the pipeline).
- **Major, label-free motivation (§1).** The reviewer's two fixes for §1 were merged into one
  question, the one H1 tests, so §1 does not pose an untested broader question.
- **Minor, masked scoring (§3).** Adopted, and reworded so it matches the verdict rule: unmasked
  scoring can decide the H1 verdict, so it is not only a check.
- **Minor, smallholder resolution (§2.4).** Adopted; "the largest Indian fields" replaces "the largest
  such fields", which matches Wang et al. Section 4.1.
- **Citations.** Wang et al.'s zero-shot sentence is in the Introduction's list of contributions (item
  4), not in Results; the tag says so. Sources 3, 4, 9 and 14 were re-fetched for the changed wording.
