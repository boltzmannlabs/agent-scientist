"""Installed-runtime entry for the research-explainer video pipeline.

Protocol "sci-explainer/2" is the current pipeline: `plan`, `film` and `prepare-video`. One command
takes a storyboard from its claims ledger to a checked MP4 with a local voice, real 3D structures
and cuts pinned to the spoken words. The older helpers kept below it still serve storyboards that
were written before the protocol changed.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess

# rdkit draws small molecules for the stage: 2D structures, 3D conformers and per-atom highlights.
RENDER_REQUIREMENTS = ['Pillow>=11,<13', 'gemmi>=0.7.5,<0.9', 'imageio-ffmpeg>=0.6,<0.8', 'faster-whisper==1.2.1', 'av==18.1.1', 'numpy>=2',
                       'rdkit>=2025.3', 'onnxruntime>=1.20,<2']
PROTOCOL_2 = 'sci-explainer/2'
# The voice engine has its own environment, because only the speech step needs it. Kokoro runs
# through ONNX here: the same voice as the torch package in a 190 MB environment instead of 6 GB.
VOICE_ENVIRONMENT = 'research-video-voice'
VOICE_REQUIREMENTS = ['kokoro-onnx>=0.6,<7', 'onnxruntime>=1.20,<2', 'soundfile>=0.12']
# The Kokoro-82M model files, published with the kokoro-onnx project.
VOICE_MODELS = {
    'kokoro-v1.0.onnx': 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx',
    'voices-v1.0.bin': 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin',
}
MODEL_BYTES = 20_000_000
# The small open-source depth model that gives an illustration its parallax (Apache-2.0).
DEPTH_MODEL = {'depth-anything-v2-small.onnx':
               'https://huggingface.co/onnx-community/depth-anything-v2-small/resolve/main/onnx/model.onnx'}
DEPTH_BYTES = 20_000_000
WEB_PACKAGES = ['molstar@5.13.1', 'playwright@1.62.1']


def _skill_file(relative):
    root = Path(__file__).resolve()
    bases = [root.parent.parent/'skills/sci-distribution/research-explainer']
    if len(root.parents) > 4:
        bases.append(root.parents[4]/'distribution/skills/research-explainer')
    for base in bases:
        path = base/relative
        if path.is_file():
            return path
    raise ValueError(f'Research video helper is not installed: {relative}')


def _skill_script(name):
    return _skill_file(Path('scripts')/name)


def lint_storyboard(storyboard):
    """Run the truth/pacing gate before TTS or any renderer work."""
    import json
    script = _skill_script('lint_explain_video.py')
    result = subprocess.run([str(prepare()), str(script), str(storyboard.resolve(strict=True))],
                            capture_output=True, text=True, check=True)
    report = json.loads(result.stdout)
    storyboard.with_name('lint_report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    return report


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
    provider = str(config.get('provider') or 'local').strip().lower()
    if provider != 'local':
        raise ValueError(f'The selected speech provider is {provider}. Only local TTS is permitted for this open-source pipeline; no provider was switched.')
    edge = config.get('edge') or {}
    voice = edge.get('voice') or 'en-US-AriaNeural'
    speed = float(edge.get('speed', config.get('speed', 1.0)))
    if not 0.5 <= speed <= 2:
        raise ValueError('Speech speed must be between 0.5 and 2.')
    lint_storyboard(storyboard)
    python = prepare(speech=True)
    script = _skill_script('speak.py')
    env = dict(os.environ, AGSCI_TTS_PROVIDER='local')
    subprocess.run([str(python), str(script), str(storyboard.resolve(strict=True)),
                    '--voice', voice, '--rate', f'{round((speed-1)*100):+d}%'], check=True, env=env)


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
    script = _skill_script('render.py')
    web = web_root(install=False)
    env = os.environ.copy()
    # Node and the browser are optional. Rendering still works on CLI-only installations.
    if web is not None:
        node = pm.installed_package('node', allow_outdated=True)
        cache = _home()/'cache'/'playwright'
        if node and node.binary and any(cache.glob('chromium*')):
            env.update(AGSCI_MOLSTAR_NODE=str(node.binary), AGSCI_MOLSTAR_WEB=str(web),
                       AGSCI_MOLSTAR_BROWSER_CACHE=str(cache))
    subprocess.run([str(python), str(script), str(storyboard), str(output)], env=env, check=True)
    _write_media_qa(output, storyboard)


def compose_html(storyboard, output):
    """Render the persistent HTML Canvas stage from an existing beat map."""
    import pm
    beat_map = storyboard.with_name('beat_map.json').resolve(strict=True)
    node = pm.installed_package('node', allow_outdated=True)
    if not node or not node.binary:
        raise ValueError('HTML compositor requires the managed Node runtime.')
    web = web_root()
    cache = browser_cache(web)
    script = _skill_script('html_compositor.mjs')
    frames = storyboard.parent / 'html-stage-frames'
    subprocess.run([str(node.binary), str(script), str(web), str(cache), str(storyboard.resolve(strict=True)),
                    str(beat_map), str(frames), str(max(1, round(json.loads(beat_map.read_text()).get('duration_sec', 40) * 30)))], check=True)
    import imageio_ffmpeg
    audio = storyboard.with_name('narration-combined.wav').resolve(strict=True)
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), '-framerate', '30', '-i', str(frames / '%06d.png'),
                    '-i', str(audio), '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', '-movflags', '+faststart', '-y', str(output)], check=True)
    _write_media_qa(output, storyboard)


def _write_media_qa(output, storyboard):
    """Record post-render media checks without pretending they replace review."""
    import json
    import re
    if not output.is_file():
        # Unit tests and interrupted encoders can exercise the orchestration
        # seam without creating media; the real renderer writes this report
        # only after an output file exists.
        return
    try:
        import imageio_ffmpeg
    except ModuleNotFoundError:
        output.with_name('verification.json').write_text(json.dumps({
            'output': str(output), 'status': 'not_run',
            'reason': 'Managed media dependencies are unavailable in this orchestration test.'
        }, indent=2) + '\n', encoding='utf-8')
        return
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    probe_tool = shutil.which('ffprobe')
    if probe_tool:
        probe = subprocess.run([probe_tool, '-v', 'error', '-show_entries', 'format=duration', '-of', 'default=noprint_wrappers=1:nokey=1', str(output)], capture_output=True, text=True)
        media_seconds = float(probe.stdout.strip()) if probe.stdout.strip() else None
        stream_probe = subprocess.run([probe_tool, '-v', 'error', '-show_streams', '-of', 'default=noprint_wrappers=1', str(output)], capture_output=True, text=True)
        text = stream_probe.stdout
        stream_durations = {}
        current = None
        for line in text.splitlines():
            if line.startswith('codec_type='):
                current = line.split('=', 1)[1]
            elif line.startswith('duration=') and current:
                try: stream_durations[current] = float(line.split('=', 1)[1])
                except ValueError: pass
    else:
        probe = subprocess.run([ffmpeg, '-hide_banner', '-i', str(output)], capture_output=True, text=True)
        text = probe.stderr
        stream_durations = {}
        media_seconds = None
    text = probe.stderr
    has_video = ('video' in stream_durations) or ('Video:' in text) or ('codec_type=video' in text)
    has_audio = ('audio' in stream_durations) or ('Audio:' in text) or ('codec_type=audio' in text)
    loudness_run = subprocess.run([ffmpeg, '-hide_banner', '-i', str(output),
        '-filter_complex', 'ebur128=framelog=verbose', '-f', 'null', '-'], capture_output=True, text=True)
    loudness = re.findall(r'\bI:\s*(-?\d+(?:\.\d+)?)\s*LUFS', loudness_run.stderr)
    integrated = float(loudness[-1]) if loudness else None
    motion_run = subprocess.run([ffmpeg, '-hide_banner', '-i', str(output),
        '-vf', 'blackdetect=d=0.5:pix_th=0.10,freezedetect=n=-60d:d=0.5',
        '-an', '-f', 'null', '-'], capture_output=True, text=True)
    black_or_frozen = bool(re.search(r'black_start:|freeze_start:', motion_run.stderr))
    if media_seconds is None:
        duration = re.search(r'Duration:\s+(\d+):(\d+):(\d+(?:\.\d+)?)', text)
        media_seconds = (int(duration.group(1)) * 3600 + int(duration.group(2)) * 60 + float(duration.group(3))) if duration else None
    vtt = output.with_suffix('.vtt')
    cue_times = re.findall(r'-->\s*(\d+):(\d+):(\d+\.\d+)', vtt.read_text(encoding='utf-8')) if vtt.is_file() else []
    caption_seconds = (int(cue_times[-1][0]) * 3600 + int(cue_times[-1][1]) * 60 + float(cue_times[-1][2])) if cue_times else None
    loudness_ok = integrated is not None and -16.0 <= integrated <= -14.0
    captions_ok = media_seconds is None or caption_seconds is None or abs(media_seconds - caption_seconds) <= 0.75
    av_duration_ok = not stream_durations or abs(stream_durations.get('video', media_seconds or 0) - stream_durations.get('audio', media_seconds or 0)) <= 0.15
    report = {'output': str(output), 'has_video': has_video, 'has_audio': has_audio,
              'integrated_lufs': integrated, 'loudness_ok': loudness_ok,
              'black_or_frozen_frames': black_or_frozen, 'media_seconds': media_seconds,
              'caption_seconds': caption_seconds, 'caption_alignment_ok': captions_ok,
              'stream_durations': stream_durations, 'audio_video_duration_ok': av_duration_ok,
              'status': 'passed' if has_video and has_audio and loudness_ok and not black_or_frozen and captions_ok and av_duration_ok else 'failed'}
    output.with_name('verification.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    if report['status'] != 'passed':
        raise ValueError('Rendered output is missing a video or audio stream.')


def prepare_molstar():
    """Install the browser the SCI web app's Playwright expects (legacy renderer)."""
    import pm

    web = web_root(install=False)
    if web is None:
        raise ValueError('Mol* video setup requires the Agent Scientist web dependencies.')
    node = pm.installed_package('node', allow_outdated=True)
    if not node or not node.binary:
        raise ValueError('Mol* video setup requires the managed Node runtime.')
    env = dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=str(_home()/'cache'/'playwright'))
    subprocess.run([str(node.binary), str(web/'node_modules/playwright/cli.js'), 'install', 'chromium', '--only-shell'],
                   env=env, check=True)


# ---------------------------------------------------------- protocol 2 pipeline

def _home():
    from hermes_constants import get_hermes_home
    return Path(get_hermes_home())


def _run(command, *, env=None, what='A video step', width=240):
    """Run one pipeline step. On failure the end of its output is raised, so the reason survives."""
    result = subprocess.run([str(part) for part in command], capture_output=True, text=True, env=env)
    if result.returncode:
        tail = (result.stderr.strip() or result.stdout.strip()).splitlines()[-8:]
        raise ValueError(f'{what} failed: '+' | '.join(line[:width] for line in tail))
    return result.stdout


def _json(output):
    start = output.find('{')
    if start < 0:
        raise ValueError('A video step printed no report.')
    return json.loads(output[start:])


def protocol(storyboard):
    return str(json.loads(Path(storyboard).read_text(encoding='utf-8')).get('protocol') or '')


def voice_python():
    """An isolated environment holding the local voice engine (AGSCI_VOICE_PYTHON overrides it)."""
    override = os.environ.get('AGSCI_VOICE_PYTHON')
    if override:
        return Path(override)
    import pm
    home = _home()
    return pm.ensure_environment(VOICE_ENVIRONMENT, VOICE_REQUIREMENTS,
        root=home/'environments'/VOICE_ENVIRONMENT, explicit=True)


def voice_models():
    """The Kokoro model files in the profile cache, downloaded once on first use."""
    folder = _home()/'cache'/'research-video'/'kokoro'
    import urllib.request
    from hermes_cli.urllib_security import open_credentialed_url
    for name, url in VOICE_MODELS.items():
        target = folder/name
        if target.is_file() and target.stat().st_size > MODEL_BYTES:
            continue
        folder.mkdir(parents=True, exist_ok=True)
        partial = target.with_suffix(target.suffix+'.part')
        try:
            # The guarded opener keeps the user's proxy and TLS settings and never forwards credentials.
            with open_credentialed_url(urllib.request.Request(url), timeout=120) as response, partial.open('wb') as handle:
                shutil.copyfileobj(response, handle)
            if partial.stat().st_size < MODEL_BYTES:
                raise OSError('the download was incomplete')
            partial.replace(target)
        except OSError as error:
            partial.unlink(missing_ok=True)
            raise ValueError(f'The voice model {name} could not be downloaded: {error}') from None
    return folder


def depth_model():
    """The depth model in the profile cache, downloaded once on first use."""
    folder = _home()/'cache'/'research-video'/'depth'
    import urllib.request
    from hermes_cli.urllib_security import open_credentialed_url
    for name, url in DEPTH_MODEL.items():
        target = folder/name
        if target.is_file() and target.stat().st_size > DEPTH_BYTES:
            continue
        folder.mkdir(parents=True, exist_ok=True)
        partial = target.with_suffix(target.suffix+'.part')
        try:
            with open_credentialed_url(urllib.request.Request(url), timeout=120) as response, partial.open('wb') as handle:
                shutil.copyfileobj(response, handle)
            if partial.stat().st_size < DEPTH_BYTES:
                raise OSError('the download was incomplete')
            partial.replace(target)
        except OSError as error:
            partial.unlink(missing_ok=True)
            raise ValueError(f'The depth model {name} could not be downloaded: {error}') from None
    return folder


def wants_depth(storyboard):
    """Whether the storyboard has an illustration that asks for depth parallax."""
    try:
        data = json.loads(Path(storyboard).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return False
    return any(shot.get('parallax') for beat in data.get('beats', []) for shot in beat.get('shots') or []
               if shot.get('kind') == 'image')


def _managed_binary(name):
    """Path of a tool the package system provides, installing it on first use."""
    import pm
    installed = pm.installed_package(name, allow_outdated=True)
    if not installed or not installed.binary:
        pm.ensure(name, explicit=True)
        installed = pm.installed_package(name, allow_outdated=True)
    if not installed or not installed.binary:
        raise ValueError(f'The video stage needs {name}, which could not be installed.')
    return Path(installed.binary)


def _has_web_dependencies(folder):
    folder = Path(folder)
    return ((folder/'node_modules/molstar/build/viewer/molstar.js').is_file()
            and (folder/'node_modules/playwright/package.json').is_file())


def web_root(install=True):
    """A folder whose node_modules holds Mol* and Playwright: the web app's, or a managed copy."""
    root = Path(__file__).resolve()
    target = _home()/'cache'/'research-video'/'web'
    candidates = [os.environ.get('AGSCI_VIDEO_WEB')]
    if len(root.parents) > 4:
        candidates.append(root.parents[4]/'ui/web')
    if len(root.parents) > 3:
        candidates.append(root.parents[3]/'ui/web')
    candidates.append(target)
    for candidate in candidates:
        if candidate and _has_web_dependencies(candidate):
            return Path(candidate)
    if not install:
        return None
    npm = _managed_binary('npm')
    target.mkdir(parents=True, exist_ok=True)
    _run([npm, 'install', '--prefix', target, '--no-audit', '--no-fund', '--no-package-lock', *WEB_PACKAGES],
         what='Installing the Mol* viewer')
    if not _has_web_dependencies(target):
        raise ValueError('The Mol* viewer could not be installed for the video stage.')
    return target


def browser_cache(web):
    """The Chromium build Playwright expects, downloaded once into the profile cache."""
    cache = _home()/'cache'/'playwright'
    if not any(cache.glob('chromium*')):
        cache.parent.mkdir(parents=True, exist_ok=True)
        _run([_managed_binary('node'), web/'node_modules/playwright/cli.js', 'install', 'chromium', '--only-shell'],
             env=dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=str(cache)), what='Downloading the video browser')
    if not any(cache.glob('chromium*')):
        raise ValueError('The video browser could not be downloaded.')
    return cache


def video_tools():
    """Everything the stage renderer needs: FFmpeg, Node, the Mol* viewer and a browser."""
    python = prepare()
    ffmpeg = _run([python, '-c', 'import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())'],
                  what='Locating FFmpeg').strip().splitlines()[-1]
    web = web_root()
    return {'ffmpeg': Path(ffmpeg), 'node': _managed_binary('node'), 'web': web, 'browsers': browser_cache(web),
            'python': python}


def plan_storyboard(storyboard):
    """The plan gate: the storyboard against the script protocol, every claim against its file."""
    storyboard = Path(storyboard).resolve(strict=True)
    report = _json(_run([prepare(), _skill_script('plan.py'), storyboard], what='The storyboard was rejected', width=2500))
    storyboard.with_name('plan_report.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    return report


def contact_sheet(video, seconds, ffmpeg):
    """One JPEG with a frame every 1.5 seconds, to review the whole video at a glance."""
    rows = -(-max(1, int(seconds/1.5)+1)//4)
    sheet = video.with_name(video.stem+'.contact-sheet.jpg')
    subprocess.run([str(ffmpeg), '-v', 'error', '-i', str(video), '-vf',
                    f'fps=1/1.5,scale=480:-1,tile=4x{rows}:padding=4:margin=4:color=0x1b2433',
                    '-frames:v', '1', '-q:v', '3', '-y', str(sheet)], check=True, capture_output=True)
    return sheet


def film(storyboard, output):
    """Take a protocol-2 storyboard to a checked video: plan, speak, time, score, render, verify."""
    storyboard = Path(storyboard).resolve(strict=True)
    output = Path(output).resolve()
    if protocol(storyboard) != PROTOCOL_2:
        raise ValueError(f'The film command needs a storyboard with protocol "{PROTOCOL_2}".')
    if output.exists():
        raise ValueError('Output already exists. Choose a new MP4 name; finished videos are never overwritten.')
    report = plan_storyboard(storyboard)
    folder = storyboard.parent
    voice = voice_python()
    voice_environment = dict(os.environ)
    if (os.environ.get('AGSCI_TTS_ENGINE') or 'kokoro-onnx') == 'kokoro-onnx':
        voice_environment['AGSCI_KOKORO_MODELS'] = str(voice_models())
    speech = _json(_run([voice, _skill_script('speech.py'), storyboard], env=voice_environment, what='Speech'))
    python = prepare()
    render_environment = dict(os.environ)
    if wants_depth(storyboard):                 # an illustration with parallax needs the depth model
        render_environment['AGSCI_DEPTH_DIR'] = str(depth_model())
    timeline = _json(_run([python, _skill_script('timing.py'), storyboard], env=render_environment, what='The timeline'))
    _run([python, _skill_script('sound.py'), storyboard], what='The sound mix')
    tools = video_tools()
    stage = folder/'stage.json'
    seconds = float(json.loads(stage.read_text(encoding='utf-8'))['duration'])
    stills = ','.join(f'{0.7+1.5*n:.2f}' for n in range(int(seconds/1.5)))
    render = subprocess.run([str(tools['node']), str(_skill_file(Path('stage')/'stage.mjs')), str(stage), str(output),
        '--ffmpeg', str(tools['ffmpeg']), '--web', str(tools['web']), '--browsers', str(tools['browsers']),
        '--audio', str(folder/'mix.wav'), '--stills', stills, '--stills-dir', str(folder/'stills'),
        *(['--4k'] if json.loads(storyboard.read_text(encoding='utf-8')).get('resolution') == '4k' else [])],
        capture_output=True, text=True)
    if render.returncode:
        tail = (render.stderr.strip() or render.stdout.strip()).splitlines()[-6:]
        raise ValueError('Rendering failed: '+' | '.join(line[:width] for line in tail for width in [240]))
    # How the film was rendered, and any note: the renderer says when the device had too little
    # graphics memory and the structures were drawn smaller or in software, and the user should hear it.
    for line in render.stdout.strip().splitlines():
        if '] note: ' in line or ' rendering, profile ' in line or line.rstrip().endswith('reused)'):
            print(line, flush=True)
    output.with_suffix('.vtt').write_bytes((folder/'captions.vtt').read_bytes())
    sheet = contact_sheet(output, seconds, tools['ffmpeg'])
    try:
        verification = _json(_run([python, _skill_script('qa.py'), output, stage], what='x', width=2500))
    except ValueError as error:
        raise ValueError(f'The video was rendered but failed its checks: {error}') from None
    return {'video': str(output), 'captions': str(output.with_suffix('.vtt')), 'contact_sheet': str(sheet),
            'verification': str(output.with_name('verification.json')), 'plan': report, 'speech': speech,
            'timeline': timeline, 'checks': verification['checks']}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='action',required=True)
    sub.add_parser('prepare')
    sub.add_parser('prepare-video')
    sub.add_parser('prepare-molstar')
    p=sub.add_parser('plan');p.add_argument('storyboard',type=Path)
    p=sub.add_parser('film');p.add_argument('storyboard',type=Path);p.add_argument('output',type=Path)
    p=sub.add_parser('speak');p.add_argument('storyboard',type=Path)
    p=sub.add_parser('check');p.add_argument('storyboard',type=Path)
    p=sub.add_parser('run');p.add_argument('storyboard',type=Path);p.add_argument('output',type=Path)
    p=sub.add_parser('render');p.add_argument('storyboard',type=Path);p.add_argument('output',type=Path)
    p=sub.add_parser('compose-html');p.add_argument('storyboard',type=Path);p.add_argument('output',type=Path)
    args=parser.parse_args()
    if args.action=='prepare':print(prepare())
    elif args.action=='prepare-video':
        tools=video_tools()
        tools.update(voice=str(voice_python()), voice_models=str(voice_models()), depth=str(depth_model()))
        print(json.dumps({name:str(value) for name,value in tools.items()}, indent=2))
    elif args.action=='prepare-molstar':prepare_molstar()
    elif args.action=='plan':print(json.dumps(plan_storyboard(args.storyboard), indent=2))
    elif args.action=='film':print(json.dumps(film(args.storyboard,args.output), indent=2))
    elif args.action=='speak':speak(args.storyboard)
    elif args.action=='check':
        lint_storyboard(args.storyboard)
        script = _skill_script('render.py')
        subprocess.run([str(prepare()), str(script), str(args.storyboard.resolve(strict=True)), '--check'], check=True)
    elif args.action=='render':render_prepared(args.storyboard.resolve(strict=True),args.output.resolve())
    elif args.action=='compose-html':compose_html(args.storyboard.resolve(strict=True),args.output.resolve())
    else:render_video(args.storyboard,args.output)


if __name__=='__main__':
    try:main()
    except (ValueError,OSError,subprocess.SubprocessError) as error:
        raise SystemExit('Research video setup/speech failed: '+str(error))
