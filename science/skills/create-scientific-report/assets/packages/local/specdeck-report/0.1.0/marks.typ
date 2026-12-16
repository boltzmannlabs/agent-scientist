// Small graphic marks shared by the components.

#let diamond(size, fill) = box(baseline: -0.05em, polygon(fill: fill,
  (size / 2, 0pt), (size, size / 2), (size / 2, size), (0pt, size / 2)))

#let separator(t) = text(fill: t.colours.hair)[|]
