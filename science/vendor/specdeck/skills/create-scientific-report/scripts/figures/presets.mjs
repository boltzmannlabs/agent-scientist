// Print sizes for SpecDeck plots in the two-column A4 report template.
// All sizes are physical (pt = 1/72 in; mm converted below). Figures are drawn at these sizes and placed in Typst
// at their natural size, never rescaled, so every figure prints with the same text, line and marker sizes.

export const mm = v => v * 72 / 25.4;

// Shared by both presets: the physical look of every plot.
export const PRINT = {
  font: 'Inter',
  text: 6.5,         // tick labels, axis titles, legend (pt). Sets the viewer scale: its 11 px text prints at 6.5 pt.
  title: 7,          // panel title (pt), weight 600
  titleWeight: 600,
  trace: 0.6,        // 1D trace at the viewer's default 0.85 px; explicit series widths scale in proportion
  contour: 0.45,     // contour at the viewer's default 0.8 px
  diamond: 2.4,      // observation diamond half-diagonal (pt): 4.8 pt tip to tip
  rowGap: 1.4,       // band row height as a multiple of the text size
  bandGap: 4,        // band (title, y label, legend) to frame (pt)
  legend: {swatch: 10, swatchGap: 3, itemGap: 8},   // pt
  frameInset: 0.3,   // frame half-stroke: the frame sits on the figure edge, not inside a screen margin
  tickGap: 2.5,      // y tick label to frame, and y title to tick labels (pt)
  axisSpace: 26,     // below the frame: tick labels and x-axis title (pt); the viewer places them at 17 and 34 px
};

// Template geometry: A4 595.28 pt − 2 × 32 pt margins = 531.3 pt text width; column = (531.3 − 18) / 2.
export const PRESETS = {
  full: {
    width: mm(187),      // 530.1 pt: both columns (wide-figure)
    height: mm(58),      // default panel height: frame + x axis, excluding the title/legend band
    gap: mm(5),          // between panels in a row or column
    tickSpacing: {x: 46, y: 26},   // target distance between ticks (pt); the viewer's nice-step rule picks the step
  },
  column: {
    width: mm(90.5),     // 256.5 pt: one column (figure)
    height: mm(50),
    gap: mm(4),
    tickSpacing: {x: 40, y: 24},
  },
};

// Viewer CSS px → pt. Everything the viewer draws keeps its own proportions at this scale.
export const UNIT = PRINT.text / 11;
export const px = pt => pt / UNIT;
