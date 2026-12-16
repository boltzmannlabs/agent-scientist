// Display conventions describe coordinates; never reorder numerical samples.
export function defaultDirection(axis) {
  return ["nmr_chemical_shift", "ir_wavenumber"].includes(axis.quantity)
    ? "descending"
    : "ascending";
}
export function resolveView(view, datasets) {
  const grid = ["contour", "heatmap"].includes(view.kind);
  const result = { ...view, navigation: view.navigation ?? (grid ? "xy" : "x") };
  for (const key of ["x", "y"]) {
    const settings = view[key] ?? {};
    const directions = new Set(
      view.series.map(({ dataset_id }) =>
        defaultDirection(datasets.get(dataset_id).axes[key]),
      ),
    );
    if (settings.direction === undefined && directions.size > 1)
      throw new Error(
        view.id +
          ": overlaid " +
          key +
          " display conventions differ; specify an explicit direction or use separate views",
      );
    result[key] = {
      direction: settings.direction ?? [...directions][0],
      scale: "linear",
      include_zero: key === "y" && !grid && settings.scale !== "log",
      ...settings,
    };
  }
  return result;
}
