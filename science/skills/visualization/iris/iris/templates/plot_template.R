#!/usr/bin/env Rscript
# Adaptive box plots with individual values. Keep the profiles beside the templates.
# Run in a working directory. Use --data data.csv --label "Length (mm)" for group,id,value.
suppressPackageStartupMessages({library(ggplot2); library(ggpubfigs); library(grid)})

pack_points <- function(data, panel_width, limits, diameter, max_height, label_widths=NULL) {
  # All distances are in physical mm. Give crowded groups extra room before
  # increasing height. Record exact ties as counts only when they cannot fit.
  pitch <- diameter + .23
  for (count_ties in c(FALSE, TRUE)) {
    parts <- split(data, data$group)
    if (count_ties && !any(vapply(parts, function(x) anyDuplicated(x$value) > 0, logical(1)))) next
    for (h in sort(unique(c(50, 65, 80, 100, 125, 145, max_height)))) {
      if (h > max_height) next
      marks <- vector("list", length(parts))
      widths <- numeric(length(parts))
      for (j in seq_along(parts)) {
        r <- parts[[j]]
        r <- r[order(r$value, r$id), ]
        r$count <- 1L
        if (count_ties) {
          runs <- rle(r$value)$lengths
          r <- r[cumsum(runs), , drop=FALSE]
          r$count <- runs
        }
        step <- if (any(r$count > 1)) max(3.6,pitch) else pitch
        lane <- numeric(nrow(r))
        last <- numeric(0)
        for (i in seq_len(nrow(r))) {
          slot <- which((r$value[i]-last)*h/diff(limits) >= step)[1]
          if (is.na(slot)) slot <- length(last)+1L
          last[slot] <- r$value[i]
          lane[i] <- slot-1
        }
        advance <- if (any(r$count > 1)) 3+2*nchar(max(r$count)) else pitch
        r$u <- (lane + .5)*advance
        extent <- length(last)*advance
        widths[j] <- max(11, 8.2 + extent, if(is.null(label_widths)) 0 else label_widths[j]+1.35)
        r$u <- r$u - extent/2 + 3.1
        r$offset <- -(extent+1.6)/2
        marks[[j]] <- r
      }
      if (sum(widths) > panel_width) next
      widths <- widths + (panel_width - sum(widths))/length(widths)
      centers <- cumsum(widths)-widths/2
      m <- do.call(rbind,marks)
      m$x <- centers[as.integer(m$group)]+m$u
      data$box <- centers[as.integer(data$group)]+vapply(marks,function(d) d$offset[1],numeric(1))[as.integer(data$group)]
      return(list(values=data, marks=m, centers=centers, width=widths, h=h))
    }
  }
  stop("Cannot fit all groups at this width. Increase --width-mm or separate groups on shared scales.")
}

distribution <- function(df, width=89, ylab="Value", large=FALSE, pal=friendly_pal("ito_seven")) {
  stopifnot(all(c("group","id","value") %in% names(df)))
  if (!is.numeric(df$value) || any(is.infinite(df$value)) || any(is.nan(df$value)))
    stop("Use finite numbers or NA for missing values.")
  if (anyNA(df$group) || anyNA(df$id) || any(trimws(df$id)=="") ||
      any(trimws(df$group)=="") || anyDuplicated(df[c("group","id")]))
    stop("Give each observation a unique group and id.")
  if (!is.factor(df$group)) df$group <- factor(df$group)
  if (anyNA(df$value)) message(sum(is.na(df$value)), " missing observations excluded.")
  x <- df[!is.na(df$value), , drop=FALSE]
  counts <- table(x$group)
  if (!nrow(x) || any(counts==0)) stop("Every displayed group needs an observed value.")
  if (length(counts)>length(pal)) stop("Split the groups over panels or use a larger palette.")
  cols <- setNames(pal[seq_along(counts)],levels(x$group))
  domain <- range(x$value)
  margin <- if (diff(domain)>0) diff(domain)*.075 else max(1,abs(domain[1])*.1)
  limits <- domain + c(-margin, margin)
  labels <- paste0(levels(x$group),"\nn = ",as.vector(counts))
  breaks <- pretty(limits,n=5)
  breaks <- breaks[breaks>=limits[1] & breaks<=limits[2]]
  tick_text <- format(breaks,trim=TRUE)
  # Measure the real text before choosing a plotting rectangle. Never open a GUI device.
  pdf(NULL)
  measured <- tryCatch({
    text_mm <- function(t) convertWidth(grobWidth(textGrob(t,gp=gpar(fontsize=7))),"mm",valueOnly=TRUE)
    list(ticks=max(vapply(tick_text,text_mm,numeric(1))), groups=vapply(labels,text_mm,numeric(1)))
  },finally=dev.off())
  area <- width-max(17,ceiling(11.5+measured$ticks))
  diameter <- if (large) 2.45 else 1.28
  layout <- pack_points(x,area,limits,diameter,146,measured$groups)
  m <- layout$marks
  if (any(m$count>1)) message("Multipliers indicate exact ties. The boxes use every nonmissing observation.")
  p <- ggplot(layout$values,aes(x=box,y=value,group=group,fill=group)) +
    geom_boxplot(width=4.5,outlier.shape=NA,alpha=.48,linewidth=.3) +
    (if (any(m$count==1)) geom_point(data=m[m$count==1,,drop=FALSE],aes(x=x,color=group),size=if (large) 3.2 else 1.55,shape=16,stroke=0)) +
    geom_text(data=m[m$count>1,,drop=FALSE],aes(x=x,label=paste0("×",count)),size=2.4) +
    scale_fill_manual(values=cols) + (if (any(m$count==1)) scale_color_manual(values=cols)) +
    scale_x_continuous(limits=c(0,area),breaks=layout$centers,labels=labels,expand=c(0,0)) +
    scale_y_continuous(limits=limits,breaks=breaks,labels=tick_text,expand=c(0,0)) +
    labs(x=NULL,y=ylab) + theme_simple() +
    theme(legend.position="none",panel.grid=element_blank(),plot.margin=margin(1,.45,1,.45,"mm"),
          axis.text=element_text(size=7,color="black"),axis.text.x=element_text(size=7),
          axis.text.y=element_text(size=7),axis.title.y=element_text(size=7),
          axis.line=element_line(linewidth=.27),axis.ticks=element_line(linewidth=.27))
  # Specify the actual occupied plotting area, independent of theme margins.
  draw <- function() {
    grid.newpage()
    table <- ggplotGrob(p)
    panel <- table$layout[table$layout$name=="panel",]
    table$heights[panel$t] <- unit(layout$h,"mm")
    table$widths[panel$l] <- unit(area,"mm")
    total <- convertWidth(sum(table$widths),"mm",valueOnly=TRUE)
    if (total>width+.1) stop("Axis labels exceed width. Shorten the labels or use a wider layout.")
    label_mm <- function(t) convertWidth(grobWidth(textGrob(t,gp=gpar(fontsize=7))),"mm",valueOnly=TRUE)
    if (any(vapply(labels,label_mm,numeric(1)) > layout$width-1) || label_mm(ylab)>layout$h)
      stop("Shorten the labels or increase the plotted width.")
    if (convertHeight(sum(table$heights),"mm",valueOnly=TRUE)>layout$h+19)
      stop("Axis labels exceed height. Shorten the labels or revise the placement.")
    grid.draw(table)
  }
  list(draw=draw,height=layout$h+19,layout=layout)
}

run_template <- function(args) {
  if (length(args)%%2!=0 || any(!args[seq_along(args)%%2==1] %in% c("--journal","--data","--label","--width-mm")))
    stop("Use --journal NAME, --data PATH, --label TEXT or --width-mm NUMBER.")
  option <- function(k,default) if (k %in% args) args[match(k,args)+1] else default
  journal <- option("--journal","general")
  widths <- c(general=89,nature=89,science=121,"science-art"=90,cell=85)
  if (!journal %in% names(widths)) stop("Unknown journal profile.")
  if (journal=="cell") message("Cell dimensions are provisional.")
  width <- as.numeric(option("--width-mm",widths[[journal]]))
  if (!is.finite(width) || width <85 || width>195) stop("Use a width from 85 to 195 mm.")
  if (journal!="general") {
    folder <- dirname(sub("^--file=", "", grep("^--file=", commandArgs(), value=TRUE)[1]))
    profile <- read.csv(file.path(folder,"../references/journal-profiles.csv"))
    sizes <- as.numeric(strsplit(profile$widths_mm[profile$journal==journal],"|",fixed=TRUE)[[1]])
    if (!width %in% sizes) stop("Use a width in the journal profile or choose general.")
  }
  file <- option("--data",NULL)
  if (is.null(file)) {
    set.seed(1)
    df <- data.frame(group=factor(rep(c("Control","Drug A","Drug B"),each=20),
                                   levels=c("Control","Drug A","Drug B")),id=1:60,
                     value=c(rnorm(20,10,2),rnorm(20,13,2),rnorm(20,8,2)))
  } else {
    df <- read.csv(file, colClasses=c(id="character",group="character"),strip.white=TRUE)
  }
  obj <- distribution(df,width,option("--label",if(is.null(file)) "Simulated growth rate (per hour)" else "Value"),
                      journal %in% c("science","science-art"),
                      pal=if (is.null(file)) c("#041840","#993052","#bd820e") else friendly_pal("ito_seven"))
  for (device in c("pdf","png")) {
    if (device=="pdf") {
      maker <- if(capabilities("cairo")) cairo_pdf else pdf
      # These devices quantize page dimensions to whole points. Round instead of truncating.
      inches <- function(mm) (round(mm*72/25.4)+1e-6)/72
      maker("figure.pdf",width=inches(width),height=inches(obj$height))
      message(sprintf("PDF page %.2f mm wide. Place at %.2f mm in the manuscript.",inches(width)*25.4,width))
    } else png("figure.png",width=width,height=obj$height,units="mm",res=300)
    tryCatch(obj$draw(), finally=dev.off())
  }
  message("ggplot2 ",packageVersion("ggplot2")," and ggpubfigs ",packageVersion("ggpubfigs"))
}
if (sys.nframe()==0) run_template(commandArgs(trailingOnly=TRUE))
