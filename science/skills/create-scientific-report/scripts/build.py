"""Compile SpecDeck Typst sources to PDF and page previews, or preview SVG figures.

  pdf build report.typ [--check | --update-reference]
  pdf build figs/name.svg [figs/another.svg ...]

Uses the bundled template and fonts. Output is published only after compilation
succeeds. No source files or input figures are rewritten.
"""
import argparse
import hashlib
import json
import pathlib
import re
import shutil
import tempfile
import time

import typst
from citations import audit

ASSETS = pathlib.Path(__file__).resolve().parent.parent / 'assets'
PPI = 110


def compiler_options(root):
    return dict(root=str(root), font_paths=[str(ASSETS / 'fonts')],
                ignore_system_fonts=True, package_path=str(ASSETS / 'packages'))


def reject_link(path):
    if path.is_symlink():
        raise ValueError(f'Refusing to replace symbolic link: {path}')


def page_files(directory):
    return sorted(directory.glob('page-*.png'), key=lambda p: int(p.stem.split('-')[1]))


def replace_pages(source, destination, backup):
    """Replace this command's generated directory, retaining it if publication fails."""
    reject_link(destination)
    if destination.exists():
        if not destination.is_dir() or any(not p.is_file() or p.is_symlink() or not re.fullmatch(r'page-\d+\.png', p.name) for p in destination.iterdir()):
            raise ValueError(f'{destination} contains files other than generated page previews; choose a separate report workspace')
        destination.rename(backup)
    try:
        source.rename(destination)
    except BaseException:
        if backup.exists():
            backup.rename(destination)
        raise


def build(src):
    output, pages = src.with_suffix('.pdf'), src.parent / 'pages'
    reject_link(output)
    reject_link(pages)
    with tempfile.TemporaryDirectory(prefix='.specdeck-pdf-', dir=src.parent) as temporary:
        work = pathlib.Path(temporary)
        staged = work / 'pages'
        staged.mkdir()
        kw = compiler_options(src.parent)
        typst.compile(str(src), output=str(work / 'report.pdf'), **kw)
        typst.compile(str(src), output=str(staged / 'page-{p}.png'), format='png', ppi=PPI, **kw)
        if not page_files(staged):
            raise ValueError('Typst produced no page previews')
        # Keep the previous preview set until both output types have compiled.
        replace_pages(staged, pages, work / 'previous-pages')
        try:
            (work / 'report.pdf').replace(output)
        except BaseException:
            shutil.rmtree(pages)
            if (work / 'previous-pages').exists():
                (work / 'previous-pages').rename(pages)
            raise
    return page_files(pages)


def preview(svgs):
    for svg in svgs:
        output = svg.with_suffix('.png')
        reject_link(output)
        # JSON escaping also quotes the filename safely in Typst source.
        content = '#set page(width: auto, height: auto, margin: 0pt)\n#image(' + json.dumps(svg.name, ensure_ascii=False) + ')\n'
        data = typst.compile(content.encode(), format='png', ppi=220, **compiler_options(svg.parent))
        with tempfile.NamedTemporaryFile(prefix='.specdeck-preview-', dir=svg.parent, delete=False) as stream:
            temporary = pathlib.Path(stream.name)
            stream.write(data)
        try:
            temporary.replace(output)
        finally:
            temporary.unlink(missing_ok=True)
        print(output)


def digests(directory):
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in page_files(directory)}


def check(pages, reference):
    before, after = digests(reference), digests(pages)
    for label, names in (
        ('changed', sorted(n for n in before.keys() & after.keys() if before[n] != after[n])),
        ('new', sorted(after.keys() - before.keys())),
        ('missing', sorted(before.keys() - after.keys())),
    ):
        if names:
            print(f'{label}: {", ".join(names)}')
    return before == after


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('sources', nargs='+')
    modes = ap.add_mutually_exclusive_group()
    modes.add_argument('--check', action='store_true')
    modes.add_argument('--update-reference', action='store_true')
    a = ap.parse_args()
    sources = [pathlib.Path(p).absolute() for p in a.sources]
    for source in sources:
        reject_link(source)
        if not source.is_file():
            ap.error(f'No input file: {source}')
    if all(p.suffix.lower() == '.svg' for p in sources):
        if a.check or a.update_reference:
            ap.error('Reference checks apply to Typst reports')
        preview(sources)
        return 0
    if len(sources) != 1 or sources[0].suffix.lower() != '.typ':
        ap.error('Pass one .typ report or one or more .svg figures')
    src = sources[0]
    reference = src.parent / 'reference'
    reject_link(reference)
    if a.check and not reference.is_dir():
        ap.error('No reference/ yet; use --update-reference after reviewing the pages')
    start = time.monotonic()
    pages = build(src)
    print(f'{src.with_suffix(".pdf")}  {len(pages)} pages  ({time.monotonic() - start:.1f} s)')
    try:
        review = audit(src, compiler_options(src.parent))
        for warning in review["warnings"]:
            print(f"Citation warning: {warning}")
    except Exception as exc:
        print(f"Citation warning: check unavailable ({exc}); PDF was built successfully")
    if a.update_reference:
        with tempfile.TemporaryDirectory(prefix='.specdeck-reference-', dir=src.parent) as temporary:
            work = pathlib.Path(temporary)
            shutil.copytree(src.parent / 'pages', work / 'new')
            replace_pages(work / 'new', reference, work / 'old')
        print(f'Reference updated: {reference}')
    elif a.check:
        same = check(src.parent / 'pages', reference)
        print('Pages identical to reference' if same else 'Pages differ from reference; inspect before accepting')
        return 0 if same else 1
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except typst.TypstError as exc:
        raise SystemExit(exc.diagnostic or exc.message)
    except (ValueError, OSError) as exc:
        raise SystemExit(str(exc))
