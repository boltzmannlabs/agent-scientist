# Observations

Read this for annotation fields, anchors and marker placement. For shared identities and molecular assignments, see [evidence](evidence.md); for integration, see [integrals](integrals.md).

## Fields

Annotations require unique IDs, nonblank `title` and `summary`, and an `anchor`. Optional `explanation` must be nonblank. These display fields are plain text; line breaks are preserved. `context` is optional background for future analysis, stored and inspectable but not displayed. `details` is supporting metadata, inspectable but not displayed; it accepts any non-null JSON value, including nested nulls and empty values.

`title`: main finding. `summary`: compact measurements or key evidence. `explanation`: interpretation or qualification when useful.

Synthetic presentation examples (IDs, anchors and evidence omitted here):

| Case | `title` | `summary` | Optional `explanation` |
| --- | --- | --- | --- |
| Proton NMR | Ring methylene | Triplet · J = 6.40 Hz · approximately 2H | Consistent with the ring N–CH₂ group. |
| HSQC | Boc methyl H–C correlation | Positive phase | Connects the tert-butyl proton and carbon signals. |
| Calculated PXRD | Calculated (001) reference | d = 4.250 Å | Literature structure; arbitrary intensity. |
| Kinetics | Provisional binding estimate | Kᴅ = 2.40 µM | Correlated residuals; model uncertainty. |
| HRMS | Possible [M+H]⁺ · C₁₁H₁₈NO₂⁺ | m/z 196.13365 · calc. 196.13321 · +2.27 ppm | Accurate mass supports protonated C₁₁H₁₇NO₂, but isotope abundances disagree with this formula. |
| LCMS | Possible [M+Na]⁺ · C₁₀H₁₄NaO₄⁺ | tᵣ 1.63 min · extracted m/z 221.0784 | Coelution with the candidate component’s protonated ion supports the sodium-adduct assignment. |
| LCMS · unresolved component | Unassigned ion · m/z 309.1846 | tᵣ 3.42 min · extracted m/z 309.1846 | Elutes separately from the candidate component. |
| MS · isotope peak | ³⁷Cl peak of the protonated molecule | [M+H]⁺ · M+2 · Δm/z 1.997 · 32% of M | Consistent with the ³⁷Cl counterpart of [M+H]⁺. |

Title MS peaks by their chemical interpretation and ion formula, including charge; use m/z when the formula is unknown. Add a component name or diagnostic description when useful. Qualify tentative assignments in clear words and explain the uncertainty below; use direct titles for supported assignments.

Example titles:

- **[M+H]⁺ · C₁₁H₁₈NO₂⁺**
- **[M+Na]⁺ · C₁₁H₁₇NNaO₂⁺**
- **Water-loss fragment · C₁₁H₁₆NO⁺**
- **Triethylamine impurity · C₆H₁₆N⁺**
- **Possible [M+H]⁺ · C₁₀H₁₅O₄⁺**
- **Tentative amine/ammonium ion · C₁₂H₂₈N⁺**
- **Unassigned ion · m/z 309.1846**

Keep supporting structured measurements in observation `details`. Spectral coordinates are already displayed from the anchor; repeat only when informative, such as a fitted centre within a region. Image coordinates are not displayed. No experiment-specific text templates or length limits apply.

Classification is authored, not inferred from prose or molecule links; it is independent of assignment certainty and visibility.

## Anchors

Spectral anchors use `dataset_id` and data coordinates within the dataset bounds. Points use `kind: "point", coordinates: {x: [value]}`; regions use `kind: "region", coordinates: {x: [low, high]}`. Grids require corresponding y coordinates; traces may omit y.

Image anchors use `asset_id` and normalized x/y coordinates in [0,1], with origin top-left and y increasing downward. Both axes are required; points use one value per axis, regions two.

## Markers

`marker.placement` changes display only. Choose `above` for upward peaks and `below` for troughs, including positive-valued IR minima: use signal shape, not absolute intensity sign. These positions sit outside a trace region or offset an explicit y anchor. Default `auto` offsets x-only trace markers toward the strongest signed signal; explicit-y anchors remain at their coordinates or region centre. `at` removes the offset; use explicit point x/y to mark a specific data location. Repeated clicks cycle coincident markers. Placement leaves bounds, evidence and integral calculations unchanged.
