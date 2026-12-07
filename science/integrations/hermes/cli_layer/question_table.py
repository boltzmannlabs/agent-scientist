"""Terminal-width tables over the existing native choice and keyboard state."""
from rich.cells import cell_len, set_cell_size

from tools.ansi_strip import sanitize_display_text


def _fit(value, width):
    text = sanitize_display_text(str(value)).replace('\t', ' ')
    if cell_len(text) > width:
        return set_cell_size(text, max(0, width - 1)) + '…'
    return set_cell_size(text, width)


def render_table(cli, table):
    from prompt_toolkit.application import get_app_session
    from hermes_cli.cli_render import _wrap_panel_text
    from science_layer.picker_panel import _Panel
    from science_layer.picker_viewport import visible_panel_rows

    state = cli._clarify_state
    output = getattr(getattr(cli, '_app', None), 'output', None) or get_app_session().output
    size = output.get_size()
    box_width = max(10, size.columns - 4)
    width = box_width - 2
    choices, selected = state['choices'], state.get('selected', 0)
    records = table['rows']
    columns = table['columns']
    fixed = sum(column[1] or 0 for column in columns)
    flexible = sum(column[1] is None for column in columns)
    remaining = width - 2 - (len(columns) - 1) * 2 - fixed
    wide = remaining >= 18 * flexible
    widths = [column[1] or remaining // max(1, flexible) for column in columns]

    def cells(values):
        return '  '.join(_fit(value, cell_width) for value, cell_width in zip(values, widths))

    controls = []
    for index, choice in enumerate(choices):
        if choice not in records:
            controls.append(('◉ ' if index == selected else '○ ') + sanitize_display_text(choice))
    control_rows, line = [], ''
    for control in controls:
        if line and cell_len(line) + 2 + cell_len(control) > width:
            control_rows.append(line)
            line = ''
        line = line + '  ' + control if line else control
    if line:
        control_rows.append(line)
    summary = _wrap_panel_text(sanitize_display_text(table['summary']), width)
    rows, selected_row = [], 0
    for index, choice in enumerate(choices):
        if choice not in records:
            continue
        active = index == selected
        if active:
            selected_row = len(rows)
        style = 'class:clarify-selected' if active else 'class:clarify-choice'
        marker = '❯ ' if active else '  '
        record = records[choice]
        if wide:
            lines = [sanitize_display_text(str(value)).splitlines() or [''] for value in record['cells']]
            for line in range(max(map(len, lines))):
                values = [value[line] if line < len(value) else '' for value in lines]
                rows.append((style, (marker if line == 0 else '  ') + cells(values)))
        else:
            for line, value in enumerate(record['compact']):
                rows.append((style, (marker if line == 0 else '  ') + _fit(value, width - 2)))
    if not rows:
        rows = [('class:clarify-hint', 'No matching runs.')]
    chrome = 3 + len(summary) + len(control_rows) + (2 if wide else 0)
    rows = visible_panel_rows(state, rows, selected_row, panel_chrome=chrome)
    panel = _Panel('class:clarify-border', box_width, sanitize_display_text(table['title']), 'class:clarify-title')
    for text in summary:
        panel.row('class:clarify-hint', text)
    for text in control_rows:
        panel.row('class:clarify-hint', text)
    if wide:
        panel.row('class:clarify-question', '  ' + cells([column[0] for column in columns]))
        panel.row('class:clarify-border', '─' * width)
    for style, text in rows:
        panel.row(style, text)
    hint = '↑/↓ select · Enter open/confirm · Esc close' if width >= 44 else '↑↓ select · Enter · Esc close'
    panel.row('class:clarify-hint', hint)
    return panel.close()
