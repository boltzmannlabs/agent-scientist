// Content helpers used inside a report. They read the theme in force, so they carry no style of their own.
#import "theme.typ": theme-state, face, leading

// Bold lead of a caption (the claim the figure makes).
#let claim(x) = context {
  let t = theme-state.get()
  text(font: t.fonts.sans, weight: 600, fill: t.colours.ink, x)
}

// The one phrase the opening paragraph turns on.
#let keyphrase(x) = context text(fill: theme-state.get().colours.accent, x)

// Compound number in running text.
#let cpd(x) = context text(weight: theme-state.get().body.strong-weight, x)

// Footnote line under a table.
#let tablenote(x) = context {
  let t = theme-state.get()
  align(left, block(above: t.note.above, {
    set text(font: t.fonts.sans, ..face(t.note), fill: t.colours.meta)
    set par(leading: leading(t.note), justify: false)
    x
  }))
}

// A figure file at its own size (the SVG's width and height), never scaled or cropped to fit the space left.
// Wrap the image in the report: #figure(natural(image("figs/x.svg")), caption: [...])
#let natural(img) = context {
  let s = measure(img)
  box(width: s.width, height: s.height, img)
}

// Figure across all columns, floated to the top of a page.
#let wide-figure(body, caption: none, label: none) = context place(top, scope: "parent", float: true,
  clearance: theme-state.get().figure.clearance, [#figure(body, caption: caption) #label])

// Table with journal rules: heavy top and bottom, light rule under the header. Columns size to their content and
// the spare width is spread between them, so the table fills its column. With a caption it is a numbered table
// (caption above, referenced as @tab:x); without one, a plain table.
//   #datatable(columns: 3, header: ([A], [B], [C]), [1], [2], [3], note: [...], caption: [...]) <tab:x>
#let datatable(columns: auto, header: (), note: none, caption: none, ..cells) = {
  let body = context {
    let t = theme-state.get()
    let s = t.table
    let columns = if type(columns) == int { (auto,) * columns } else if columns == auto { (auto,) * header.len() } else { columns }
    set text(font: t.fonts.sans, ..face(s), number-type: "lining")
    set par(justify: false)
    table(columns: columns, column-gutter: 1fr, stroke: none, inset: s.inset, align: left,
      table.hline(stroke: s.heavy-rule),
      table.header(..header.map(h => text(weight: s.header-weight, h))),
      table.hline(stroke: s.light-rule),
      ..cells,
      table.hline(stroke: s.heavy-rule))
    if note != none { tablenote(note) }
  }
  // the table is built in context (to read the theme), so the figure is told its kind rather than detecting it
  if caption == none { body } else { figure(body, kind: table, caption: caption) }
}
