# Preparing a main figure for a journal

Start with the journal, article type, submission stage, requested placement and any editor letter. Confirm the current instructions for this exact title. A family of journals may contain several layouts. Paper, supplement, Extended Data, graphical abstract and cover art can have different requirements. For an unspecified destination, make an editable master and state its size. Apply the [evidence review](evidence-review.md) to every publication figure.

## Choose a working profile

These are **design and review targets**, checked 18 December 2026. Editor instructions take precedence. Keep [journal-profiles.csv](journal-profiles.csv) and this note together. The script reads the CSV and never contacts a publisher.

| Profile | Widths in mm | Body type at placement | Panel letters | Legend |
|---|---|---|---|---|
| `nature` | 89 or 183, height up to 170 | 5–7 pt | **a b c**, upright 8 pt | Fewer than 300 words |
| `science` | 57, 121 or 184 | Aim near 7 pt, working range 6–9 | **A B C**, 10 pt | Up to 200 words |
| `science-art` | 90 or 183 | Same | Same | Same |
| `cell` **provisional** | 85, 114 or 174 | 6–8 pt | **A B C**, try 8 pt | Confirm with editor |
| `general` | Set to fit the manuscript | Aim for 8–10 pt, flag below 7 | Follow the project | Follow the project |

- **Nature.** Use the [production dimensions and formats](https://research-figure-guide.nature.com/figures/building-and-exporting-figure-panels/) and [type and image specifications](https://research-figure-guide.nature.com/figures/preparing-figures-our-specifications/). Prefer Arial or Helvetica, embedded TrueType, neutral text, RGB and editable vector components. Supply original photos at ≥300 ppi, ideally ≥450 when available. Keep scales and labels editable. The [general guide](https://www.nature.com/nature/for-authors/formatting-guide) rounds some dimensions. Check [final submission](https://www.nature.com/nature/for-authors/final-submission) and [Extended Data](https://research-figure-guide.nature.com/figures/extended-data-formatting-guidelines/) separately.
- **Science.** The [initial](https://www.science.org/content/page/instructions-preparing-initial-manuscript) and [revision](https://www.science.org/content/page/instructions-preparing-revised-manuscript) pages describe three widths and a 5 pt lower limit. The [AAAS art guide](https://www.science.org/cms/asset/62583409-a188-466e-8cc0-6fb5f083bbff/author_prep_guide_2025.pdf) gives two different widths and 6–9 pt labels. Use `science` for the manuscript pages, `science-art` when directed to that layout. Both here use the guide’s panel type and the manuscript page’s stricter 0.5 pt strokes and 6 pt plot symbols. Put a short bold title in the caption. Embed figures for initial review and supply separate production files at revision.
- **Cell.** Check the [Cell Press guide](https://www.cell.com/information-for-authors/figure-guidelines) and the journal’s current instructions. The primary figure page was inaccessible during this review. These two-column-layout defaults come from [secondary guidance](https://gofigures.app/blog/cell-press-figure-guidelines/) and a [cross-check](https://scifig.org/journal-figure-requirements/cell-press). Panel size and the 0.5 pt line target are working choices. Confirm widths, type, file limits and raster requirements. See also [Elsevier artwork instructions](https://www.elsevier.com/about/policies-and-standards/author/artwork-and-media-instructions/artwork-overview).

## Separate evidence, art and AI use

Inventory primary images, plotted results, explanatory drawings and reused assets **by panel** before drawing. Record tool, developer, model/version if known, purpose, sources, code and actual human checks. Never invent a version, permission or review. Generating a schematic through code still involves AI assistance when an AI designed the drawing. Check policy again before release.

- **Nature.** Check [Nature Portfolio](https://www.nature.com/nature-portfolio/editorial-policies/ai), [Springer Nature on manuscript preparation](https://www.springernature.com/gp/policies/editorial-policies/ai-manuscript-preparation) and [research use](https://www.springernature.com/gp/policies/editorial-policies/using-ai-in-research). Keep verifiable, attributed inputs and methods. Require human validation, accurate representation, disclosure and rights clearance.
- **Science.** The [use table](https://www.science.org/cms/asset/90bfdd0e-1aa3-474a-8421-041efd87cb4e/sept26_science_journals_guidelines_ai_use.pdf) restricts AI assistance with illustrative art, including edits. Without an agreed editorial exception, prepare a data-only alternative. Document analysis or functional code assistance in Methods and eligible visualization editing in acknowledgments with model and version. Follow the [editorial policy](https://www.science.org/content/page/science-journals-editorial-policies) for cover-letter disclosure and confirm any unlisted use.
- **Cell.** Confirm title-specific rules against [Elsevier’s policy](https://www.elsevier.com/about/policies-and-standards/generative-ai-policies-for-journals). Disclose permitted explanatory drawing assistance in the caption and article declaration. Document reproducible, data-derived plots and tools in Methods. Treat primary research images and graphical abstracts separately. Never use generative tools to synthesize or retouch observed evidence.

If eligibility is unclear, preserve the measurement-only alternative. Identify the issue for the author or editor. Keep draft illustrations out of the submission files pending resolution.

## Preflight the actual PDF

For a simple distribution run `Rscript /path/to/iris/templates/plot_template.R --journal nature` or `python /path/to/iris/templates/plot_template.py --journal nature` in a scratch directory. Each writes `figure.pdf` and `figure.png`. All four named profiles are available. The starters select the narrowest width ≥85 mm and use 7 pt labels. Adapt the simulated data, literal labels, group widths and point spacing together. Measure again after editing.

From the skill directory, use Python with `pymupdf>=1.25.3` to inspect an R, Python or other one-page PDF. For the optional `--vision` proofs also install `colorspacious`. Keep each set of proofs in its own working directory.

```bash
python scripts/preflight.py Figure1.pdf --journal nature --at-width-mm 183 \
  --panels abc --caption Figure1.caption.txt --alt Figure1.alt.txt --out proof/Figure1 --vision
```

Use the width at which the figure appears in the manuscript. Omit `--at-width-mm` to check native size and `--panels` for an unlettered plot. The check normalizes expected letters to the chosen case. It assumes proportional placement. Redraw a narrow figure if shrinking breaks legibility. In Matplotlib, specify `figsize=(width_mm/25.4, height_mm/25.4)`, `pdf.fonttype=42` and `svg.fonttype="none"`. Avoid automatic tight cropping. In R, specify `ggsave(..., units="mm", width=..., height=..., device=cairo_pdf)`. Theme sizes are in points. For supported ggplot2 versions use `size.unit="pt"` in text geoms. Check the resulting file on this machine.

Read `report.json` with the color and gray proofs. Exit 0 means no detected fixes within the requested checks, 1 means inspect fixes, 2 means invalid input or a missing dependency. A report always includes manual review. It checks placed dimensions, font embedding, extractable label bounds, possible overlap, type size, expected panel letters, vector strokes, placed raster resolution and optional plain-text word counts. Inspect the visibility warnings for repeated vector marks. Add [independently derived checks](proof-review.md#automated-checks-on-a-new-study) for the rendered marks, labels and companion text. Word counts alone say nothing about agreement with the data. The default raster floor is 300 ppi. Raise it with `--min-ppi` for more demanding material. Extra pixels produced by upsampling add no detail.

The checker cannot certify figure quality. Text metrics can include superscripts and invisible resources, and text paths, clipping masks or a second “A” can fool extraction. Check glyphs, overlapping elements, symbol sizes, scale calibration, visibility and editable layers yourself. Inspect [simulated color vision deficiencies](https://colorspacious.readthedocs.io/en/latest/tutorial.html) as stress tests. Repeat the check after edits or resizing. Keep proof images separate from production artwork.

## Worked study

Run [figure.py](../templates/bills/figure.py) with `--journal nature` and again with `--compact`. The 89 mm version rearranges the measurements and correlations. Compare with `--journal science` for a data-only layout. See [the data and drawing notes](palmer-study.md) for provenance and verification.
