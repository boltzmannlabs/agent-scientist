// Page furniture: running header and footer.
#import "marks.typ": diamond, separator

#let header(t) = context {
  let hd = t.header
  set text(font: t.fonts.sans, top-edge: "cap-height", bottom-edge: "baseline")
  grid(columns: (1fr, auto), align: (left + bottom, right + bottom),
    text(size: hd.brand-size, weight: hd.brand-weight, fill: t.colours.accent, tracking: hd.brand-tracking)[
      #diamond(hd.mark-size, t.colours.accent)#h(hd.mark-gap)#hd.brand],
    text(size: hd.label-size, weight: hd.label-weight, fill: t.colours.meta, tracking: hd.label-tracking)[
      #upper(hd.kind)#h(hd.label-gap)#separator(t)#h(hd.label-gap)#counter(page).display()])
  v(hd.rule-gap, weak: false)
  line(length: 100%, stroke: hd.rule + t.colours.hair)
}

#let footer(t, credit) = text(font: t.fonts.sans, size: t.footer.size, fill: t.colours.foot, credit)
