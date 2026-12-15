# Integrals

## Calculation

Computed integration calculates area and curve using full-resolution signed trapezoids with interpolated boundaries; x must be strictly monotonic and the region gap-free.

Set `integral.baseline` explicitly:
- `{"kind":"none"}`: no baseline subtraction.
- `{"kind":"constant","value":120}`: subtract a constant.
- `{"kind":"linear","y":[120,140]}`: baseline values at low x, then high x, regardless of display direction.

Record the baseline estimation method and windows in `details.integral`.

Use provided mode for external calculations; preserve signs, units and method, and store provenance in `details.integral.provenance`. Supply the calculated cumulative curve when meaningful; otherwise retain a scalar result.

Set observation `integral`, for example: `{"mode":"provided","area":12.5,"area_unit":null,"method":"External integration"}`. `area_unit` is required; use `null` when unknown.

## Normalization

Reference normalization is `area / reference area × value`, using raw areas. Require a nonzero, noncancelling reference on the same dataset with matching units. Areas and curves remain unchanged.

Set `integral.normalization`, for example: `{"reference_id":"reference-observation","value":1,"unit":"rel.","description":"Relative to the reference integral"}`. `reference_id` identifies an observation with an integral.

Use provided normalization for other calibration methods and explain the calibration. Use relative units unless proton calibration justifies `H`; ratios do not establish proton counts.

Set `integral.normalization`, for example: `{"mode":"provided","value":1.5,"unit":"rel.","description":"Relative to an external reference"}`.

## Interpretation and inspection

Record baseline, phase, overlap and acquisition limitations that affect interpretation.

Read areas and normalized values with `inspect_report(section: "integrals")`. Computed curves display automatically without stored coordinates; `include_curve_points` retrieves supplied curves from `section: "annotations"` only.
