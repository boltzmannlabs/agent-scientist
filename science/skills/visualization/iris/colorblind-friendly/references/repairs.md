# Stable visual cues for an existing plot

Start with the source's named colors. Assign shapes and line types by the same IDs. Preserve the original row order where it carries meaning. For a time series, sort by time within each subject and retain all scheduled visits, including explicit missing observations. These examples assume one row per subject and scheduled visit, with the response missing at an unmeasured visit. For repeated measures do not connect different individuals as one series.

## R

`color_by_id` is the existing named color vector. Replace the example IDs with the actual stable identifiers. Use the same scale title, breaks and labels so that the legend shows the identity of both lines and points.

```r
shape_by_id <- c(L1 = 16, L2 = 15, L3 = 17, L4 = 18)
line_by_id <- c(L1 = "solid", L2 = "longdash", L3 = "dashed", L4 = "dotdash")
ids <- names(shape_by_id)
stopifnot(all(as.character(df$id) %in% ids), all(ids %in% names(color_by_id)))
ggplot2::ggplot(df, ggplot2::aes(time, value, group = id, colour = id,
                                shape = id, linetype = id)) +
  ggplot2::geom_line() +
  ggplot2::geom_point(na.rm = TRUE) +
  ggplot2::scale_colour_manual(values = color_by_id, breaks = ids) +
  ggplot2::scale_shape_manual(values = shape_by_id, breaks = ids) +
  ggplot2::scale_linetype_manual(values = line_by_id, breaks = ids)
```

## Python

`color_by_id` is the existing dictionary. Use a separate artist per subject. The missing observation must remain a gap in the line.

```python
marks = {"L1": ("o", "-"), "L2": ("s", "--"), "L3": ("^", ":"), "L4": ("D", "-.")}
for key, rows in df.groupby("id", sort=False, observed=True, dropna=False):
    marker, line = marks[key]
    rows = rows.sort_values("time")
    ax.plot(rows["time"], rows["value"], color=color_by_id[key],
            marker=marker, linestyle=line, label=key)
ax.legend()
```

## Inspect ties

A second symbol drawn at the same location can cover the first even with an accessible palette. Count coincident records before drawing. For two groups, draw the larger open symbol first and a smaller distinct mark at its center. At higher multiplicities, use a labeled count, a split glyph or a companion record table. Keep the center fixed and check that the two glyphs remain separable at the smallest placement. State the convention in the caption.
