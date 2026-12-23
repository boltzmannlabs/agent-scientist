# Choose the composition by what a reader can recover

For a complex publication plate, make three materially different sketches or proofs before choosing. Use the same input, claim, unit of analysis, controls, display size, symbols and uncertainty. Preserve the requested format. A quick plot or a specific local edit rarely needs three alternatives.

## Define the reading task

Write the evidence sentence and one plausible misreading. Identify a record the reader should be able to find, one exception and a decisive control. Decide what the drawing must explain that a term cannot. Decide how the same observation can be followed across all views, even in gray. Use an ID, common coordinate, anatomical landmark or repeated outline. Assign a job to each panel and remove panels with no job.

## Change the order of the argument

| Route | Opening view | Visual connection | Failure to look for |
|---|---|---|---|
| Mechanism first | A compact sequence, section or alternative model | Match states to columns below or steps to one sequence of observations | The proposed process can look observed. Label its status at the drawing. |
| Evidence first | The decisive contrast, including the important negative result | Put the explanatory anatomy or model in a smaller keyed view | A distant legend or cartoon can make a single record hard to trace. |
| Integrated | One subject or hypothesis per row with its own drawing | Align its data, denominator, reference and exception on that row | Repeating large drawings can crowd differences or obscure comparability. |

Changing colors, swapping panel letters or adjusting whitespace leaves the reading task unchanged. Move the quantitative comparison, change how corresponding states are joined, or reorganize the evidence around another question. Do not add a mechanism if the study contains none. For a comparative tree figure try a topology-first table, a distribution with direct clade labels and a tip-aligned matrix.

## Run a controlled example

With the [renderer environment](figure-starters.md), run in a working directory. The examples have a hypothetical receptor, two supplied models and 23 of 24 simulated measurements. The input and prediction files are identical across designs.

```sh
python "$S/scripts/compose.py" --journal nature --width-mm 89 --readers --out compare-89
python "$S/scripts/compose.py" --journal nature --width-mm 183 --out compare-183
```

Open each `index.html`. Inspect the three PDFs at actual size. The command checks the identities and values behind the marks, predictions, records, display width and caption. At full width the evidence-first design also tabulates mean minus prediction. That is an additional encoding of the same values. This is a comparison of complete designs. For an experiment isolating one change, hold the rest of the layout fixed.

### Worked decision

For the question *which state distinguishes the two explanations?*, the two models predict the same responses in the first two states. For the capped site, docking predicts 10% and exposure predicts 80%. Seven observed outcomes range from 8% to 32%. One outcome is missing. The observed mean is 16.86%. The observations favor the lower prediction descriptively. Occupancy, specificity and mechanism remain unmeasured.

- **Integrated at 89 mm** keeps the cap, seven points, both predictions and 7/8 in one row. Choose this for the control question. Follow the largest observation to its record. The shared horizontal axis separates low and high predictions despite the narrower plot.
- **Mechanism first** gives the largest view of the unoccupied, docked and capped states at this width. Use it when understanding the proposed contact comes first. Test whether the reader can align a drawing with its column and locate the absent outcome in the count.
- **Evidence first at 183 mm** makes the discrepancy against each prediction explicit. Choose this for comparing prediction errors. It requires a second lookup to connect the capped site to its drawing. The measurement-first view is also the natural route to a data-only version if illustration policy requires one.

These are design judgments. Human comprehension is unmeasured. Record the decision in `decision.csv` and retain the runners-up as working files, unless requested as deliverables.

## Review the contenders

First discard any with an incorrect mark, invalid inference, invented landmark, obscured exception, missing comparator or illegible target placement. No score compensates for a scientific error. For the remainder, write one concrete observation in each field.

| Check | Reader task |
|---|---|
| Claim and control | State the direction, reference and observation that could change the conclusion. |
| Evidence and exceptions | Follow a named subject from its drawing to its measurements. Recover its denominator and an outlier or missing value. |
| Anatomy and uncertainty | Distinguish measurements, derived quantities, plausible context and a proposed process. Identify the landmarks defining the measurement. |
| Legibility | Read the smallest important label and distinguish the marks at placement in color and grayscale. |
| Density and originality | Identify which panel could be removed, which extra track would change interpretation and what subject-specific detail makes the illustration useful. |
| Reader errors | List actual wrong or hesitant responses, the specific visual cause if known, and the required revision. Leave untested fields unscored. |

Choose the layout with the fewest consequential reading errors. With no reader data, explain the choice as a visual judgment tied to the specified task. Rebuild the winner at each requested placement. Check the final export independently.

For a custom study, draw three genuine alternatives from the same analysis. Compare them with `python "$S/scripts/reader_test.py" states.pdf observations.pdf linked.pdf --caption shared.txt --pad-height --out private-readers`. Use unencrypted single-page PDFs at a common width, and retain the original proof hashes. This reader tool does not verify equal content or choose a winner for you.

For a blind comparison with `compose.py`, `--readers` adds three neutral HTML sheets to `private-study`. Pages are padded to a common height without rescaling. The private key maps randomized codes to the original PDF hashes. Retain that key privately. Give one sheet per person, record the first reading separately from the caption-assisted reading and keep wording constant. Obtain authorization before distribution. See [independent evaluation](independent-evaluation.md).
