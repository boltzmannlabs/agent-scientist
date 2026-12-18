"""Tables that read their numbers honestly: the helpers the plan gate and the timeline share.

A table's rows come from the storyboard; every number in a cell must be in the claims ledger, and
so must every number the pipeline computes for the closing row.
"""
import re

VISUALS = ('bar', 'heat', 'image')      # inline bar under a number, tinted cell, structure thumbnail
NUMBER = re.compile(r'-?\d+(?:\.\d+)?')


def numeric(cell) -> float | None:
    """The number a cell shows, without its unit or percent sign; None when it shows none."""
    found = NUMBER.search(str(cell))
    return float(found.group(0)) if found else None


def decimals(cells: list) -> int:
    """The most decimal places a column's cells use."""
    places = [len(found.group(0).partition('.')[2]) for found in (NUMBER.search(str(cell)) for cell in cells) if found]
    return max(places) if places else 0


def footer_row(columns: list[str], rows: list[dict], footer: dict) -> list[str] | None:
    """The closing row: a label first, then the mean of each named column at the column's own precision."""
    cells = [str(footer.get('label') or 'mean')] + [''] * (len(columns) - 1)
    for index, name in enumerate(columns):
        if not index or name not in (footer.get('columns') or []):
            continue
        column = [row['cells'][index] for row in rows]
        values = [value for value in (numeric(cell) for cell in column) if value is not None]
        if not values:
            return None
        cells[index] = f'{sum(values) / len(values):.{decimals(column)}f}'
    return cells


def sort_order(columns: list[str], rows: list[dict], by: str, order: str = 'desc') -> list[int]:
    """Row indices in sorted order; a row without a number stays last."""
    index = columns.index(by)
    keyed = [(numeric(row['cells'][index]) is None, numeric(row['cells'][index]) or 0.0, position)
             for position, row in enumerate(rows)]
    keyed.sort(reverse=order == 'desc')
    return [position for _, _, position in keyed]
