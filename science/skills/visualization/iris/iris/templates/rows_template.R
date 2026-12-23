#!/usr/bin/env Rscript
# Simulated observations with aligned coating sketches. Dimensions are illustrative.
# Cite Steenwyk & Rokas (2021), doi:10.1128/MRA.00871-21, and Wickham (2016).
suppressPackageStartupMessages({
  library(ggplot2)
  library(ggpubfigs)
})

rows <- data.frame(coating = c("Continuous", "Broken"), worn = c(2, 7), total = c(18, 12))
stopifnot(all(rows$total > 0), all(rows$worn >= 0), all(rows$worn <= rows$total))
rows$pct <- 100 * rows$worn / rows$total
rows$label <- sprintf("%d/%d (%.0f%%)", rows$worn, rows$total, rows$pct)
rows$y <- rev(seq_len(nrow(rows)))
colors <- setNames(friendly_pal("glasbey_twelve")[c(4, 12)], rows$coating)

# Draw the key in the left margin, anchored to the same y positions as the bars.
# x coordinates below zero are illustrative and outside the quantitative axis.
spans <- data.frame(coating = c("Continuous", "Broken", "Broken"),
                    left = c(0, 0, .61), right = c(1, .39, 1))
spans$y <- rows$y[match(spans$coating, rows$coating)]
p <- ggplot(rows, aes(y = y)) +
  geom_col(aes(x = pct, fill = coating), width = .46, orientation = "y") +
  geom_text(aes(x = ifelse(pct > 60, pct - 3, pct + 3), label = label,
                hjust = as.numeric(pct > 60), color = pct > 60), size = 8 / .pt) +
  scale_color_manual(values = c("FALSE" = "black", "TRUE" = "white")) +
  geom_text(aes(x = -75, label = coating), hjust = 0, size = 8 / .pt) +
  geom_rect(aes(ymin = y - .19, ymax = y + .05), xmin = -31, xmax = -6,
            fill = "white", color = "black", linewidth = .2) +
  geom_rect(data = spans, aes(xmin = -31 + 25*left, xmax = -31 + 25*right,
                              ymin = y + .05, ymax = y + .21, fill = coating)) +
  scale_fill_manual(values = colors) +
  annotate("text", x = c(-75, 0), y = nrow(rows) + .83, hjust = 0, size = 8.3 / .pt,
           fontface = "bold", label = c("Coating (sketch)", "Specimens with visible wear")) +
  scale_x_continuous(breaks = seq(0, 100, 25), labels = c("0", "25", "50", "75", "100%")) +
  coord_cartesian(xlim = c(0, 100), ylim = c(.5, nrow(rows) + .5), expand = FALSE, clip = "off") +
  labs(x = NULL, y = NULL) + theme_simple() +
  theme(axis.text.y = element_blank(), axis.ticks.y = element_blank(),
        axis.text.x = element_text(size = 8), axis.line = element_line(linewidth = .2),
        axis.ticks = element_line(linewidth = .2), axis.ticks.length = grid::unit(.7, "mm"),
        legend.position = "none", plot.margin = margin(7, 5, 2, 37, unit = "mm"))

# Compute the label and axis layout once so both devices inherit the same
# spacing. A null device measures text without writing a separate Rplots.pdf.
pdf(NULL, width = 89/25.4, height = 34/25.4)
drawing <- ggplotGrob(p)
invisible(dev.off())

# Keep palette RGB values consistent across raster and vector exports.
if (capabilities("cairo")) options(bitmapType = "cairo")
pdf_device <- if (capabilities("cairo")) cairo_pdf else pdf
ggsave("rows.pdf", drawing, device = pdf_device, width = 89, height = 34, units = "mm")
ggsave("rows.png", drawing, width = 89, height = 34, units = "mm", dpi = 300, bg = "white")
message("ggplot2 ", packageVersion("ggplot2"), ", ggpubfigs ", packageVersion("ggpubfigs"))
