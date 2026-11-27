"""Compare distributable visual resources with a SCI source tree, never user state."""
from pathlib import Path
import argparse
import ast
import hashlib
import json
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'distribution/scripts'))
import launch


def main(args):
    if not args.worker:
        home, env = launch.environment(args.runtime, state_set='presentation-audit-'+uuid.uuid4().hex[:8])
        launch.initialize(home)
        return subprocess.call([str(launch.interpreter(args.runtime)), __file__, '--worker',
            '--runtime', args.runtime, '--reference', str(args.reference.resolve())], env=env)
    import hermes_yaml as yaml
    from hermes_cli.skin_engine import SkinConfig
    from science_layer.banner_science import science_welcome_panel
    from science_layer.banner_art import _agentic_sciences_logo
    from rich.console import Console
    from rich.terminal_theme import TerminalTheme
    reference = args.reference
    evidence = ROOT.parent/'evidence/presentation-parity'
    evidence.mkdir(exist_ok=True)
    comparisons = []
    def compare(source, target):
        a, b = reference/source, ROOT/target
        comparisons.append(dict(source=source, target=target, identical=a.read_bytes()==b.read_bytes(),
            source_sha256=hashlib.sha256(a.read_bytes()).hexdigest(),
            distribution_sha256=hashlib.sha256(b.read_bytes()).hexdigest()))
    for folder, target in [('web/src','ui/web/src'), ('web/public','ui/web/public')]:
        for source in sorted((reference/folder).rglob('*')):
            if source.is_file() and source.suffix in {'.css','.svg','.png','.ico','.woff','.woff2'}:
                relative = source.relative_to(reference/folder)
                compare((Path(folder)/relative).as_posix(), (Path(target)/relative).as_posix())
    for source in sorted((reference/'apps/desktop/assets').rglob('*')):
        if source.is_file() and source.suffix in {'.png','.ico','.icns'}:
            relative=source.relative_to(reference/'apps/desktop/assets')
            compare(('apps/desktop/assets'/relative).as_posix(),
                ('distribution/branding/desktop-icons'/relative).as_posix())
    for name in ('science-terminal-art.json','boltzmann-spin.json'):
        compare('sci_cli/data/'+name,'science/integrations/hermes/cli_layer/data/'+name)
    compare('apps/desktop/src/components/brand-mark.tsx','distribution/branding/desktop-brand-mark.tsx')
    original = yaml.safe_load((reference/'assets/skins/neon-theme.yaml').read_text())
    packaged = yaml.safe_load((ROOT/'distribution/branding/neon-theme.yaml').read_text())
    palettes_match = all(original.get(key)==packaged.get(key) for key in ('colors','light_colors'))
    source_style=ast.parse((reference/'sci_cli/cli_tui_mixin.py').read_text())
    style_method=next(n for n in ast.walk(source_style) if isinstance(n,ast.FunctionDef) and n.name=='_tui_set_base_style')
    base_styles_match=ast.literal_eval(style_method.body[1].value)==json.loads(
        (ROOT/'science/integrations/hermes/cli_layer/data/terminal-base-style.json').read_text())
    renderer_matches={}
    for name in ('banner_science.py','welcome_animation.py','terminal_appearance.py','terminal_tables.py','logo_animation.py'):
        before=(reference/'sci_cli'/name).read_text().replace('from sci_cli.', 'from science_layer.').replace('files("sci_cli")', 'files("science_layer")').replace("files('sci_cli')", "files('science_layer')")
        after=(ROOT/'science/integrations/hermes/cli_layer'/name).read_text()
        renderer_matches[name]=ast.dump(ast.parse(before))==ast.dump(ast.parse(after))
    authored = SkinConfig(name='neon-theme', colors=packaged['colors'])
    def rgb(value):return tuple(int(value[n:n+2],16) for n in (1,3,5))
    svg_theme = TerminalTheme(rgb(authored.get_color('background')), rgb(authored.get_color('banner_text')),
        [(0,0,0)]*8, [(255,255,255)]*8)
    renders=[]
    for width in (40,80,120):
        for compact in (False,True):
            console=Console(record=True,width=width,force_terminal=True,color_system='truecolor')
            params=dict(skin=authored,profile='fixture',model='fixture-model',provider='fixture-provider',
                cwd='/fixture/workspace',tool_count=7,skill_count=9,context_length=131072,
                width=width,compact=compact)
            if width>=95:console.print(_agentic_sciences_logo(width))
            console.print(science_welcome_panel(**params))
            name=f'{args.runtime}-welcome-{width}-'+('compact' if compact else 'normal')+'.svg'
            console.save_svg(str(evidence/name),title='Agent Scientist',theme=svg_theme)
            renders.append(name)
    result={'reference':str(reference),'runtime':args.runtime,'palettes_identical':palettes_match,
        'visual_resource_comparisons':comparisons,'renders':renders,
        'terminal_base_style_identical':base_styles_match,'original_renderers_equivalent':renderer_matches,
        'passed':palettes_match and base_styles_match and all(renderer_matches.values()) and all(row['identical'] for row in comparisons),
        'copied_user_state':False}
    (evidence/(args.runtime+'-resource-audit.json')).write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='visual_resource_comparisons'},indent=2))
    return 0 if result['passed'] else 1


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference',type=Path,required=True)
    parser.add_argument('--runtime',choices=['baseline','candidate'],default='candidate')
    parser.add_argument('--worker',action='store_true',help=argparse.SUPPRESS)
    raise SystemExit(main(parser.parse_args()))
