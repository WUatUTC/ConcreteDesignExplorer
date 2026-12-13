# Concrete Design Explorer

An open, lightweight **Streamlit application for interactive learning and exploration** of reinforced-concrete beam flexure and one-way shear. Its educational topics align with James K. Wight's *Reinforced Concrete: Mechanics and Design*, 8th edition, and it implements **selected ACI 318-19 provisions** in a separate, testable Python calculation engine.

**Not a code-complete design tool. Do not use for real-world structural design, permitting, or professional signoff.** No external AI service, database, payment method, or student login is needed.


## Beam Shear — learning laboratory (ACI 318-19)

The sidebar now has two clearly separated tools: **Shear analysis** (`/beam-shear`, preserving the old link) checks **existing** stirrups, and **Shear design** (`/beam-shear-design`) guides students in **selecting** vertical stirrups for a studied factored shear demand. Both support simply supported and continuous beams or accept a known factored shear at one section. These are learning tools, **not professional design software**.

- **Simply supported beam:** exact signed shear envelope for uniform dead load plus a moving uniformly distributed live-load boundary, as used in the Chapter 6 teaching example. Includes the 1.4D case.
- **Continuous beam (2–4 spans):** a transparent linear-elastic Euler–Bernoulli beam-stiffness model, vertical supports, and rotational continuity. The default **influence-line moving-uniform-live-load envelope** applies live load on the positive or negative portions of the shear influence line, even within a single span. The earlier independent **whole-span patterns** (all 2ⁿ combinations) remain as a dashed-line comparison. Relative EI can be varied for learning. It does **not** represent the rotations of a full beam–column frame.
- **Shear analysis:** enter an existing stirrup bar, leg count, and spacing (or no stirrups). Inspect the ACI 318-19 Table 22.5.5.1(a), (b), or (c) `Vc` branch selected from *actual* `Av/s`, nominal `Vc`, steel `Vs`, reduced `φVn`, and separate strength/minimum-stirrup/spacing checks. Compare the existing capacity to the signed shear-force envelope.
- **Shear design:** compare #3–#5 vertical stirrups with 2–6 legs and maximum spacings rounded **down** by 0.5 in. Select an alternative and choose **1, 2, or 3 stirrup spacing zones from each support toward the span midpoint**. The app places illustrative stirrups with explicit shared transition bars, draws the spacing zones in the beam elevation, and overlays stepped `±φVn` plateaus on the moving-live-load shear envelope. It evaluates local zone demands using the sampled shear envelope and selected ACI strength, minimum steel, and leg/longitudinal spacing limits. It is not a professional stirrup detailing optimizer or approval.
- **Beam and load diagrams:** support geometry and individual uniform dead/live loads are drawn for all spans. Students can select an illustrated factored loading pattern, while the shear envelope always considers all included combinations. The exact simply supported moving-load envelope is retained; continuous beams now use influence-line-based partial-span loading for their governing envelope. The old whole-span patterns are displayed as a comparison, not substituted for critical moving loading.
- **Moving-load influence-line explorer:** choose any shear section, inspect its unit-load influence line and positive/negative critical live-load regions, and see a beam loading sketch for either shear extreme. A cubic influence-line integral computes each moving-uniform-live-load contribution.
- **Shear envelopes and strength comparison:** interactive curves show positive and negative signed shear demand, whole-span-pattern comparison curves for continuous beams, critical-station guides, and dashed selected `±φVn` capacities (constant for analysis; stepped by local support-to-midspan zones in design).
- **Support-face discussion:** the user must affirm all ACI §9.4.3.2 conditions before replacing face demand with demand at `d` inward. Simply supported support-face coordinate is measured from the support center.
- **Instructional questions:** students predict the effect of stirrup spacing, effective depth, minimum reinforcement rules, and load patterns before using the visualizations.

**Moving-load scope:** this app models a **uniformly distributed reducible live load** placed over adverse influence-line regions, **not moving concentrated vehicle/axle loads**, nonuniform lane loading, or generalized load combinations. The influence lines use constant elastic EI within each span and freely rotating vertical supports. Changing reinforcement along a real continuous beam can alter effective depth and stiffness and requires separate member checks. **Zone selection is instructional:** the local envelope is sampled at 97 locations per half-span, with 1–3 zones chosen using 12 candidate subintervals and a simple `zone length / nominal spacing` indicator. Intervals are kept nondecreasing in spacing away from each support; 0.5-in spacing rounding is downward. The two half-spans are designed independently, so a continuous beam may display more than three distinct values across all spans. When an ACI spacing cap governs, two or three zones can legitimately share the same nominal spacing. The sketched first-bar half-spacing and transition locations are illustrative conventions, **not approval of stirrup anchorage, support transfer, or placement per code**. Minimum stirrups are retained through the illustrated spans, even if omission might be permissible in some regions.

**Assumptions and exclusions:** ordinary nonprestressed, prismatic beam; US customary units; `2.5 <= f'c <= 10 ksi`; ordinary bar stirrups `fyt <= 60 ksi`; rectangular gross area `Ag = bw h`; input longitudinal `As` is the *effective* tension steel at the checked region (top bars for hogging moments). T-beams use web width in shear and a rectangular idealization of `Ag`; for an actual T-section with axial force, the gross-area assumption must be corrected externally. The default `Nu = 0` is constant along the member, not a load-combination envelope. No-point-load or other loading options, torsion, special seismic detailing, deep beams, prestressing, cracked-section EI, full frame effects, anchorage, cutoff requirements, and final stirrup distribution are not automated. **Never use these outputs as construction documents or an approved member design.**

### Verification examples

With `bw=12 in`, `h=23 in`, `d=20 in`, `As=3 in²`, `f'c=4 ksi`, `fyt=60 ksi`:

- No stirrups: `Vc ≈ 23.010 kip`, `φVc ≈ 17.258 kip`. The ordinary-beam minimum stirrup trigger is approximately `11.384 kip`. Therefore 10-kip demand passes both no-stirrup tests; 14-kip demand passes concrete strength alone but **does not** meet the minimum-stirrup exemption criterion.
- Two-legged #3 at 10 in: `Av = 0.22 in²`, `Vc ≈ 30.358 kip` (branch a), `Vs = 26.40 kip`, `φVn ≈ 42.568 kip` for a demand of 40 kip. Twelve-inch longitudinal spacing gives `φVn ≈ 39.268 kip` and exceeds the 10-inch along-beam limit.

For the lecture's 30-ft simply supported example, `D=1.3 kip/ft`, `L=1.6 kip/ft`, support face at 3 in from center, and `d=23.5 in`, the exact positive critical shear is `Vu ≈ 52.9097 kip`. This matches the revised lecture notes, not the older approximate straight-chord envelope.

Tests: `pytest -q` (all flexural, shear, and influence-line moving-loading tests).


## Included now

- **Flexural analysis:** singly and doubly reinforced rectangular beams; positive-moment flanged T-beams, with both Whitney-block cases; general strain-compatible steel stress calculation and φ classification. Rectangular sections support either positive or negative moment (top or bottom tension steel).
- **Interactive cross sections and what-if plots:** experiment with steel area, neutral axis, strength factor, strength and extreme tension strain. Section diagrams show actual mixed-size bar positions, reinforcement centroid and compression block for discrete layouts.
- **Design with known b and h:** manually configure one or two tension layers, with two bar-size groups (size and count) in each layer. Recalculate area-weighted reinforcement centroid, effective depth, individual layer steel strains, extreme-layer tension strain, and flexural strength for both moment signs. Automatic one-layer uniform-size suggestions remain available (#4 through #11, 2–12 bars).
- **Separate Shear analysis and Shear design pages:** beam elevation with applied loads, signed shear-force envelopes for simple/continuous beams, existing-reinforcement checks, and illustrative 1–3-zone-per-half-span stirrup elevations, annotated zone limits, and stepped strength overlays. Both pages retain the same deterministic ACI 318-19 teaching calculation engine.
- **Preliminary beam dimensions unknown:** initial strain method (default εt=0.0075) and b/d heuristic, followed by detailed rebar selection/verification for a one-layer section.
- **Doubly reinforced design:** optional fixed **compression-face** reinforcement (top for positive moment, bottom for negative), with up to two bar-size groups in one compression layer. This is not a complete unconstrained doubly reinforced section design algorithm.
- Self-contained prediction prompts and explanation of intermediate calculations. No scores are collected.
- Icon-labeled sidebar page links, a public overview page, and clearly grouped input, result, and visualization cards. Public footer credits Dr. Wu at UT Chattanooga.

## Run locally

Requires Python 3.10 or newer.

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

To run numerical verification tests:

```bash
pip install pytest
python -m pytest -q
```

## Deploy for free using Streamlit Community Cloud

1. Create a **new GitHub repository** and push the **contents** of this project folder to it (do not upload student records, the instructor's copyrighted slides, or secrets).
2. Open https://share.streamlit.io/ and sign in with GitHub.
3. Select **Create app**, then your repository, branch (`main`), and entrypoint **`app.py`**.
4. Choose your app URL and deploy. Community Cloud installs `requirements.txt` automatically.
5. Share the URL directly or link it from a learning-management system. Test simultaneous usage before using it in a classroom.

Community Cloud offers free hosting for small apps, subject to resource limits, sleep after inactivity, and applicable policies. This prototype stores no student names or grades. No textbook or lecture files are included or needed for deployment.

## Selected engineering assumptions and boundaries

- US customary: **in, ksi, kips, kip-ft**; normalweight nonprestressed concrete, rectangular positive and negative bending, one or two tension layers, εcu=0.003, steel stress ±fy, Es default 29,000 ksi. Strength is computed by **bisection of force equilibrium** using each individual bar layer depth. The software uses the area-weighted tension centroid for d and the most distant tension layer for εt and φ.
- β₁ per ACI 318-19 Table 22.2.2.4.3.
- φ per ACI Table 21.2.2, tension-controlled when εt ≥ εty + 0.003 (also the nonprestressed beam design condition in §9.3.3.1). Transitional/compression-control results are shown for pedagogical analysis, **not as acceptable beam designs**.
- As,min per §9.6.1.2; the §9.6.1.3 possible exception is **not** evaluated.
- Horizontal clear spacing for each layer uses §25.2.1: at least the greatest of 1 in, nominal diameter, or 4/3 nominal maximum aggregate size. Two-layer bars are vertically aligned over lower-layer bars where practical, with code minimum vertical clearance 1 in (§25.2.2); this app additionally requires clear vertical spacing at least the **largest nominal bar diameter** as a conservative instructional rule. Cover is entered to the outer stirrup; each layer uses a common centerline based on the largest bar diameter in that layer. Invalid spacing / alignment is flagged and disqualifies the limited design check.
- For T-beams, the user provides a previously verified effective bf; §6.3.2.1 is **not implemented**. Positive moment and flange in compression only.
- Simplified treatment of compression steel accounts for net compression within the Whitney block. If the compression-side bars enter tension, the analysis flags it; the designer must reconsider modeling.
- Beyond the limited shear learning module, **not checked:** general load combinations, arbitrary concentrated-load patterns, lateral frame analysis, anchorage/development, full shear detailing, torsion, deflection and serviceability, service-load crack-control spacing, exposure/cover compliance, seismic provisions, bar curtailment, stability, full column/bar-cage detailing, or code edition updates.
- Notation and simplified instructional assumptions may differ from practice-specific requirements. Always consult the official code.

## File structure

```
app.py                     Public Streamlit user interface and multipage navigation
concrete/aci318.py         Material factors, nominal bars and selected code limits
concrete/layout.py         Mixed-bar arrangement, weighted centroids, layer spacing and bar positions
concrete/flexure.py        Pure-Python strain-compatible flexural analysis
concrete/design.py         Trial sizing + one-layer rebar selections
concrete/visuals.py        Original, interactive Plotly drawings
concrete/shear.py          Selected ACI 318-19 sectional one-way shear formulas
concrete/beam_shear.py     Simple/continuous shear envelopes and elastic shear influence-line integration
concrete/shear_layout.py  Legacy uniform-per-span illustration (retained for regression tests)
concrete/shear_zones.py   One-to-three per-half-span zone selection, physical stirrup locations and checks
concrete/shear_visuals.py Original Plotly load, shear-envelope, and reinforcement drawings
pages/shear_workflows.py   Separate Shear analysis and Shear design page workflows
tests/                     Numerical verification checks
.streamlit/config.toml     Basic theme
requirements.txt
```

## Expansion roadmap

- Complete doubly reinforced beam design including optimized compression steel and full multidirectional detailing.
- T-beam design, one-way slabs, effective flange width, serviceability and reinforcement detailing.
- Expand shear learning to manual transition placement, flexible point loads, and further member-level checks; then column P–M interaction.
- Optional **AI Socratic tutor** (separate configuration; must not be the design calculation authority).

## References

- James K. Wight, *Reinforced Concrete: Mechanics and Design*, 8th edition, Pearson.
- ACI, *Building Code Requirements for Structural Concrete (ACI 318-19)*. Consult a properly licensed copy of the code for complete requirements.

Developed by Dr. Wu @ UT Chattanooga. The application provides original instructional diagrams and simplified workflows; no copyrighted textbook or code pages are redistributed. It does not implement every topic, example, or requirement from either reference.

## Structural Analysis — RC beam moment explorer

**New teaching page:** `/beam-moment-analysis` (sidebar **Structural analysis**). Students can study **maximum factored positive and negative bending moments** for two to four continuous spans under gravity loads. It is intentionally separate from the flexural **section-strength** analysis and **beam design** tools, which calculate capacities rather than the force demands.

- **Original built-in example:** 26–30–28 ft, 12×26-in beam, 16×16-in columns, 6-in slab, 21-ft total tributary width, 25-psf superimposed dead load and 60-psf live load. This is **not** the assigned Wight textbook exercise or its published solution. All inputs are adjustable.
- **Floor loading:** estimate the slab self-weight, beam-web *drop beneath the slab* (avoids counting the slab-concrete volume twice), superimposed dead load and floor live load. Alternatively enter dead and live **beam line loads** independently by span. Users must verify tributary load paths and other loads before engineering interpretation.
- **Elastic continuous-beam stiffness model:** linear Euler–Bernoulli members with vertical joint translations restrained. Adjacent spans share joint rotations. Column restraint may be omitted, or approximated by rotational springs for upper and lower columns; the latter assume no sway and prescribed far-end rotation conditions (fixed or pinned). Change EI factors and column stiffness to observe redistribution. This is **not** a plane-frame analysis, full structural model, or reinforcement design calculation.
- **Loads and moment envelopes:** 1.4D plus all `2^n` combinations of whole-span on/off live load in 1.2D+1.6L. Display an applied-load diagram, the selected moment curve and the min/max envelope. A table reports positive moments at midspan and maximum positive moments in each *clear span*, plus the most negative moments at the **actual left and right support faces**, with the governing load patterns and downloadable CSV.
- **Approximate ACI coefficients for comparison:** selected ACI 318-19 §6.5.2 approximate moments are evaluated **only** after §6.5.1 applicability checks, and only in the limited supported cases (integral column joints, common spanwise D/L and EI). Display a side-by-side ACI-versus-elastic table. This is an explanatory comparison, not a claim that the approximate moments must equal an exact frame solution.
- **Optional influence lines:** select a moment section and visualize its influence line; see the difference between whole-span patterns and a *moving uniformly distributed live load* placed over positive/negative influence regions. The primary structural-analysis results retain whole-span patterns for clarity. Point-load/axle vehicles, frame lateral effects, and realistic cracked stiffness are **not** modeled.

ACI reference: §6.5.1 applicability, Table 6.5.2 approximate moments, and Chapter 5 gravity load factors (subject to current code scope and governing loading standard). Complete frame-modeling, pattern-loading, deflection, column moment, redistribution, development, and capacity checks remain out of scope. Students should defend modeling assumptions and verify the computed section moments with hand calculations or another trusted model.

### New module files

```
concrete/moment_frame.py       Linear continuous-beam FE gravity patterns and column rotational springs
concrete/moment_aci.py         Conditional ACI §6.5 approximate-moment comparison
concrete/moment_influence.py   Moving uniform live-load moment influence lines
concrete/moment_visuals.py     Original loading, moment-envelope and influence-line diagrams
pages/moment_workflows.py     Structural Analysis classroom page
 tests/test_moment_analysis.py  Numerical, geometry, UI-route and influence-line regressions
```