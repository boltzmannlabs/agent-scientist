// SpecDeck report template: public API.
//
//   #import "@local/specdeck-report:0.1.0": *
//   #show: report.with(kicker: [...], title: [...], byline: [...], date: [...], credit: [...],
//     lead: image("figs/scheme.svg"), lead-caption: [#claim[...] ...])
//
// Style lives in theme.typ; components in page.typ, title.typ and blocks.typ. See README.md.
#import "theme.typ": default-theme, merge, theme-state, face, leading
#import "marks.typ": diamond, separator
#import "page.typ": header, footer
#import "title.typ": title-block
#import "blocks.typ": claim, keyphrase, cpd, tablenote, natural, wide-figure, datatable

#let template-version = toml("typst.toml").package.version

#let report(kicker: none, title: none, byline: none, date: none, credit: none, lead: none, lead-caption: none, lead-label: none,
  kind: none, theme: (:), body) = {
  let t = merge(default-theme, theme)
  if kind != none { t.header.kind = kind }
  theme-state.update(t)

  set document(title: title, keywords: ("SpecDeck report template " + template-version,))
  set page(paper: t.page.paper, margin: t.page.margin, columns: t.page.columns,
    header-ascent: t.page.header-gap, footer-descent: t.page.footer-gap,
    header: header(t), footer: footer(t, credit))
  set columns(gutter: t.page.gutter)

  // body text
  set text(font: t.fonts.serif, ..face(t.body), fill: t.colours.ink, number-type: t.body.numbers,
    lang: t.body.lang, region: t.body.region, hyphenate: true, costs: (widow: 1000%, orphan: 1000%))
  set par(justify: t.body.justify, leading: leading(t.body), spacing: leading(t.body) + t.body.paragraph-gap)
  set strong(delta: t.body.strong-weight - 400)
  set list(marker: diamond(t.list.marker-size, t.colours.accent), indent: 0pt, body-indent: t.list.body-indent,
    spacing: leading(t.body) + t.list.item-gap)

  // headings
  set heading(numbering: "1.1")
  show heading: it => {
    let size = t.heading.sizes.at(calc.min(it.level, t.heading.sizes.len()) - 1)
    set text(font: t.fonts.sans, ..face((size: size, baseline: t.heading.baseline)), weight: t.heading.weight,
      number-type: "lining", hyphenate: false)
    set par(justify: false)
    block(above: t.heading.above + t.body.paragraph-gap, below: t.heading.below + t.body.paragraph-gap, sticky: true,
      if it.numbering != none {
        text(fill: t.colours.accent, counter(heading).display(it.numbering)) + h(t.heading.number-gap)
      } + it.body)
  }

  // figures and captions: "Fig. 1 | Claim. Text."
  show figure.where(kind: image): set figure(supplement: t.figure.supplement)
  set figure(gap: t.figure.gap, placement: auto)
  set place(clearance: t.figure.clearance)
  show figure.caption: it => {
    set text(font: t.fonts.sans, ..face(t.caption), fill: t.colours.caption, number-type: "lining")
    set par(justify: false, leading: leading(t.caption))
    let sep = h(t.caption.separator-gap) + separator(t) + h(t.caption.separator-gap)
    align(left)[#text(weight: t.caption.label-weight, fill: t.colours.accent)[#it.supplement #context it.counter.display(it.numbering)]#sep#it.body]
  }
  show figure.where(kind: table): set figure.caption(position: top)
  show ref: set text(number-type: "lining")

  place(top, scope: "parent", float: true, clearance: t.lead.after,
    title-block(t, kicker: kicker, title: title, byline: byline, date: date, lead: lead, lead-caption: lead-caption, lead-label: lead-label))
  body
}
