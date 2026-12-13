# Instructor activity guide — ENCE 3680

This guide uses **Prediction → Exploration → Explanation → Verification**. Canvas remains the LMS; the Streamlit app provides the interactive visualization and deterministic computations.

## Activity A · Reinforcement, strength and ductility (15–20 min)

**Aligns with:** Ch4L1, Ch4L3, Ch4L4 (behavior, Mn, controlled sections).

1. **Predict (2 min):** Given the same concrete section, is more tensile reinforcement always better? Ask students to identify possible changes in flexural strength and ductility.
2. **Explore (5 min):** Open **What-if design studio**; hold b and d fixed while increasing As. Observe Mn, φMn, strain, and transition into non-tension-controlled behavior.
3. **Explain (5 min):** In pairs, explain why adding As shifts the neutral axis and changes the strain distribution. A group should explain how a lower φ can change the preferred design.
4. **Verify (5 min):** Select one point that remains tension-controlled and check by hand using T = As fy, a = T/(0.85 f'c b), εt = .003(d-c)/c, and Mn = T(d-a/2). Discuss when the yield assumption fails.
5. **Exit prompt:** Describe why the highest nominal moment capacity is not automatically the most appropriate member design.

**Assessment suggestion:** Score the explanation and verification in Canvas as short formative work, not automatically in the Streamlit app.

## Activity B · Doubly reinforced sections (15–20 min)

**Aligns with:** Ch4L5; later Ch5L5.

1. In **Flexural analysis**, start with a singly reinforced beam and note εt, c, Mn and φ.
2. Toggle **Include reinforcement on compression side** with the same tension steel and geometry.
3. Compare compression-side steel strain/stress, compression force, neutral axis, and strength. Discuss why the compression-side bars may not yield.
4. Examine force equilibrium when the steel's occupied area displaces part of the idealized Whitney stress block. Ask which assumptions require checking.
5. Sketch how adding compression reinforcement could change ductility and long-term serviceability; emphasize that this app does **not** calculate deflection.

**Instructor note:** The fixed compression-side design search is illustrative. Full compression-reinforcement optimization and complete detailing will be part of a later release.

## Activity C · Design with known dimensions (20–25 min)

**Aligns with:** Ch5L2, Ch5L3 and your design flowchart.

1. Supply b, h, Mu, fc, fy, cover, and stirrup size; ask students to estimate effective depth and As from a simplified lever arm before opening the app.
2. Use **Beam design: dimensions known** to display acceptable one-layer choices, then switch to manual design for mixed bar sizes or two layers.
3. Compare 2–3 choices: steel area, actual d (depends on bar diameter), clear bar spacing and φMn.
4. Require each team to select an arrangement and explain tradeoffs in material use, construction, and available safety margin.
5. Verify their chosen design by hand; list additional ACI checks that prevent calling the output a completed member design.

## Activity D · Preliminary sizing with unknown dimensions (15–20 min)

**Aligns with:** Ch5L4, initial strain εt = 0.0075 method.

1. Assign a factored design moment Mu.
2. Predict a suitable b/d ratio, trial reinforcement ratio, and section dimensions.
3. Run **Preliminary member sizing**; students compare their predictions with the nominal sizes and bars returned by the program.
4. Change the strain target and b/d ratio and explain why different proportions lead to different reinforcement demands.
5. Compare two designs by strength, ductility, and constructability; identify unmodeled shear and deflection limitations.

## Activity E · Two-layer mixed reinforcement and negative moment (20 min)

1. Give students a rectangular section and ask them to place three #8 and one #6 tension bars in Layer 1 and two #7 in Layer 2. Predict the resulting depth to the reinforcement centroid.
2. Set the bending direction to **Positive**. Compare the actual extreme tension bar depth with the area-weighted centroid depth, and explain which is used for the tensile strain controlling φ.
3. Flip to **Negative** and explain why top reinforcement now carries tension while the concrete compression face moves to the bottom. For a symmetric rectangular beam, the computed nominal strength should remain equal if the bar arrangement is mirrored.
4. Decrease the layer clear spacing below max(1 in, maximum nominal db) and examine the detailing alert. Discuss the difference between the app's conservative spacing criterion and ACI 318-19 §25.2.2 minimum 1-inch vertical spacing and bar alignment requirements.
5. Verify the reinforcement centroid by hand: ȳ = Σ(As,i yi) / ΣAs,i, and independently check the strain-compatible strength results.

## Where AI fits later

For an optional AI tutor, use a narrowly scoped service that receives **only** relevant summary outputs and the student's written explanation. It should ask probing questions and request verification instead of computing capacity or certifying code compliance. No API key is required for this first release, and no student data is saved.

**Compliance note:** All numerical results should be treated as formative and instructor-supervised. The app intentionally does not provide a full design certification.


## New module — Beam shear: prediction, load patterns, and stirrup choice

**Activity A (10–15 min):** On **Shear analysis**, before examining the results, ask whether `Vu < φVc` means that no stirrups are necessary. Use `bw=12 in`, `h=23 in`, `d=20 in`, `As=3 in²`, `f'c=4 ksi`. Compare `Vu=10` and `14 kip`. Students should discover why the separate `Av,min` trigger matters.

**Activity B (15–20 min):** Given `Vu=40 kip`, compare two-legged #3 stirrups at 10 and 12 in. Explain why 12 in fails in both strength and spacing even though it looks close. Have groups predict the effect of changing `bw`, `d`, and leg count.

**Activity C (15–25 min):** On **Shear design**, first sketch the loaded beam, predict its support reactions, then model a 30-ft simply supported span with `D=1.3 kip/ft`, `L=1.6 kip/ft`. Set support-center-to-face offset 3 in, effective depth 23.5 in, and confirm that all three §9.4.3.2 conditions apply before enabling the `d`-section check. Explore the signed live-load envelope and locate the approximately 52.91-kip critical section.

**Activity D (20–30 min):** Select two or three continuous spans with spanwise dead and live loads. Choose different displayed full-span live-load patterns, then select a section and study the **shear influence line**. Predict which **parts of each span** should be loaded to maximize positive and negative shear. Toggle the critical loading diagram, and compare the influence-line envelope (solid) with the whole-span-pattern envelope (dashed). Ask why an adverse partial-span live load can create a larger shear at an interior section. Change relative EI to examine redistribution, then select an illustrative stirrup option on **Shear design**. Discuss why the program may show different maximum spacings in different spans, but the resulting elevation is still **not** a construction-ready schedule.

**Activity E (15–20 min):** Give each group a beam and loads. First use **Shear analysis** with a deliberately inadequate existing arrangement and require students to identify the violated strength/minimum/spacing check. Then open **Shear design** with the same inputs, compare alternatives, and explain the selected reinforcement elevation alongside the demand-versus-capacity envelope. Ask which omitted details (hooks, anchorages, support regions and bar cutoffs) would still be needed in a professional member design.

**Instructor emphasis:** The continuous-beam learning model uses continuous rotational DOFs with no column rotational restraint, linear-elastic EI, and critical positive/negative **influence-line regions for a movable uniform live load**. Whole-span patterns remain only as a comparison; the model is not a vehicle/axle moving-load analyzer. A real floor/frame, point loads, torsion, anchorage, cutoff and code exceptions require a different, fuller analysis. Students should always justify assumptions and check code scope before trusting a result.


## Activity F — One, two, or three shear-stirrup spacing zones (20–25 min)

1. In **Shear design**, model the simply supported 30-ft beam from the shear example, with `D=1.3 kip/ft`, `L=1.6 kip/ft`, 3-in support-face offsets, `bw=12 in`, `h=27 in`, `d=23.5 in`, `f'c=4 ksi`, and `fyt=40 ksi`. Confirm the three §9.4.3.2 conditions before selecting the d-section shortcut.
2. Select **two-legged #3 stirrups**. Predict why a single close spacing can be needed near the supports, yet the shear-force envelope decreases toward midspan.
3. Select **1, 2, then 3 zones per half-span**. In this representative case, the three-zone illustration has nominal limits of approximately **#3 two-legged at 5.5 in, 7.5 in, and 11.5 in** from either support toward midspan. Have students inspect where the selected transitions occur, and compare the calculated shear demand and selected φVn for each zone.
4. Compare the **beam reinforcement elevation**, the zone table, and the **shear envelope with stepped ±φVn**. Identify the transition stirrups shared by adjacent zones. Check a representative zone by hand using `Vs = Av fyt d / s` and the applicable ACI minimum-reinforcement and maximum-spacing requirements.
5. Repeat using two-legged #4 stirrups. Ask why a three-zone request may now produce only **two distinct spacings**, because the code's `d/2` spacing limit governs farther from the supports. Challenge the assumption that more zones always reduce the stirrup count; extra transition bars can offset the savings.
6. Explore a two-span continuous beam with unequal loads. The app determines zoning **independently from each support toward each span midpoint**. Discuss why the opposite halves need not use the same spacing, and why final professional design still requires bar cutoff, anchorage, first stirrup, support-transfer and other checks.

**Instructional scope:** Zone boundaries are selected from a discretized moving-live-load shear envelope and a simple bar-count indicator. This is a teaching demonstration, not a fabricated reinforcement schedule. The first-stirrup and transition bar locations are illustrative; actual placement must meet the full ACI provisions and project-specific load and support conditions.

## Structural Analysis for RC Beam Design — sample lesson

**Why this exists:** Section design needs an appropriate factored moment demand `Mu`. In continuous floor beams, positive midspan moments and negative support-face moments are produced by different **live-load patterns**. The app makes this distinction interactive without turning the course into software-driven button clicking.

**Original practice problem (not the assigned textbook exercise):** use the 26-ft, 30-ft and 28-ft three-span example with 12×26-in concrete beams, 16×16-in columns, 6-in slab, a 21-ft tributary floor width, 25-psf superimposed dead loading, and 60-psf live loading. The beam drops below the slab; changing the column EI stiffness and the live-load pattern changes the moment envelope.

**Suggested classroom sequence (25–35 minutes):**

1. Start with an unrestrained continuous beam. Before running the app, ask whether placing live load on **every** span produces the maximum positive moment in the middle span and the maximum negative at each interior support. Sketch the expected signs.
2. Select individual pattern cases and compare moment diagrams. Discuss why adjacent-span loading and alternate-span loading affect different target sections.
3. Read `Mu` at the **support faces**, not at the column centerlines. Explain the possible difference between the left- and right-face moments of the same column joint, especially when columns have rotational stiffness.
4. Add upper and lower column rotational springs. Predict the increase in exterior-support negative moment and corresponding decrease in positive span moment; verify numerically.
5. With the applicability conditions satisfied, compare the independent ACI 318-19 coefficient calculation and the elastic stiffness results. Ask students to explain the discrepancies rather than assume either table is a universal design answer.
6. Optionally select a section and draw the moment influence line; compare whole-span live-load patterns to a moving uniformly distributed live load that occupies adverse influence-line regions.
7. Require at least one hand-verification of load conversion, a support or span moment, and the **governing pattern** before transferring `Mu` to the flexural design module.

**Instructor-only verification:** The uploaded textbook problem and author-provided summary table, if available, should be retained as **private reference material**, never copied as a public default or published answer key. Check published answers using the same line-load, stiffness, support/end-restraint, and face-coordinate assumptions; the approximate column-spring model is not expected to reproduce every value from a detailed beam–column frame analysis.

**Limitations:** small-displacement linear elastic beam theory; modeled column stiffness is a rotational spring, not the complete plane frame; no sidesway, diaphragm force redistribution, cracked-section iteration, member-end rigid offsets, point loads, lateral forces, or dynamic/seismic loading. The current tool does not produce an engineer-sealed building design.