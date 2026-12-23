# Original, unscaled surface keys for grid. The parent viewport must use the
# same physical scale for x and y, with y increasing down the page.
tint <- function(ink, fraction) {
  rgb(t(1 - fraction * (1 - col2rgb(ink) / 255)))
}
oval <- function(x, y, w, h, fill, edge = NA, pt = .8) {
  angle <- seq(0, 2*pi, length.out = 81)
  grid.polygon(x + w/2*cos(angle), y + h/2*sin(angle), default.units = "native",
               gp = gpar(fill = fill, col = edge, lwd = pt/.75))
}

mushroom <- function(x, y, ink, surface) {
  stopifnot(surface %in% c("gills", "pores"))
  if (!isTRUE(dev.capabilities("clippingPaths")$clippingPaths)) {
    stop("Use an R graphics device with clipping paths, such as a recent Cairo device")
  }
  gills <- surface == "gills"
  # A move followed by triples of cubic control points, as in mushrooms.py.
  t <- seq(0, 1, length.out = 33)
  basis <- cbind((1-t)^3, 3*(1-t)^2*t, 3*(1-t)*t^2, t^3)
  path <- function(coords, fill = 0, edge = 1, pt = .65) {
    pts <- matrix(coords, ncol = 2, byrow = TRUE)
    segments <- lapply(seq(1, nrow(pts)-3, by = 3), function(i) basis %*% pts[i:(i+3), ])
    curve <- do.call(rbind, segments)
    if (fill > 0) {
      grid.polygon(x + curve[,1], y + curve[,2], default.units = "native",
                   gp = gpar(fill = tint(ink, fill), col = NA))
    }
    grid.lines(x + curve[,1], y + curve[,2], default.units = "native",
               gp = gpar(col = tint(ink, edge), lwd = pt/.75))
  }

  # Both cap profiles meet the same underside at the rim.
  if (gills) {
    path(c(5,63, 5,49,32,37,51,26, 71,14,77,8,91,10,
           119,12,126,35,151,45, 160,50,170,55,171,63), .89)
    path(c(12,55, 39,36,77,29,83,15), edge = .42, pt = 1.3)
    path(c(36,45, 50,39,61,38,68,31), edge = .43)
  } else {
    path(c(5,63, 6,36,20,28,32,26, 52,5,99,3,126,16, 149,16,169,35,171,63), .86)
    path(c(19,41, 29,29,37,33,44,25, 60,14,86,13,96,17), edge = .42, pt = 1.6)
    path(c(43,31, 54,21,62,22,72,20), edge = .38)
  }
  oval(x+88, y+63, 166, 55, tint(ink, .12), ink, .9)
  if (gills) {
    # Alternate long and short gills along the rim.
    for (i in 0:95) {
      theta <- 2*pi*i/96
      u <- 81*cos(theta)
      v <- 26*sin(theta)
      r <- if (i %% 2) .55 else .11
      path(c(88+r*u,63+r*v, 88+.62*u,63+.62*v+2, 88+.83*u,63+.83*v+1, 88+u,63+v),
           edge = .76, pt = .45)
    }
    path(c(73,60, 84,89,62,126,58,160, 56,174,76,175,80,164,
           80,147,84,99,102,66, 100,59,84,56,73,60), .13)
    path(c(93,69, 80,97,76,150,74,164), edge = .45, pt = 1.8)
    path(c(82,71, 84,94,66,130,64,152), edge = .71, pt = .55)
    path(c(83,99, 80,117,75,136,73,140), edge = .68)
  } else {
    # Pore openings foreshorten in the oblique view.
    for (j in -5:5) for (i in -13:13) {
      u <- 6*i + 3*(j %% 2)
      v <- 4.3*j
      if ((u/78)^2 + (v/24)^2 < 1) oval(x+88+u, y+63+v, 3.9, 2.5, tint(ink, .71))
    }
    path(c(62,63, 73,87,47,121,50,150, 50,174,96,175,103,155,
           115,127,97,92,112,64, 109,55,70,55,62,63), .14)
    path(c(101,67, 87,101,113,151,84,160), edge = .43, pt = 3.2)
    path(c(69,103, 63,124,55,141,62,152), edge = .58)
    for (i in 0:4) {
      u <- 71 + i*7
      path(c(u,69, u-4,79+i*3,u+1,81+i*3,u-6,90+i*5), edge = .58, pt = .5)
    }
  }

  # Tangent leaders point to the source of the enlarged view.
  start <- c(x+140, y+69)
  end <- c(x+158, y+145)
  delta <- end - start
  d <- sqrt(sum(delta^2))
  normal <- c(-delta[2], delta[1])/d
  slope <- (8.5 - 36)/d
  for (side in c(-1, 1)) {
    direction <- slope*delta/d + side*sqrt(1-slope^2)*normal
    seg <- rbind(start + 8.5*direction, end + 36*direction)
    for (k in 1:2) {
      grid.lines(seg[,1], seg[,2], default.units = "native",
                 gp = gpar(col = c("white", ink)[k], lwd = c(1.8, .6)[k]/.75))
    }
  }
  oval(start[1], start[2], 17, 17, NA, "white", 2.3)
  oval(start[1], start[2], 17, 17, NA, ink, .85)
  oval(end[1], end[2], 72, 72, tint(ink, .1))
  lens <- circleGrob(end[1], end[2], r = unit(36, "native"), default.units = "native")
  vp <- current.viewport()
  pushViewport(viewport(xscale = vp$xscale, yscale = vp$yscale, clip = lens))
  if (gills) {
    for (i in -6:6) {
      path(c(119,140+5*i, 144,149+7*i,172,145+9*i,198,149+12*i), edge = .56, pt = 2.3)
      path(c(119,139+5*i, 144,148+7*i,172,144+9*i,198,148+12*i), edge = 1, pt = .75)
      path(c(158,150+8*i, 170,150+9*i,188,153+11*i,198,155+12*i), edge = .87, pt = .75)
    }
  } else {
    for (j in -3:3) for (i in -4:3) {
      u <- x + 158 + 12*i + 6*(j %% 2)
      v <- y + 145 + 10.4*j
      oval(u, v, 10.6, 9.6, tint(ink, .49))
      oval(u+.3, v+.8, 9, 7.8, tint(ink, .97))
    }
  }
  popViewport()
  oval(end[1], end[2], 72, 72, NA, ink, .95)
}
