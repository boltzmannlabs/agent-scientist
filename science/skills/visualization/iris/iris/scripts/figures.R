#!/usr/bin/env Rscript
# Source this file from R or call it with the arguments for figures.py.
# The same Python renderer produces the plates, manifests and PDF checks.
scientific_figure <- local({
  file <- if (sys.nframe() && !is.null(sys.frame(1L)$ofile)) {
    sys.frame(1L)$ofile
  } else {
    sub("^--file=", "", grep("^--file=", commandArgs(), value=TRUE)[1])
  }
  script <- file.path(dirname(normalizePath(file, mustWork=TRUE)), "figures.py")
  function(family, out, data=NULL, settings=NULL, style=NULL, journal="general",
           width_mm=NULL, design=NULL, python=Sys.getenv("FIGURE_PYTHON", "python3"), ...) {
    if (!file.exists(script)) stop("Keep figures.R and figures.py together.")
    if (is.data.frame(data)) {
      if (family=="spatial") stop("Pass a CSV or TSV file next to the calibration image.")
      if (anyDuplicated(names(data))) stop("Source column names must be unique.")
      path <- tempfile(fileext=".csv")
      on.exit(unlink(path), add=TRUE)
      write.csv(data,path,row.names=FALSE,na="NA",fileEncoding="UTF-8")
      data <- path
    }
    opts <- list(out=out,data=data,settings=settings,style=style,journal=journal,
                 "width-mm"=width_mm,design=design)
    args <- c(script,family)
    for (key in names(opts)) {
      value <- opts[[key]]
      if (!is.null(value)) {
        stopifnot(length(value)==1L,!is.na(value))
        args <- c(args,paste0("--",key),as.character(value))
      }
    }
    status <- system2(python,shQuote(args),...)
    code <- if (is.character(status)) attr(status,"status") else status
    if (length(code) && code!=0) stop("Figure command reported a problem. Inspect the preceding message and any preflight file.")
    invisible(normalizePath(out,mustWork=TRUE))
  }
})
if (sys.nframe()==0L) {
  script <- environment(scientific_figure)$script
  python <- Sys.getenv("FIGURE_PYTHON","python3")
  quit(status=system2(python,shQuote(c(script,commandArgs(trailingOnly=TRUE)))))
}
