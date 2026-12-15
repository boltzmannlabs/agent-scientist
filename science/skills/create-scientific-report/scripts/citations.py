"""Non-blocking PDF citation checks; compiled references include imported content."""
import json
import pathlib
import re
from collections import Counter
import typst


def without_comments(text):
    # Preserve strings and newlines; ignore nested block comments and line comments.
    out, i, depth, quoted = [], 0, 0, False
    while i < len(text):
        pair = text[i:i+2]
        if depth:
            if pair == '/*': depth += 1; i += 2; continue
            if pair == '*/': depth -= 1; i += 2; continue
            out.append('\n' if text[i] == '\n' else ' '); i += 1; continue
        if not quoted and pair == '/*': depth = 1; i += 2; continue
        if not quoted and pair == '//':
            end = text.find('\n', i)
            i = len(text) if end < 0 else end
            continue
        if quoted and text[i] == '\\' and i+1 < len(text):
            out.extend(text[i:i+2]); i += 2; continue
        if text[i] == '"': quoted = not quoted
        out.append(text[i]); i += 1
    return ''.join(out)


def literal_references(src):
    """Heuristic only: scan the root and literal local includes/imports, not packages."""
    root, pending, seen = src.parent.resolve(), [src], set()
    while pending:
        path = pending.pop().resolve()
        if path in seen or not path.is_relative_to(root) or not path.is_file(): continue
        seen.add(path)
        text = without_comments(path.read_text())
        for line, value in enumerate(text.splitlines(), 1):
            for match in re.finditer(r'\b(?:Fig\.|Figure|Table)\s+\d+\b', value):
                yield f'Possible hand-typed reference "{match[0]}" in {path.relative_to(root)}:{line}; use a cross-reference'
        for match in re.finditer(r'\b(?:include|import)\s+"([^"\n]+\.typ)"', text):
            pending.append(path.parent / match[1])


def audit(src, options):
    figures = json.loads(typst.query(str(src), 'figure', **options))
    refs = json.loads(typst.query(str(src), 'ref', **options))
    counts = Counter(ref.get('target') for ref in refs)
    warnings, items = [], []
    for index, figure in enumerate(figures, 1):
        if figure.get('numbering') is None: continue
        label = figure.get('label')
        kind = 'table' if figure.get('kind') == 'table' else 'figure'
        items.append({'label': label, 'kind': kind, 'citations': counts[label] if label else 0})
        if not label: warnings.append(f'Unlabelled {kind} (document item {index}); add a label to cite it')
        elif not counts[label]: warnings.append(f'Uncited {kind} {label}; cite it in the text or review its relevance')
    warnings.extend(literal_references(src))
    return {'items': items, 'warnings': warnings}
