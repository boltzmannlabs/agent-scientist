// Title block: kicker, title, byline, lead figure and rule, spanning all columns at the top of page 1.
#import "theme.typ": face, leading
#import "marks.typ": separator

#let title-block(t, kicker: none, title: none, byline: none, date: none, lead: none, lead-caption: none, lead-label: none) = {
  set par(justify: false)
  set text(font: t.fonts.sans, number-type: "lining")
  if kicker != none {
    text(..face(t.kicker), weight: t.kicker.weight, fill: t.colours.accent, tracking: t.kicker.tracking, upper(kicker))
    v(t.kicker.after)
  }
  block(text(..face(t.title), weight: t.title.weight, tracking: t.title.tracking, hyphenate: false,
    par(leading: leading(t.title), title)))
  v(t.title.after)
  if byline != none {
    text(..face(t.byline), weight: t.byline.weight)[#byline#h(0.5em)#separator(t)#h(0.5em)#text(fill: t.colours.meta, date)]
    v(t.byline.after)
  }
  if lead != none { [#figure(lead, caption: lead-caption, placement: none) #lead-label] }
  v(t.lead.rule-gap)
  line(length: 100%, stroke: t.lead.rule + t.colours.hair)
}
