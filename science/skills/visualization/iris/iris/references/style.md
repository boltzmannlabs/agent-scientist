# Plotting setup, themes and attribution

## Setup

R
```r
# install.packages(c("ggplot2", "devtools"))
# devtools::install_github("JLSteenwyk/ggpubfigs")
library(ggplot2)
library(ggpubfigs)
```

Python
```bash
python -m pip install pypubfigs matplotlib "seaborn>=0.13" numpy pandas
```
```python
import matplotlib.pyplot as plt
import seaborn as sns
from pypubfigs import theme_simple
```

For the adaptive figure families, use [the renderer dependencies](../requirements.txt) and [first proof instructions](figure-starters.md). The Python distribution starter also uses this environment. The full gallery was tested with Python 3.12 and R 4.6. The spore illustration in R uses grid clipping paths, which require a capable graphics device such as Cairo.

Check the project environment first. Tell the user before installing packages. Use only the packages needed for this figure.

## Themes

The same theme names exist in both packages. In Python, call the theme function once before plotting. In R, add the theme to the plot.

| Use | Theme |
|---|---|
| Default for publication figures | `theme_simple()` |
| Small panels that must be readable when reduced | `theme_big_simple()` |
| When readers need to read values off the axes | `theme_grid()`, `theme_big_grid()` |

In R, `ggpubfigs::theme_grey()` masks `ggplot2::theme_grey()`. Use the namespaced form `ggpubfigs::theme_grey()` so the intent is explicit.

## Methods and acknowledgment text

Use the project’s scientific writing conventions. Name only tools actually used. Adapt one of these examples.

> Figures were generated in R v4.4.1 using ggplot2 v3.5.1 (Wickham 2016) with themes from ggpubfigs (Steenwyk and Rokas 2021).

> Figures were generated in Python v3.12 using matplotlib v3.9 (Hunter 2007) and seaborn v0.13 (Waskom 2021) with themes from pypubfigs, the Python implementation of ggpubfigs (Steenwyk and Rokas 2021).

Replace each version number with the installed version (`packageVersion("ggplot2")` in R, `matplotlib.__version__` in Python).

## Citations

Cite ggpubfigs for both R and Python figures. Cite the plotting library as well. BibTeX entries are in [references.bib](../references.bib).

- **ggpubfigs (always).** Steenwyk JL, Rokas A. 2021. ggpubfigs: colorblind-friendly color palettes and ggplot2 graphic system extensions for publication-quality scientific figures. *Microbiology Resource Announcements* 10(44):e00871-21. https://doi.org/10.1128/MRA.00871-21
- **ggplot2 (R).** Wickham H. 2016. *ggplot2: Elegant Graphics for Data Analysis*. Springer-Verlag, New York. https://doi.org/10.1007/978-3-319-24277-4
- **matplotlib (Python).** Hunter JD. 2007. Matplotlib: a 2D graphics environment. *Computing in Science & Engineering* 9(3):90-95. https://doi.org/10.1109/MCSE.2007.55
- **seaborn (Python, if used).** Waskom ML. 2021. seaborn: statistical data visualization. *Journal of Open Source Software* 6(60):3021. https://doi.org/10.21105/joss.03021

If other packages are used (e.g., patchwork, ggtree, cowplot), run `citation("pkg")` in R or check the package documentation for the correct reference. Never invent one.
