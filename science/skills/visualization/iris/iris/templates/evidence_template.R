#!/usr/bin/env Rscript
# Two views of simulated paired RNA counts. Run in the desired output directory.
# Cite Steenwyk & Rokas (2021), doi:10.1128/MRA.00871-21, and Wickham (2016).
suppressPackageStartupMessages({
  library(ggplot2)
  library(ggpubfigs)
  library(grid)
})

# One row per plant. Each tissue has included and skipped full-length read counts.
reads <- data.frame(
  plant = paste0("P", 1:6),
  root_in = c(8, 12, 16, 21, 9, 24), root_out = c(32, 28, 64, 29, 21, 16),
  leaf_in = c(32, 33, 48, 35, 21, 18), leaf_out = c(8, 17, 12, 15, 9, 22)
)
counts <- unlist(reads[-1])
stopifnot(nrow(reads) > 0, !anyNA(reads$plant), all(nzchar(reads$plant)), !anyDuplicated(reads$plant),
          is.numeric(counts), all(is.finite(counts)), all(counts == floor(counts)), all(counts >= 0),
          all(reads$root_in + reads$root_out > 0), all(reads$leaf_in + reads$leaf_out > 0))
pairs <- transform(reads, root = 100 * root_in / (root_in + root_out),
                   leaf = 100 * leaf_in / (leaf_in + leaf_out), row = rev(seq_len(nrow(reads))))
# Separate near ties only in the vertical direction.
shift <- .22 * (abs(pairs$leaf - pairs$root) < 6)
pairs$root_y <- pairs$row - shift
pairs$leaf_y <- pairs$row + shift
pool <- rbind(root = c(sum(reads$root_in), sum(reads$root_out)),
              leaf = c(sum(reads$leaf_in), sum(reads$leaf_out)))
totals <- rowSums(pool)
cut <- 100 * pool[, 1] / totals
bars <- data.frame(row = c(2, 1, 2, 1), start = c(0, 0, cut), end = c(cut, 100, 100),
                   form = rep(c("included", "skipped"), each = 2), count = as.vector(pool))
ink <- setNames(c("#041840", "#993052", "#bd820e"), c("included", "skipped", "cassette"))

# If a bar has a narrow or empty segment, put the counts in a line underneath.
below <- apply(pool/totals < .06 * (nchar(pool) + 1), 1, any)
bars$half_height <- rep(ifelse(below, .22, .285), 2)
bars$inside <- ifelse(rep(below, 2), "", bars$count)
notes <- data.frame(row = c(2, 1) - .38,
                    value = ifelse(below, sprintf("%d included, %d skipped", pool[, 1], pool[, 2]), ""))

# The two plots share a numeric scale and physical height.
percent_plot <- function(data, title) {
  ggplot(data) +
    scale_x_continuous(limits = c(0, 100), breaks = seq(0, 100, 25), expand = c(0, 0)) +
    coord_cartesian(clip = "off") +
    labs(x = title, y = NULL) + theme_simple() +
    theme(axis.line.y = element_blank(), axis.ticks.y = element_blank(),
          axis.line.x = element_line(linewidth = .24), axis.ticks.x = element_line(linewidth = .24),
          axis.ticks.length = unit(1, "mm"), axis.title.x = element_text(size = 8.5, margin = margin(t = 3)),
          axis.text.x = element_text(size = 8), axis.text.y = element_text(size = 8, margin = margin(r = 5)),
          plot.margin = margin(0, 0, 0, 0), legend.position = "none")
}

composition <- percent_plot(bars, "Share of informative reads (%)") +
  geom_rect(aes(xmin = start, xmax = end, ymin = row - half_height, ymax = row + half_height, fill = form)) +
  geom_text(aes(x = (start + end)/2, y = row, label = inside),
            color = "white", fontface = "bold", size = 8 / .pt) +
  geom_text(data = notes, aes(x = 50, y = row, label = value), size = 8 / .pt) +
  scale_fill_manual(values = ink) +
  scale_y_continuous(breaks = c(2, 1), labels = paste0(c("Root", "Leaf"), "\nn = ", totals),
                     limits = c(.5, 2.5), expand = c(0, 0))
individual <- percent_plot(pairs, "Reads including exon 2 (%)") +
  geom_vline(xintercept = seq(0, 100, 25), linewidth = .18, color = gray(.89)) +
  geom_segment(aes(x = root, xend = leaf, y = root_y, yend = leaf_y),
               color = ink["included"], alpha = .6, linewidth = .42) +
  geom_point(aes(root, root_y), shape = 21, fill = "white", color = "black", size = 1.8, stroke = .7) +
  geom_point(aes(leaf, leaf_y), shape = 15, color = "black", size = 2.3) +
  scale_y_continuous(breaks = pairs$row, labels = pairs$plant, limits = c(.5, nrow(pairs) + .5),
                     expand = c(0, 0))

# Illustration in mm measured from the top left. Resizing requires reflowing the art.
width <- 178
# Expand the panel for longer lists. Split into pages if the journal requires it.
panel_height <- max(35, nrow(pairs) * 35/6)
height <- 107.4 + panel_height
X <- function(x) unit(x, "mm")
Y <- function(y) unit(height - y, "mm")
label <- function(x, y, text, size = 8, align = "centre", face = "plain", col = "black") {
  grid.text(text, X(x), Y(y), just = c(align, "centre"), gp = gpar(fontsize = size, fontface = face, col = col))
}
heading <- function(x, y, letter, text) {
  label(x, y, letter, 11, "left", "bold")
  label(x + 6, y, text, 9.4, "left")
}
transcript <- function(x, y, keep, scale = 1) {
  # The same exon glyph doubles as a compact key above the bars.
  color <- if (keep) ink["included"] else ink["skipped"]
  exons <- if (keep) 1:3 else c(1, 3)
  centers <- x + (seq_along(exons) - (length(exons) + 1)/2) * 10 * scale
  grid.rect(X(centers), Y(y), X(10 * scale), X(6 * scale),
            gp = gpar(fill = ifelse(exons == 2, ink["cassette"], color), col = "white", lwd = .9))
  if (scale >= .8) label(centers, y, exons, face = "bold", col = ifelse(exons == 2, "black", "white"))
}

# Unscaled plant. Construct the outline, veins and sample marker on one midrib.
plant <- function() {
  green <- friendly_pal("muted_nine")[2]
  t <- seq(0, 1, length.out = 61)
  stem <- function(points, width, color = green) {
    grid.lines(X(points[, 1]), Y(points[, 2]), gp = gpar(col = color, lwd = width/.75, lineend = "round"))
  }
  leaf <- function(node, base, tip, width, bend) {
    stem(rbind(node, base), 1)
    delta <- tip - base
    normal <- c(-delta[2], delta[1]) / sqrt(sum(delta^2))
    point <- function(u, side) {
      v <- 4*bend*u*(1-u) + side*width*sin(pi*u)^.78
      sweep(outer(u, delta) + outer(v, normal), 2, base, "+")
    }
    contour <- rbind(point(t, 1), point(rev(t), -1))
    grid.polygon(X(contour[, 1]), Y(contour[, 2]), gp = gpar(fill = green, col = green, lwd = .6))
    for (i in c(.18, .36, .54, .72)) {
      for (side in c(-1, 1)) stem(point(i + .16*t, side*.82*t^.78), .4, "white")
    }
    stem(point(t, 0), .7, "white")
    point(.58, .28)[1, ]
  }
  stem(cbind(c(21,20,22,21), c(40,33,24,20)), 1.5)
  leaf(c(21,20), c(21,18), c(17,11), 1.8, 1)
  leaf(c(22,24), c(25,21), c(30,12), 2.6, .3)
  leaf(c(22,24), c(18,22), c(6,17), 3.4, 1.3)
  blade <- leaf(c(20,33), c(25,30), c(38,25), 3.8, -1.6)
  leaf(c(20,33), c(16,32), c(4,28), 3.2, .8)

  # Lateral roots begin on a tapered primary root.
  root <- function(u) cbind(21 - 3*u + .6*sin(9*u), 40 + 22*u)
  for (j in 0:2) stem(root(t/3 + j/3), 1.5 - j*.55)
  starts <- c(.03, .12, .21, .32, .42, .55, .67)
  for (i in seq_along(starts)) {
    u <- starts[i]
    base <- root(u)
    side <- (-1)^(i-1)
    len <- 13*(1-u)
    branch <- function(z) cbind(base[1] + side*len*(z + .06*sin(8*z)), base[2] + len*(.42*z + .6*z^2))
    stem(branch(t), .9 - u*.6)
    if (i == 3) lateral <- branch(.52)[1, ]
    for (f in c(.38, .68)) {
      origin <- branch(f)
      stem(cbind(origin[1] + side*len*.24*t, origin[2] + len*(.24*t + .16*t^2)), .47)
    }
  }
  for (item in list(c(blade, 19), c(lateral, 48))) {
    stem(cbind(c(item[1], 36, 40), c(item[2], item[3], item[3])), .6, gray(.22))
  }
  grid.rect(X(blade[1]), Y(blade[2]), X(2.1), X(2.1), gp = gpar(fill = "black", col = "white"))
  grid.circle(X(lateral[1]), Y(lateral[2]), X(1), gp = gpar(fill = "white", lwd = 1.3))
  label(41, c(19, 48), c("Leaf", "Root"), 8.5, "left")
}

splice_row <- function(y, keep) {
  color <- if (keep) ink["included"] else ink["skipped"]
  grid.lines(X(c(59, 95)), Y(c(y, y)))
  centers <- c(62, 77, 92)
  grid.rect(X(centers), Y(y), X(6), X(5.2), gp = gpar(fill = c("white", ink["cassette"], "white")))
  label(centers, y, 1:3)
  t <- seq(0, 1, length.out = 65)
  for (ends in if (keep) list(c(65, 74), c(80, 89)) else list(c(65, 89))) {
    grid.lines(X(ends[1] + t * diff(ends)), Y(y - 2.6 - 5*sin(pi*t)), gp = gpar(col = color, lwd = 1.6))
  }
  head <- arrow(type = "closed", length = X(1.5), angle = 22)
  grid.lines(X(c(96, 100)), Y(c(y, y)), arrow = head, gp = gpar(col = color, fill = color))
  transcript(114, y, keep, .8)
  label(114, y+6, if (keep) "Included" else "Skipped")
  # Dashed translation and segments are hypothetical.
  grid.lines(X(c(128, 136)), Y(c(y, y)), arrow = head, gp = gpar(col = color, fill = color, lty = 2))
  for (dx in if (keep) c(-10, 0, 10) else c(-5, 5)) {
    edge <- if (dx == 0) ink["cassette"] else color
    grid.roundrect(X(155 + dx), Y(y), X(9.4), X(6), r = X(3),
                   gp = gpar(col = edge, fill = adjustcolor(edge, alpha.f = .12), lty = 2, lwd = 1.3))
  }
}

# Lock physical panel dimensions independently of axis label widths.
place <- function(plot, left) {
  g <- ggplotGrob(plot)
  panel <- g$layout[g$layout$name == "panel", ]
  g$widths[panel$l] <- X(46)
  g$heights[panel$t] <- X(panel_height)
  x <- X(left) - sum(g$widths[seq_len(panel$l - 1)])
  y <- Y(height - 16 - panel_height) + sum(g$heights[seq_len(panel$t - 1)])
  pushViewport(viewport(x, y, sum(g$widths), sum(g$heights), just = c("left", "top")))
  grid.draw(g)
  popViewport()
}

draw <- function() {
  grid.newpage()
  heading(4, 6, "a", "Matched tissues")
  plant()
  label(28, 66, sprintf("%d plants · %d samples", nrow(reads), 2*nrow(reads)), 8.5)
  rule <- gpar(col = gray(.76), lwd = .75)
  grid.lines(X(c(55,55)), Y(c(3,68)), gp = rule)

  heading(59, 6, "b", "Skipping exon 2 could shorten the protein")
  label(c(77,114,155), 16, c("Splice junctions", "RNA forms", "Proposed proteins"), 8.5, face = "bold")
  splice_row(30, TRUE)
  splice_row(53, FALSE)
  label(116, 66, "Dashed outlines indicate hypothetical products", face = "italic")
  grid.lines(X(c(4,174)), Y(c(71,71)), gp = rule)

  heading(4, 77, "c", "Pooled reads by tissue")
  transcript(12, 86, TRUE, .44)
  transcript(48, 86, FALSE, .44)
  label(c(20,56), 86, c("Included", "Skipped"), align = "left")
  place(composition, 23)

  heading(84, 77, "d", sprintf("Higher inclusion in leaves for %d of %d plants", sum(pairs$leaf > pairs$root), nrow(pairs)))
  label(c(87,117), 86, c("Plant", "Inclusion (%)"))
  grid.circle(X(145), Y(86), X(.9), gp = gpar(lwd = 1.3))
  grid.rect(X(162), Y(86), X(1.8), X(1.8), gp = gpar(fill = "black"))
  label(c(148,165), 86, c("Root", "Leaf"), align = "left")
  place(individual, 94)
  y <- height - 16 - (pairs$row - .5) * panel_height / nrow(pairs)
  label(150, y, sprintf("%d/%d", pairs$root_in, pairs$root_in + pairs$root_out))
  label(167, y, sprintf("%d/%d", pairs$leaf_in, pairs$leaf_in + pairs$leaf_out))
  label(158, height - 5.4, "Included / total reads")
  label(4, height - 5.4, "Simulated data", 8, "left", "italic")
}

# Keep palette RGB values consistent across raster and vector exports.
if (capabilities("cairo")) options(bitmapType = "cairo")
pdf_device <- if (capabilities("cairo")) cairo_pdf else pdf
pdf_device("evidence.pdf", width = width/25.4, height = height/25.4)
draw()
invisible(dev.off())
png("evidence.png", width = width, height = height, units = "mm", res = 300)
draw()
invisible(dev.off())
message("R ", getRversion(), ", ggplot2 ", packageVersion("ggplot2"), ", ggpubfigs ", packageVersion("ggpubfigs"))
