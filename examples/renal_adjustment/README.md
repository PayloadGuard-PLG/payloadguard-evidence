# Renal Function Dose Adjustment — Audit-Trail Record

Second, independent proof-of-concept for the PayloadGuard evidence
layer: staging renal function (GFR/CrCl), selecting which formula
governs a given patient, and adjusting a drug dose ceiling accordingly —
verified with the same Gate C1–C6 Dafny/Z3 pipeline built for
`dosage_calculator/`, on a UK-jurisdiction clinical example (MHRA,
KDIGO, NICE) chosen specifically to stress lookup-table and
conditional-branching logic, not just arithmetic clamping.

This file is the fixed audit-trail record — source citations,
interpretive-call caveats, and dated amendments. For **current, living
status** (what's built vs. open, the concrete next step), see
`PHASE1_PLAN.md` and the repository root's `HANDOFF.md`; this file
doesn't duplicate that and isn't kept in lockstep with it turn by turn.

## Source documents

| Document | Role |
|---|---|
| MHRA Drug Safety Update, vol. 13, issue 3 (Oct 2019), "Prescribing medicines in renal impairment" | Formula-selection rule (REQ-RENAL-2) and its BMI boundary; AKI reassessment caveat (REQ-RENAL-6). Verified by direct fetch, `sources/mhra-renal-formula-selection-2019.md`. |
| KDIGO 2024 Clinical Practice Guideline for CKD, *Kidney International* (2024) 105(Suppl 4S) | GFR staging categories (REQ-RENAL-1), rounding convention (REQ-RENAL-1a), Cockcroft-Gault reliability limitations (REQ-RENAL-3), BSA de-normalization practice point (REQ-RENAL-7). Archived verbatim as `sources/KDIGO-2024-CKD-Guideline.pdf`; extract and citations in `sources/kdigo-2024-gfr-staging.md`. |
| NICE NG203, "Chronic kidney disease: assessment and management" | eGFR equation choice (CKD-EPI, no version mandated) and pre-test preparation; cited to correct a fabricated citation, see Amendment below. Verified by direct fetch. |
| Cockcroft DW, Gault MH (1976), *Nephron* 16(1):31-41, PMID 1244564 | Original CrCl formula, independently verified against a peer-reviewed secondary source (full text not machine-extractable from 1976 PubMed record). `sources/ckd-epi-2021-and-cockcroft-gault-verification.md`. |
| Inker LA et al. (2021), *NEJM* 385(19):1737-1749, PMID 34554658 | 2021 CKD-EPI creatinine and creatinine-cystatin-C eGFR equations (race-free). Verified against the National Kidney Foundation's own published equations. `sources/ckd-epi-2021-and-cockcroft-gault-verification.md`. |

## Requirement-to-source mapping

| ID | Requirement | Built? |
|---|---|---|
| `REQ-RENAL-1` | GFR category assignment (G1–G5), eGFRcr default | `GStage` — proven |
| `REQ-RENAL-1a` | Round-to-nearest-whole-number before staging | `RoundHalfUp` — proven |
| `REQ-RENAL-2` | Formula selection (eGFR vs. Cockcroft-Gault), five trigger conditions | `SelectFormula` — proven |
| `REQ-RENAL-3` | Cockcroft-Gault unreliable under obesity/oedema — flag, don't silently compute | Prose only — not yet a Dafny signature |
| `REQ-RENAL-4` | Fail-safe on missing/invalid renal-function data | Prose only — not yet a Dafny signature |
| `REQ-RENAL-5` | Bound composition against `dosage.dfy`'s existing ceiling | `ComposedCeiling` — proven |
| `REQ-RENAL-6` | AKI reassessment flag (absorbs REQ-RENAL-3's original "unstable renal function" half — see Amendment below) | Prose only — not yet a Dafny signature |
| `REQ-RENAL-7` | BSA-nonindexed eGFR for narrow-therapeutic-index drugs at extremes of body weight | Prose only — not yet a Dafny signature |
| `REQ-RENAL-8` | Drug-classification flags are caller-supplied, not computed | `SelectFormula`'s parameters — proven correct given the flags; flag provenance itself is out of scope, see Open Questions |
| *(unnumbered, Gate 1c Finding 1)* | CrCl/eGFR numeric value computation from raw patient data | Cockcroft-Gault: `CockcroftGaultCrClMlPerMin` — proven. CKD-EPI eGFR: caller-supplied, see Open Questions. |

Full requirement text and per-row source page citations:
`PHASE1_PLAN.md`'s requirements table.

## Interpretive-call caveats

1. **`RoundHalfUp`'s tie-break direction (round-half-*up*) is a named
   design decision, not a KDIGO rule.** KDIGO requires rounding to the
   nearest whole number but states no tie-breaking method; industry
   guidance (Miller et al., *Clin Chem* 2022;68(4):511-520, PMID
   34918062) explicitly defers this to each laboratory's own software.
   Originally miswritten as "KDIGO's own convention" — caught and
   corrected 2026-07-09, see the amendment below. The rounding *body*
   never changed, only the sourcing claim about it.
2. **`GStage` must never be called on a Cockcroft-Gault CrCl value.**
   CrCl isn't BSA-normalized and isn't clinically staged G1–G5 the way
   eGFR is — a category error, not just a units mismatch. Enforced at
   the type level (`AssessRenalFunction`'s tagged-union return type),
   not left as a calling convention a future caller has to remember.
3. **The Cockcroft-Gault CrCl formula uses the unrounded exact
   unit-conversion fraction (88.4/72), not the commonly-quoted rounded
   1.23 (male) / 1.04 (female) multiplier.** Earlier notes in this
   project called those "MHRA's constants" — a direct re-fetch of the
   MHRA source page found MHRA states no formula or numeric constant at
   all. The 1.23/1.04 figures are ordinary clinical-chemistry unit
   conversion, not an MHRA-specific number; see the amendment below and
   `sources/mhra-renal-formula-selection-2019.md`'s own 2026-07-09
   amendment.
4. **Per-drug numeric dose-reduction factors are an explicit non-goal**
   of this gate — BNF/SPC/Renal Drug Handbook disagree at the
   individual-drug level. The proof establishes correct, bounded
   *application* of a supplied factor, mirroring how `dosage.dfy`
   treats `maxSafeDoseMgPerHr` as a parameter, not a baked-in constant.
5. **Paediatric renal dosing is out of scope** — no free UK paediatric
   renal-dosing standard exists at the level of the adult sources used
   here.

## Amendment 2026-07-08 — Gate 1c Finding 2 resolved by redesign

Independent review found `GStage`'s eGFR-only applicability (caveat 2,
above) was an unstated assumption, not an enforced one. Resolved by
introducing `AssessRenalFunction` as the sole entry point permitted to
call `GStage`, with a tagged-union return type (`EGFRAssessment` vs.
`CrClAssessment`) making the category error a type-level impossibility.
Verified against real Dafny 4.11.0: 11/11, 0 errors at the time. Full
trace, including the NHS SPS worked example (80yo male, 60kg, creatinine
120 µmol/L; eGFR 53 vs. CrCl 37, a ~30% divergence) that motivated the
finding: `GATE_1C_AUDIT.md`.

## Amendment 2026-07-09 — RoundHalfUp's tie-break sourcing corrected

Direct challenge on Gate C6's sign-off review surfaced a
self-inconsistent overclaim (caveat 1, above): the round-half-up
tie-break had been presented as "KDIGO's own convention" in the same
paragraph that also stated KDIGO specifies no tie-breaking method at
all. Corrected in `sources/kdigo-2024-gfr-staging.md`, `gate_c1_sketch.md`,
and `renal_adjustment.dfy`'s header comment — no code change,
`RoundHalfUp`'s body was never wrong, only its sourcing claim. Full
detail: `KNOWN_LIMITATIONS.md`'s 2026-07-09 correction entry.

## Amendment 2026-07-09 — Gate C4 found and fixed two real under-constrained postconditions

Spec-Testing Proofs (IronSpec methodology) predicted, then confirmed for
real, that `ComposedCeiling` and `AssessRenalFunction`'s original
postconditions bounded their results without pinning them exactly — a
function returning a constant would have satisfied the original
`ensures` clauses just as well as the real implementation. REJECT lemmas
assuming a wrong candidate value genuinely **failed to verify**
(`renal_adjustment_stp_suite_against_underconstrained.dfy`, `0 verified,
4 errors`) against the preserved pre-fix spec
(`renal_adjustment_underconstrained.dfy`, kept verbatim as an honesty
exhibit). Fixed with pinning `ensures` clauses mirroring `ExpectedDose`'s
role in `dosage.dfy`. Re-verified clean; full STP suite passed at 44
lemmas at that point. Full detail: `gate_c4_stp_plan.md`,
`nl_confirmation_renal_adjustment_dfy.md`'s amendment section.

## Amendment 2026-07-09 — Gate 1c Finding 1 closed for Cockcroft-Gault; CKD-EPI eGFR confirmed not a scope choice

Steven's scope decision: build whatever the toolchain can actually
prove, defer whatever it can't — "if we have to tie to specific software
then if we physically cannot at the moment, then the choice is made for
us." `CockcroftGaultCrClMlPerMin` (small linear arithmetic, self-pinning
`ensures`) and `AssessRenalFunctionFromInputs` (end-to-end
orchestration: selects the formula, computes CrCl on the Cockcroft-Gault
branch, still takes a caller-supplied value on the eGFR branch) added to
`renal_adjustment.dfy` — `7 verified, 0 errors` (up from 5), STP-covered
with real ACCEPT/REJECT lemmas (`52 verified, 0 errors`, up from 44).
**CKD-EPI eGFR remains caller-supplied, confirmed as a genuine Dafny/Z3
expressiveness gap** (real-valued fractional exponents on a variable
base — `Scr^-1.200`, `Scr^-0.302`, etc.), not a preference; a proposed
lookup-table workaround was evaluated and found to relocate, not
eliminate, the trust boundary.

Implementing this first required re-fetching the MHRA and NICE NG203
source pages directly (due for a "still resolve to the same content"
re-check) — both confirmed unchanged since 2026-07-08, surfacing caveat
3 above along the way: MHRA's page states no Cockcroft-Gault formula or
constants, contrary to how earlier notes had characterized it. Full
detail: `GATE_1C_AUDIT.md`'s 2026-07-09 addendum,
`sources/mhra-renal-formula-selection-2019.md`'s amendment,
`KNOWN_LIMITATIONS.md`.

A second, unrelated real gap surfaced building this: `evidence/dafny_nl_summary.py`
correctly refused to summarize `AssessRenalFunctionFromInputs` on first
attempt because its `ensures` clauses were the first multi-line ones
ever written in this repo's Dafny specs. Fixed by reformatting to this
file's existing single-line convention (my own formatting slip, not a
genuine spec need), not by extending the tool. Named as a permanent
tooling constraint in `KNOWN_LIMITATIONS.md`.

## Amendment 2026-07-09 — Gate C3 (spec lint) built: all seven functions pass vector 1, five have expected vector 2 warnings

Applied `evidence/dafny_spec_lint.py`'s existing vectors 1-2 to every
function. **Vector 1 (vacuous preconditions):** all seven `sat` — no
function's `requires` clauses are vacuous. Found and fixed a real gap
applying this: `check_precondition_satisfiability` used to build a Z3
symbol for every declared parameter regardless of use, so
`AssessRenalFunction(formula: Formula, renalFunctionValue: real)`
refused outright on its `Formula`-typed parameter even though the one
`requires` clause never mentions it. Fixed to only model referenced
parameters — a referenced unsupported-type parameter still refuses,
unchanged. **Vector 2 (weak postconditions, heuristic):** unlike
`dosage.dfy` (zero warnings — its ensures clauses never use `==>`),
five of seven functions here genuinely use one-way implications for
exhaustive branch dispatch (16 warnings total) — expected, not a
regression: every one of these clauses is independently STP-covered by
Gate C4's ACCEPT/REJECT lemmas, a stronger, proof-based check than this
heuristic lint provides alone. Full detail and exact counts:
`tests/test_renal_adjustment_spec_lint.py`.

## Amendment 2026-07-09 / accuracy pass 2026-07-19 — Gate C5 (mutation testing): 504 mutants, 53 explained survivors, one named engine gap

Ran the full ROR/LOR/AOR/LVR/COI suite independently against all seven
functions (`examples/renal_adjustment/run_mutation_suite_renal.py`).
Current committed figures, after the 2026-07-19 accuracy pass described
below: **504 mutants, real-verified against Dafny 4.11.0 — 294 killed,
147 filtered before verification, 53 survived, 10 unclassifiable.**

**2026-07-19 accuracy pass (two mechanisms + two spec tightenings):**

- **Automated caller-isolation** (`evidence/dafny_isolate.py`). Every
  mutant is now verified against the mutated function *in isolation* —
  its own transitive callees and datatypes, never its callers — so a
  kill is attributable to the function's own contract. Whole-file
  verification had over-reported kills: `RoundHalfUp`'s `requires x >=
  0.0` widenings scored KILLED whole-file, but the error was inside
  `AssessRenalFunction` (a caller), not `RoundHalfUp` itself.
- **LVR generator fixes 4a/4b** (`evidence/dafny_mutate.py`). The former
  "`blocked_lvr_clause_literal`" outcome is gone: arithmetic-embedded
  ensures literals (`RoundHalfUp`'s `0.5`; `CockcroftGaultCrClMlPerMin`'s
  `140`/`88.4`/`72.0`/`0.85`) now get real LVR coverage, and a
  latent false-pass (a literal comparison-adjacent on one side but
  arithmetic-adjacent on the other, formerly mis-filtered as trivial)
  is closed.
- **Two spec tightenings** making previously-non-load-bearing
  preconditions load-bearing: `ensures RoundHalfUp(x) >= 0` and
  `ensures ComposedCeiling(...) > 0.0`. With these, the precondition
  mutants of both functions (formerly confounded-KILLED or honestly
  survived) now kill for the right reason — at the function's own
  contract, in isolation.

Two long-standing engine facts unchanged: the tokenizer's `DOT`/
`QUESTION` support and the int-vs-real literal-typing fix (both
2026-07-09), and the one remaining named gap —

- **Named, not fixed — SelectFormula's flat `||` chain:** mutating any
  one `||` to `&&` in its six-term, unparenthesized ensures antecedent
  produces Dafny's own genuine "Ambiguous use of && and ||" parser
  rejection, which needs real new engineering (grouping same-paren-depth
  `&&`/`||` runs). Recorded as `unclassifiable` (10 mutants, all
  SelectFormula/LOR).

**All 53 survivors are explained, not an undifferentiated pile** — four
named categories, each locked in by `tests/test_renal_mutation_report.py`:

1. **33 survivors** — ROR/LVR mutations narrowing a one-way `==>`
   clause's antecedent (e.g. `roundedEgfr >= 90` → `roundedEgfr == 90`).
   A narrower antecedent's true-set is always a subset of the original's,
   so these can *never* be killed regardless of whether the spec is
   tight — a structural blind spot against guard-style clauses, not a
   proof gap. Gate C4's STP suite pins these boundaries.
2. **17 survivors** — `requires`-clause weakenings not proof-necessary
   for the ensures currently established. Note what is *no longer* here:
   `ComposedCeiling`'s and `RoundHalfUp`'s qualitative precondition
   weakenings, which the two tightenings above moved from survived (or
   confounded-killed) to legitimately killed. What remains is genuinely
   not load-bearing — `RoundHalfUp`'s LVR-scale `x >= -0.01` (its output
   is still `0` on `[-0.01, 0)`) and `CockcroftGaultCrClMlPerMin`'s
   lower-bound-on-`ageYears` weakenings (its arithmetic holds for any
   int; only the `< 140` upper bound is proof-necessary).
3. **1 survivor** — `RoundHalfUp`'s self-referential ensures clause
   survives an AOR `-` → `*` substitution for a coincidental numeric
   reason; its exact integer output is independently pinned by Gate C4.
4. **2 survivors** — `RoundHalfUp`'s ensures-LVR rounding-tolerance
   widenings (`0.5 → 0.51`, now generated by the fixed LVR locator): a
   looser tolerance still holds for the exact round-half-up body. Sound
   consequence, exact value pinned by Gate C4.

## Amendment 2026-07-10 — the CKD-EPI/Dafny expressiveness claim, actually tested

Before Gate C6 sign-off, a direct challenge: can this repo actually
*claim* "eGFR caller-supplied because Dafny/Z3 can't express it," or has
that only ever been asserted as plausible reasoning? Checked, and it
had only ever been asserted — the 2026-07-09 amendment above said
"confirmed," but that confirmation was circular between `GATE_1C_AUDIT.md`
and `sources/ckd-epi-2021-and-cockcroft-gault-verification.md`, each
deferring to the other, neither containing a real test.

Tested for real with two committed probes
(`run_verify_pow_probes.py`): `dafny_pow_expressiveness_probe.dfy`
writes CKD-EPI's `min(Scr/κ, 1)^α` shape directly — Dafny has no
real-exponentiation primitive at all (`unresolved identifier: Pow`).
`dafny_pow_axiom_trap_probe.dfy` tests the obvious workaround —
declaring `Pow` an unproven axiom — which verifies trivially even for a
lemma claiming `Pow` always returns exactly `0.0`, an absurd, wrong
statement (`2 verified, 0 errors`): an axiom that permissive proves
nothing real, a DECLARED assumption wearing PROVEN's clothing, exactly
what Gate C2 exists to refuse structurally.

Both halves of Gate 1c Finding 1's closing claim now rest on real
evidence, not reasoning alone. Full finding: `GATE_1C_AUDIT.md`'s
2026-07-10 addendum.

## Fixture and capture formats

Mirrors `dosage_calculator/`'s discipline: every capture below is the
verbatim output of a real, installed Dafny 4.11.0 / Z3 run — none is
hand-typed.

- **`renal_adjustment.dfy`** — the committed spec, currently seven
  functions (`RoundHalfUp`, `GStage`, `SelectFormula`, `ComposedCeiling`,
  `AssessRenalFunction`, `CockcroftGaultCrClMlPerMin`,
  `AssessRenalFunctionFromInputs`). Captured by `run_verify_renal.py` →
  `raw_dafny_output_renal.txt` / `run_manifest_dafny_renal.json`.
- **`renal_adjustment_underconstrained.dfy`** — Gate C4 honesty exhibit:
  the pre-fix spec, preserved verbatim, never updated after the fix.
- **`renal_adjustment_stp_suite.dfy`** / **`renal_adjustment_stp_suite_against_underconstrained.dfy`**
  — Spec-Testing Proofs. The first passes against the fixed spec; the
  second (same REJECT lemmas, included against the preserved original)
  genuinely fails — both captured for real, not asserted. Runners:
  `run_verify_dafny_stp_suite_renal.py`,
  `run_verify_dafny_stp_suite_against_underconstrained_renal.py`.
- **`nl_confirmation_renal_adjustment_dfy.md`** — Gate C6: plain-English
  summaries generated by `evidence/dafny_nl_summary.py`, presented for
  Steven's sign-off. **Still pending confirmation** as of this writing —
  covers five amendments' worth of change (two Gate C4 fixes, two Gate
  1c Finding 1 additions, plus the original spec) under one outstanding
  decision.
- **`run_mutation_suite_renal.py`** / **`mutation_report_renal.json`/`.md`**
  / **`run_manifest_mutation_renal.json`** — Gate C5: capture runner and
  the real, committed outcome of every one of the 504 mutants above.
- **`gate_c1_sketch.md`**, **`gate_c4_stp_plan.md`**, **`GATE_1C_AUDIT.md`**
  — working documents: signature sketches individually verified before
  composition, hand-derived STP predictions checked before building,
  and the internal-consistency audit that found Findings 1 and 2.
- **`dafny_pow_expressiveness_probe.dfy`** / **`dafny_pow_axiom_trap_probe.dfy`**
  — the empirical test behind "CKD-EPI eGFR can't be expressed in this
  toolchain": no real-exponentiation primitive exists at all, and the
  axiom workaround verifies trivially even for a wrong claim. Runner:
  `run_verify_pow_probes.py` →
  `raw_dafny_output_pow_expressiveness_probe.txt` /
  `raw_dafny_output_pow_axiom_trap_probe.txt`.

## Amendment 2026-07-14 — `RISK_MANAGEMENT_PLAN.md` landed: second real ISO 14971 risk-management-plan artifact in this repo

Mirrors `examples/drug_interaction_checker/RISK_MANAGEMENT_PLAN.md`
(landed the same day, the first such artifact in this repo) — same
template, same ISO 14971:2019 clause citations (already cross-checked
against the real standard's verbatim text there; not re-verified per
device, since the citations describe the standard, not this device).

Landed as `examples/renal_adjustment/RISK_MANAGEMENT_PLAN.md`.
Sections 1, 3, and 6 (scope, review triggers, verification activities)
filled with real, already-committed facts from this repo —
`metadata.a.yaml`'s intended-use text, real Gate C1–C6 evidence
references for the five `PROVEN` requirement rows, honest `GAP` rows
for REQ-RENAL-3/4/6/7 (named, sourced, not yet formalized as Dafny
signatures) and REQ-RENAL-8 (a deliberate, permanent trust boundary
with an open operational question), the current Gate C5
mutation-testing residual (53 survivors, all four explained in
`KNOWN_LIMITATIONS.md`, not silently carried), and Gate C6's closed
status (2026-07-11). Sections 2 and 4 (roles, severity/probability
bands, acceptance matrix) left as explicit `GAP`s, not fabricated — no
clinical SME is assigned yet, matching `metadata.a.yaml`'s own
`classification_rationale` naming the `B` safety classification as
`DECLARED`, not sourced.

**A real, pre-existing staleness bug was found and fixed along the
way**, unrelated to the new document: this file's own "Open questions"
item 4 still said "Gate C6's sign-off is still pending," even though
Gate C6 was confirmed and closed the same day that sentence was
written (2026-07-11). The 2026-07-11 documentation audit (see
`DEVLOG.md`) had fixed the equivalent stale claim in the top-level
`README.md` but missed this per-example copy. Fixed below, in place,
not deleted, per this repo's frozen-record discipline.

## Amendment 2026-07-14 (later) — `HAZARD_REGISTER.md` landed: second real hazard-register artifact in this repo

Direct instruction: "extend to renal adjustments," following the same
"continue with the easiest first" instruction that produced
`dosage_calculator`'s hazard register. This one is a genuinely
different construction, not a copy-paste: `renal_adjustment` has no
published, numbered hazard-analysis source like GIP v1.0 to transcribe
from. Instead, hazard identification is built from two real sources
already in this repo — `metadata.a.yaml`'s nine sourced `REQ-RENAL-*`
requirement IDs (REQ-RENAL-1 through 8, plus sub-requirement
REQ-RENAL-1a), and `GATE_1C_AUDIT.md`'s own hand-trace findings, which
already name concrete failure modes in substance even though they
don't use ISO 14971 vocabulary.

Landed as `examples/renal_adjustment/HAZARD_REGISTER.md`: 8 hazard
entries, one per `REQ-RENAL-*` (including 1a). Two entries draw
directly on Gate 1c's own findings: `HAZ-RENAL-1` incorporates Finding
2 (the real risk that a Cockcroft-Gault CrCl value could be
miscategorized through `GStage` as if it were eGFR — closed by
`AssessRenalFunction`'s type-safety redesign, a type-level
impossibility, not a documented caller convention); `HAZ-RENAL-2`
incorporates Finding 1's still-open half (CKD-EPI eGFR's value
computation remains caller-supplied, backed by the two real `Pow`
probes confirming this is a genuine Dafny/Z3 expressiveness limit, not
a choice — Cockcroft-Gault's own computation is closed and proven).
`HAZ-RENAL-4` (fail-safe on missing/invalid data) is flagged explicitly
as the highest-priority candidate among the four prose-only
requirements, since defaulting to an *unadjusted* full dose is a
fail-open pattern, materially different from the numeric-accuracy
concerns elsewhere in the register — a judgment call named, not
resolved, since prioritization itself belongs to risk-acceptability
policy this register doesn't set. `HAZ-RENAL-5` documents a hazard
this pipeline already caught and closed itself: Gate C4's STP suite
found the original `ComposedCeiling`/`AssessRenalFunction` spec
under-constrained (bounded above by both inputs without being pinned
to either), fixed and re-verified.

An "explicitly out of scope" section (Section 3) distinguishes genuine
exclusions (per-drug dosing tables downstream of the composed ceiling,
input measurement quality, non-renal contraindications, pregnancy/
paediatric formulas) from the four `GAP` rows above, which are in
scope but not yet built — a distinction `dosage_calculator`'s register
didn't need to draw as sharply, since most of GIP's hazard table is
genuinely outside that kernel's job.

Severity, probability, and risk-acceptability evaluation left as
explicit `GAP`s throughout, same discipline as both prior artifacts.
`RISK_MANAGEMENT_PLAN.md` Section 8 updated to reflect that the
register now exists.

## Open questions

Not resolved here — named, not guessed at, per this repo's discipline:

1. **`REQ-RENAL-8` classification-flag provenance.** Who sets
   `SelectFormula`'s caller-supplied boolean flags
   (`isDirectActingOralAnticoagulant`, etc.), by what process (clinician
   form, EHR lookup, static versioned list). The trust boundary itself
   is settled and permanent (the flags are caller-supplied, never proven
   inside the spec); what's open is only the operational process, which
   the proof itself doesn't need resolved. As of 2026-07-11 that process
   data is being actively gathered — the row is deliberately parked as an
   explicit GAP until it's in hand, and will resolve to a DECLARED
   process fact rather than a Dafny proof.
2. **CKD-EPI eGFR computation** remains caller-supplied, not because
   it's unscoped but because it's empirically unprovable in this
   toolchain — see the 2026-07-10 amendment above (`run_verify_pow_probes.py`).
   Revisit only if Dafny/Z3 gains real-valued fractional-exponent
   support, or if a verified lookup-table approach is built with its
   own independent verification against the formula (not assumed correct by
   construction).
3. **Gate C5's two named engine gaps** (SelectFormula's `||`-chain
   ambiguity; the two arithmetic-embedded LVR literals) are real,
   documented tooling limitations, not spec defects — see the Gate C5
   amendment above. Worth real engineering only if a future spec change
   makes them load-bearing in a way Gate C4's STPs don't already cover.
4. **Gate C6's sign-off — RESOLVED, 2026-07-11.** Original claim,
   preserved verbatim rather than deleted, per this repo's frozen-record
   discipline: "Gate C6's sign-off is still pending — the accumulated
   NL-summary document now covers seven amendments' worth of change
   under one outstanding decision. The concrete next step for this
   example." That claim went stale the same day it was written and was
   only caught here during the 2026-07-14 `RISK_MANAGEMENT_PLAN.md`
   documentation ripple — the 2026-07-11 documentation audit fixed the
   equivalent stale claim in the top-level `README.md` but missed this
   per-example copy. Gate C6 was in fact confirmed and closed the same
   day this item was written —
   `nl_confirmation_renal_adjustment_dfy.md`'s "Decision" section,
   **Confirmed, 2026-07-11, by Steven**, against the raw KDIGO/MHRA
   sources directly. All six checkpoints verified; one external
   citation (a "Sheffield and BSW" clinical-calculator source) flagged
   as unverifiable and not relied upon. Left in place above, not
   deleted, per this repo's frozen-record discipline.

## Amendment 2027-01-01 — solver pinning, renal hardening, mutation rerun

Supersedes July renal Gate C5 counts where they conflict. Renal Dafny
re-capture: 7 verified, 0 errors, solver Z3 4.12.1 default selection.
Mutation rerun: **527 mutants — 304 killed, 63 survived, 150 filtered,
10 unclassifiable**. Survivors: 33 antecedent narrowings, 17
non-load-bearing precondition mutations, 1 RoundHalfUp AOR, 2
RoundHalfUp tolerance widenings, 10 proof-assertion mutations from the
four Cockcroft-Gault hardening assertions. Mutation records now carry
source site offsets; mutation manifest records solver fields. Full suite
at this state: **397 passed**; TEST_CATALOG records 371 test functions.
Canonical `PROVEN` is Dafny-only (Z3 solver under Dafny plus Gate C3
precondition check); adapter refuses vacuous 0-verified captures.
Ratification, clinical SME and dosage residual-risk items remain open.
