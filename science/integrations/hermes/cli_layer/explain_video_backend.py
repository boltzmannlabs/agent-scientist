"""Installed-runtime entry for isolated renderer and selected Edge speech setup."""
import argparse
import os
from pathlib import Path
import subprocess

RENDER_REQUIREMENTS = ['Pillow>=11,<13', 'gemmi>=0.7.5,<0.9', 'imageio-ffmpeg>=0.6,<0.8', 'edge-tts==7.3.1']


def prepare(*, speech=False):
    import pm
    from hermes_constants import get_hermes_home
    requirements = [*RENDER_REQUIREMENTS]
    # Both entry points share one PM environment; their dependency sets must match.
    return pm.ensure_environment('research-video', requirements,
        root=Path(get_hermes_home())/'environments/research-video', explicit=True)


def speak(storyboard):
    from hermes_cli.config import load_config_readonly
    config = (load_config_readonly() or {}).get('tts') or {}
    provider = str(config.get('provider') or 'edge').strip().lower()
    if provider != 'edge':
        raise ValueError(f'The selected speech provider is {provider}. Use its native text_to_speech tool; no provider was switched.')
    edge = config.get('edge') or {}
    voice = edge.get('voice') or 'en-US-AriaNeural'
    speed = float(edge.get('speed', config.get('speed', 1.0)))
    if not 0.5 <= speed <= 2:
        raise ValueError('Speech speed must be between 0.5 and 2.')
    python = prepare(speech=True)
    script = Path(__file__).resolve().parent.parent/'skills/sci-distribution/research-explainer/scripts/speak.py'
    subprocess.run([str(python), str(script), str(storyboard.resolve(strict=True)),
                    '--voice', voice, '--rate', f'{round((speed-1)*100):+d}%'], check=True)


def render_video(storyboard, output):
    """Own interpreter selection for both stages; never render after failed speech."""
    storyboard = storyboard.resolve(strict=True)
    output = output.resolve()
    if output.exists():
        raise ValueError('Output already exists. Choose a new MP4 name.')
    speak(storyboard)
    render_prepared(storyboard, output)


def render_prepared(storyboard, output):
    """Compose existing WAVs and prefer Mol* when the local video tools are ready."""
    import pm

    python = prepare()
    build = Path(__file__).resolve().parents[1]
    script = build/'skills/sci-distribution/research-explainer/scripts/render.py'
    workspace = build.parents[1]
    web = workspace/'distribution/ui/web'
    env = os.environ.copy()
    # Node and the browser are optional. Rendering still works on CLI-only installations.
    if (web/'node_modules/molstar/build/viewer/molstar.js').is_file() and (web/'node_modules/playwright').is_dir():
        node = pm.installed_package('node', allow_outdated=True)
        if node and node.binary:
            env.update(AGSCI_MOLSTAR_NODE=str(node.binary), AGSCI_MOLSTAR_WEB=str(web),
                       AGSCI_MOLSTAR_BROWSER_CACHE=str(workspace/'cache/playwright'))
    subprocess.run([str(python), str(script), str(storyboard), str(output)], env=env, check=True)


def prepare_molstar():
    """Install the browser pinned by the existing SCI web workspace."""
    import pm

    workspace = Path(__file__).resolve().parents[3]
    cli = workspace/'distribution/ui/web/node_modules/playwright/cli.js'
    if not cli.is_file():
        raise ValueError('Mol* video setup requires the Agent Scientist web dependencies.')
    node = pm.installed_package('node', allow_outdated=True)
    if not node or not node.binary:
        raise ValueError('Mol* video setup requires the managed Node runtime.')
    env = dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=str(workspace/'cache/playwright'))
    subprocess.run([str(node.binary), str(cli), 'install', 'chromium', '--only-shell'],
                   env=env, check=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='action',required=True)
    sub.add_parser('prepare')
    sub.add_parser('prepare-molstar')
    p=sub.add_parser('speak');p.add_argument('storyboard',type=Path)
    p=sub.add_parser('check');p.add_argument('storyboard',type=Path)
    p=sub.add_parser('run');p.add_argument('storyboard',type=Path);p.add_argument('output',type=Path)
    p=sub.add_parser('render');p.add_argument('storyboard',type=Path);p.add_argument('output',type=Path)
    args=parser.parse_args()
    if args.action=='prepare':print(prepare())
    elif args.action=='prepare-molstar':prepare_molstar()
    elif args.action=='speak':speak(args.storyboard)
    elif args.action=='check':
        script = Path(__file__).resolve().parent.parent/'skills/sci-distribution/research-explainer/scripts/render.py'
        subprocess.run([str(prepare()), str(script), str(args.storyboard.resolve(strict=True)), '--check'], check=True)
    elif args.action=='render':render_prepared(args.storyboard.resolve(strict=True),args.output.resolve())
    else:render_video(args.storyboard,args.output)


if __name__=='__main__':
    try:main()
    except (ValueError,OSError,subprocess.SubprocessError) as error:
        raise SystemExit('Research video setup/speech failed: '+str(error))
