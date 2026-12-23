#!/usr/bin/env Rscript
# Illustrate simulated measurements with grid and ggpubfigs (Steenwyk & Rokas
# 2021, doi:10.1128/MRA.00871-21). Run Rscript /path/to/plate.R from the
# output directory. Keep mushrooms.R and simulated.csv next to this file.
library(grid)
script <- if (sys.nframe() == 0) {
  sub("^--file=", "", grep("^--file=", commandArgs(), value = TRUE)[1])
} else sys.frame(1)$ofile
# Some Rscript builds escape spaces in --file but leave sourced paths intact.
if (!file.exists(script)) script <- gsub("~+~", " ", script, fixed = TRUE)
here <- dirname(normalizePath(script))
source(file.path(here, "mushrooms.R"))

sample_body <- "G3"
sample_spore <- 2
scale_c <- 3.1  # drawing units per µm in c
bodies <- c(paste0("G", 1:4), paste0("P", 1:4))
colors <- setNames(c("#041840", "#993052", "#bd820e"), c("gills", "pores", "focus"))
ink <- gray(.12)

records <- function(file) {
  d <- read.csv(file, na.strings = c("", "NA"), stringsAsFactors = FALSE)
  stopifnot(all(c("body", "surface", "spore", "length_um", "width_um") %in% names(d)))
  d <- d[order(match(d$body, bodies), d$spore), ]
  if (nrow(d) != 40 || !identical(d$body, rep(bodies, each = 5)) ||
      !isTRUE(all(d$spore == rep(1:5, 8)))) {
    stop("This layout needs 8 fruiting bodies with spore IDs 1–5")
  }
  if (!identical(d$surface, rep(c("gills", "pores"), each = 20))) stop("Check surfaces and body IDs")
  dims <- unlist(d[c("length_um", "width_um")])
  if (!is.numeric(dims) || any(is.infinite(dims)) || any(dims <= 0, na.rm = TRUE) ||
      any(d$length_um < d$width_um, na.rm = TRUE)) {
    stop("Use positive, finite dimensions with length >= width")
  }
  d$ratio <- d$length_um / d$width_um
  d$example <- d$body == sample_body & d$spore == sample_spore
  if (sum(d$example) != 1 || is.na(d$ratio[d$example]) || any(!bodies %in% d$body[!is.na(d$ratio)])) {
    stop("Select a complete example and at least one measured spore per body")
  }
  if (max(d$ratio, na.rm = TRUE) > 3 || max(d$length_um, na.rm = TRUE) > 15 ||
      max(d$width_um, na.rm = TRUE) > 9) {
    stop("Expand the ratio axis or rescale the drawings before plotting")
  }
  d
}

x_ratio <- function(q) 394 + 158*(q - 1)
position <- function(d) {
  # Only the perpendicular displacement changes. Never jitter the ratio.
  d <- d[order(round(d$ratio, 12), d$spore, na.last = NA), ]
  d$x <- x_ratio(d$ratio)
  d$dy <- 0
  for (group in split(seq_len(nrow(d)), cumsum(c(TRUE, diff(d$x) >= 22)))) {
    xs <- d$x[group]
    gap <- if (any(d$example[group])) 22 else 18.5
    lanes <- max(vapply(xs, function(x) sum(xs >= x & xs < x + gap), integer(1)))
    d$dy[group] <- ((seq_along(xs) - 1) %% lanes - (lanes-1)/2) * gap
  }
  pad <- if (any(d$example & d$dy != 0)) 26 else 20
  list(marks = d, height = max(39, diff(range(d$dy)) + pad))
}

label <- function(x, y, value, size = 9, align = "centre", col = ink, face = "plain") {
  grid.text(value, x, y, default.units = "native", just = c(align, "centre"),
            gp = gpar(col = col, fontsize = size, fontface = face))
}
line <- function(x, y, col = gray(.8), pt = .55) {
  grid.lines(x, y, default.units = "native", gp = gpar(col = col, lwd = pt/.75, lineend = "butt"))
}
heading <- function(x, y, tag, title) {
  label(x, y, tag, 12, "left", face = "bold")
  label(x+21, y, title, 11, "left")
}
spore <- function(x, y, record, scale) {
  # Scale both axes together. The ellipse encodes two dimensions only.
  w <- record$length_um * scale
  h <- record$width_um * scale
  if (record$example) oval(x, y, w+7, h+7, NA, colors["focus"], 1.6)
  color <- colors[record$surface]
  oval(x, y, w, h, tint(color, .20), color)
}

plate <- function(data, rows, bottom) {
  grid.newpage()
  # Some devices round the page dimensions independently. Set one physical
  # drawing scale here so the same micrometre has the same length on both axes.
  pushViewport(viewport(width = unit(178, "mm"), height = unit(178 * (bottom + 58)/800, "mm"),
                        xscale = c(0, 800), yscale = c(bottom + 58, 0)))
  heading(13, 18, "a", "Cap undersides (schematic)")
  mushroom(13, 26, colors["gills"], "gills")
  mushroom(230, 26, colors["pores"], "pores")
  label(93, 218, "Gills   G1–G4", 10, col = colors["gills"], face = "bold")
  label(310, 218, "Pores   P1–P4", 10, col = colors["pores"], face = "bold")
  line(c(446, 446), c(10, 228))

  heading(462, 18, "b", "Spore length relative to width")
  ex <- data[data$example, ]
  scale <- min(164/ex$length_um, 86/ex$width_um)
  w <- ex$length_um * scale
  h <- ex$width_um * scale
  spore(586, 128, ex, scale)
  label(586, 128, sprintf("%s · spore %d", ex$body, ex$spore), face = "bold")
  x <- 586 + c(-1, 1)*w/2
  y <- 128 + c(-1, 1)*h/2
  line(rep(x, each = 2), y[1] - c(6,13,13,6), ink)
  line(x[2] + c(6,13,13,6), rep(y, each = 2), ink)
  label(586, y[1]-26, sprintf("Length  %g µm", ex$length_um))
  label(729, 128, sprintf("Width\n%g µm", ex$width_um))
  label(618, 210, sprintf("%g / %g = %.2f", ex$length_um, ex$width_um, ex$ratio), 11)
  line(c(14,786), c(234,234))

  heading(13, 252, "c", "Five spores per fruiting body")
  bounds <- sapply(split(data$ratio, data$surface), range, na.rm = TRUE)
  overlap <- max(bounds[1, ]) <= min(bounds[2, ])
  heading(377, 252, "d", if (overlap) "Spore ratio ranges overlap" else "Spore length / width by group")
  label(39, 277, "Body", 8.5)
  label(755, 277, "Median", 8.5)
  label(552, 277, "Line = range · Numbers = spore IDs in c", 8.5)
  centers <- 95 + 58*(0:4)
  label(centers, 277, 1:5, 8.5, face = "bold")

  top <- 286
  for (i in seq_along(rows)) {
    if (i == 5) {
      line(c(14,786), rep(top + 4, 2))
      top <- top + 8
    }
    h <- rows[[i]]$height
    y <- top + h/2
    if (i %% 2) {
      grid.rect(400, y, 772, h, default.units = "native", gp = gpar(fill = gray(.967), col = NA))
    }
    for (x in x_ratio(seq(1, 3, .5))) line(c(x,x), c(top,top+h), gray(.88))
    top <- top + h
    body <- data[data$body == bodies[i], ]
    color <- colors[body$surface[1]]
    label(39, y, bodies[i], col = color, face = "bold")
    for (k in body$spore) {
      r <- body[body$spore == k, ]
      if (is.na(r$ratio)) {
        partial <- paste(r$length_um, "×", r$width_um)
        label(centers[k], y, partial, 8)
      } else {
        spore(centers[k], y, r, scale_c)
      }
    }
    marks <- rows[[i]]$marks
    line(range(marks$x), c(y,y), tint(color, .45), .85)
    for (k in seq_len(nrow(marks))) {
      pt <- marks[k, ]
      if (pt$example) oval(pt$x, y+pt$dy, 22.8, 22.8, "white", colors["focus"], 1.5)
      oval(pt$x, y+pt$dy, 16.4, 16.4, color)
      label(pt$x, y+pt$dy, pt$spore, 8, col = "white", face = "bold")
    }
    label(755, y, sprintf("%.2f", median(marks$ratio)))
  }
  for (q in seq(1, 3, .5)) {
    line(rep(x_ratio(q), 2), c(bottom, bottom+5), ink)
    label(x_ratio(q), bottom+17, sprintf("%.1f", q), 8.5)
  }
  line(x_ratio(c(1,3)), c(bottom,bottom), ink)
  line(c(22, 22+5*scale_c), rep(bottom+17, 2), ink, 2)
  label(45, bottom+17, "5 µm", 8.5, "left")
  label(127, bottom+17, "Length × width in µm · NA = missing", 8.5, "left")
  label(14, bottom+41, "Simulated data · Ellipses encode length and width", 8.5, "left", face = "italic")
  label(552, bottom+41, "Length / width", 9.5)
  popViewport()
}

export <- function(data) {
  rows <- lapply(bodies, function(id) position(data[data$body == id, ]))
  bottom <- 286 + sum(vapply(rows, function(row) row$height, numeric(1))) + 8
  height <- 178 * (bottom + 58) / 800
  device <- if (capabilities("cairo")) cairo_pdf else pdf
  device("spores.pdf", width = 178/25.4, height = height/25.4)
  plate(data, rows, bottom)
  invisible(dev.off())
  png("spores.png", width = 178, height = height, units = "mm", res = 300,
      type = if (capabilities("cairo")) "cairo" else getOption("bitmapType"))
  plate(data, rows, bottom)
  invisible(dev.off())
  message("R ", getRversion(), ", ggpubfigs ", packageVersion("ggpubfigs"))
}

if (sys.nframe() == 0) export(records(file.path(here, "simulated.csv")))
