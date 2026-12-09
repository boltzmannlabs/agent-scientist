"""Render evidence-labelled scenes and actual molecular coordinates to a narrated MP4.

Each scene supplies a WAV narration and evidence references. No model or network calls.
"""
import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile
import textwrap
import wave

WIDTH, HEIGHT, FPS = 1920, 1080, 30
DESIGN_WIDTH, DESIGN_HEIGHT = 1280, 720


def read_story(path, *, before_speech=False):
    story = json.loads(path.read_text(encoding='utf-8'))
    scenes = story.get('scenes', [])
    if not scenes or len(scenes) > 30:
        raise ValueError('Provide 1–30 scenes.')
    if story.get('protocol_version') == 2:
        if not any(scene.get('kind') in {'structure', 'motion_3d', 'illustration_3d'} for scene in scenes):
            raise ValueError('Video protocol v2 requires a moving 3D scene from coordinates or a labelled illustrative clip.')
        if any(not scene.get('visual_intent') for scene in scenes):
            raise ValueError('Video protocol v2 requires visual_intent for every scene.')
    if story.get('protocol_version') == 3:
        if not (path.parent / 'case_study_manifest.json').is_file() or not (path.parent / 'claims.json').is_file():
            raise ValueError('Protocol v3 requires case_study_manifest.json and claims.json.')
        purposes = {'hook_and_question', 'primary_3d_structure', 'quantitative_evidence',
                    'negative_or_missing_finding', 'caveats_and_next_step',
                    'hook_and_fold', 'dual_panel_confidence', 'caveats_and_limits', 'closing_next_step',
                    'question_and_fold', 'confidence_and_metrics', 'missing_result',
                    'structural_interpretation', 'limitations_and_next_step'}
        transitions = {'cut', 'cross_dissolve', 'zoom_focus'}
        presets = set()
        for scene in scenes:
            if len(str(scene.get('on_screen_headline', '')).split()) > 6:
                raise ValueError('Scene headlines must contain at most six words.')
            words = str(scene.get('narration', '')).split()
            if not 16 <= len(words) <= 24:
                raise ValueError('Protocol v3 narration must contain 16–24 words per scene.')
            if scene.get('purpose') not in purposes or scene.get('transition') not in transitions:
                raise ValueError('Protocol v3 scenes require a valid purpose and transition.')
            visual = scene.get('visual')
            if not isinstance(visual, dict) or visual.get('layout') not in {'dual_panel', 'single_focus'}:
                raise ValueError('Protocol v3 scenes require a dual_panel or single_focus visual layout.')
            preset = visual.get('molstar_preset')
            if preset:
                if preset in presets:
                    raise ValueError('Protocol v3 forbids duplicate Mol* presets.')
                presets.add(preset)
    for scene in scenes:
        if story.get('protocol_version') == 3:
            scene.setdefault('title', scene.get('on_screen_headline', scene.get('scene_id', 'Scene')))
            scene.setdefault('sources', scene.get('evidence', []))
        if not scene.get('title') or not scene.get('narration') or not scene.get('sources'):
            raise ValueError('Every scene needs title, narration and source references.')
        kind = scene.get('kind', 'text')
        if kind not in {'text', 'chart', 'image', 'structure', 'motion_3d', 'illustration_3d'}:
            raise ValueError('Unknown scene kind.')
        asset_key = {'structure': 'structure', 'image': 'image', 'motion_3d': 'video'}.get(kind)
        if asset_key and not scene.get(asset_key):
            raise ValueError(f'A {kind} scene requires a local {asset_key} file.')
        if kind == 'illustration_3d':
            steps = scene.get('steps')
            if not isinstance(steps, list) or not 2 <= len(steps) <= 5 or any(
                not isinstance(step, str) or not step.strip() or len(step) > 20 for step in steps
            ):
                raise ValueError('Illustrative 3D requires 2–5 short workflow step labels (up to 20 characters each).')
            scene['label'] = 'Illustrative 3D · workflow diagram'
        if scene.get('kind') == 'motion_3d' and not scene.get('video'):
            raise ValueError('A motion_3d scene requires a verified local video clip.')
        if scene.get('kind') == 'motion_3d' and scene.get('visual_origin') not in {'illustrative', 'coordinate_derived'}:
            raise ValueError('A motion_3d scene must declare illustrative or coordinate_derived visual_origin.')
        if scene.get('kind') == 'motion_3d' and scene.get('visual_origin') == 'illustrative' and 'illustrative' not in scene.get('label', '').lower():
            raise ValueError('Illustrative 3D must be labelled on screen.')
        if scene.get('kind') == 'chart':
            values = scene.get('values', [])
            if not values or len(values) > 8 or len(values) != len(scene.get('labels', [])):
                raise ValueError('Charts require 1–8 numeric values and matching labels.')
            if any(not isinstance(v, (float, int)) or not math.isfinite(v) or v < 0 for v in values):
                raise ValueError('Bar values must be finite and nonnegative; use a supplied chart image for other plots.')
            if not scene.get('units'):
                raise ValueError('Chart units or score description required.')
        for key in ('structure', 'image', 'video', *(() if before_speech else ('audio',))):
            if scene.get(key):
                p = Path(scene[key]).expanduser()
                p = p if p.is_absolute() else path.parent / p
                scene[key] = str(p.resolve(strict=True))
        if before_speech:
            if kind == 'structure':
                structure_mesh(structure_points(scene['structure']))
            elif kind == 'image':
                from PIL import Image
                with Image.open(scene['image']) as asset:
                    asset.verify()
            elif kind == 'motion_3d':
                import imageio_ffmpeg
                check = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), '-v', 'error', '-xerror',
                    '-protocol_whitelist', 'file,pipe', '-i', scene['video'], '-map', '0:v:0',
                    '-frames:v', '1', '-f', 'null', '-'], capture_output=True, timeout=20)
                if check.returncode:
                    raise ValueError('Could not decode the supplied 3D video clip.')
            continue
        with wave.open(scene['audio'], 'rb') as audio:
            duration = audio.getnframes() / audio.getframerate()
        if not 0 < duration <= 180:
            raise ValueError('Each narration WAV must be between 0 and 180 seconds.')
        scene['duration'] = duration
    if not before_speech and sum(s['duration'] for s in scenes) > 600:
        raise ValueError('Keep videos within ten minutes.')
    return story


def structure_points(path):
    import gemmi
    structure = gemmi.read_structure(str(path))
    chains = []
    if len(structure) == 0:
        raise ValueError('Structure has no models.')
    for chain in structure[0]:
        segments, points = [], []
        previous = None
        for residue in chain:
            atom = next((a for a in residue if a.name.strip() in {'CA', 'P'} and a.altloc in {'\x00', 'A'}), None)
            if atom is None:
                continue
            xyz = (atom.pos.x, atom.pos.y, atom.pos.z)
            if not all(math.isfinite(v) for v in xyz):
                raise ValueError('Nonfinite structure coordinates.')
            if previous and math.dist(previous, xyz) > 8:
                if points: segments.append(points)
                points = []
            points.append(xyz); previous = xyz
        if points: segments.append(points)
        chains.extend(segments)
    count = sum(len(c) for c in chains)
    if count < 2 or count > 20000:
        raise ValueError('Backbone view requires 2–20,000 CA/P atoms. Supply a rendered molecular image for other structures.')
    center = [sum(p[i] for c in chains for p in c) / count for i in range(3)]
    return [[tuple(p[i] - center[i] for i in range(3)) for p in c] for c in chains]


def draw_workflow_3d(draw, steps, progress, font):
    """Project and shade solid steps from an orbiting camera."""
    yaw = 0.55 * math.cos(2 * math.pi * progress)
    cosine, sine = math.cos(yaw), math.sin(yaw)
    corners = [(-1,-1,-1), (1,-1,-1), (1,1,-1), (-1,1,-1),
               (-1,-1,1), (1,-1,1), (1,1,1), (-1,1,1)]
    faces = ((0,1,2,3), (4,5,6,7), (0,1,5,4), (2,3,7,6),
             (0,3,7,4), (1,2,6,5))
    palette = ('#315b7f', '#69bfff', '#416f98', '#a0d7ff', '#285278', '#4f91c4')
    spacing = min(215, 1040 // len(steps))
    centers = [640 + (index - (len(steps) - 1) / 2) * spacing for index in range(len(steps))]
    draw.line((centers[0], 355, centers[-1], 355), fill='#637d9c', width=3)
    for index, (center, label) in enumerate(zip(centers, steps)):
        vertices = []
        for x, y, z in corners:
            z_depth = z * cosine - x * sine
            horizontal = x * cosine + z * sine
            depth = z_depth * 0.91 + y * 0.41
            height = y * 0.91 - z_depth * 0.41
            scale = 53 / (1 - depth * 0.10)
            vertices.append((center + horizontal * scale, 355 - height * scale, depth))
        for face, color in sorted(zip(faces, palette),
                                  key=lambda item: sum(vertices[i][2] for i in item[0])):
            draw.polygon([vertices[i][:2] for i in face], fill=color, outline='#112942', width=2)
        draw.text((center, 355), str(index + 1), font=font(29), fill='#080b15', anchor='mm')
        draw.text((center, 462), label, font=font(17), fill='white', anchor='mt')


def _cross(a, b):
    return (a[1]*b[2] - a[2]*b[1], a[2]*b[0] - a[0]*b[2], a[0]*b[1] - a[1]*b[0])


def _unit(vector):
    length = math.hypot(*vector)
    return tuple(component / (length or 1) for component in vector)


def _smooth_segment(points):
    """Interpolate between deposited sites without joining gaps between segments."""
    for index, (b, c) in enumerate(zip(points, points[1:])):
        a = points[max(0, index - 1)]
        d = points[min(len(points) - 1, index + 2)]
        for t in (0, 1/3, 2/3):
            yield tuple(0.5 * (2*y + (z-x)*t + (2*x-5*y+4*z-w)*t*t
                               + (w-x+3*y-3*z)*t*t*t)
                        for x, y, z, w in zip(a, b, c, d))
    yield points[-1]


def structure_mesh(segments):
    """Build a shaded tube around the Cα/P path, with one mesh per unbroken segment."""
    radius = max(math.hypot(*point) for points in segments for point in points) or 1
    tube = max(0.24, min(0.65, radius * 0.03))
    palette = ((77, 193, 230), (235, 156, 108), (147, 218, 162), (194, 162, 236))
    meshes = []
    # Large structures use fewer vertices per residue to bound per-frame work.
    detailed = sum(map(len, segments)) <= 2000
    sides = 8 if detailed else 5
    circle = [(math.cos(math.tau*i/sides), math.sin(math.tau*i/sides)) for i in range(sides)]
    for segment, points in enumerate(segments):
        if len(points) < 2:
            continue
        path = list(_smooth_segment(points)) if detailed else points
        vertices, normals = [], []
        across = None
        for index, point in enumerate(path):
            before = path[max(0, index - 1)]
            after = path[min(len(path) - 1, index + 1)]
            tangent = _unit(tuple(b-a for a, b in zip(before, after)))
            if not any(tangent):
                continue
            if across is None:
                reference = (1, 0, 0) if abs(tangent[0]) < 0.8 else (0, 1, 0)
            else:
                reference = across
            up = _cross(tangent, reference)
            if math.hypot(*up) < 1e-6:
                reference = (1, 0, 0) if abs(tangent[0]) < 0.8 else (0, 1, 0)
                up = _cross(tangent, reference)
            up = _unit(up)
            across = _cross(up, tangent)
            for cos, sin in circle:
                normal = tuple(cos*a + sin*b for a, b in zip(across, up))
                normals.append(normal)
                vertices.append(tuple(p + tube*n for p, n in zip(point, normal)))
        faces = [(start+i, start+(i+1)%sides, start+sides+(i+1)%sides, start+sides+i)
                 for start in range(0, len(vertices) - sides, sides) for i in range(sides)]
        surface = [(face, _unit(tuple(sum(normals[i][axis] for i in face) for axis in range(3))))
                   for face in faces]
        meshes.append((vertices, surface, palette[segment % len(palette)]))
    if not any(faces for _, faces, _ in meshes):
        raise ValueError('Structure has no continuous backbone segment to display.')
    return meshes, radius + tube


def draw_structure(draw, mesh, progress):
    meshes, radius = mesh
    yaw = math.tau * progress + 0.5
    cosine, sine = math.cos(yaw), math.sin(yaw)
    tilt = 0.23 + 0.14 * math.sin(yaw)
    pitch_cos, pitch_sin = math.cos(tilt), math.sin(tilt)

    def camera(point):
        x, y, z = point
        depth = z*cosine - x*sine
        return x*cosine + z*sine, y*pitch_cos-depth*pitch_sin, y*pitch_sin+depth*pitch_cos

    polygons = []
    for vertices, faces, color in meshes:
        projected = []
        for point in vertices:
            x, y, depth = camera(point)
            zoom = (272 / radius) / (1 - 0.14*depth/radius)
            projected.append((862+x*zoom, 348-y*zoom, depth))
        for face, normal in faces:
            nx, ny, nz = camera(normal)
            if nz <= -0.14:
                continue
            vertices_2d = [projected[i] for i in face]
            depth = sum(point[2] for point in vertices_2d) / 4
            light = max(0, -0.42*nx + 0.50*ny + 0.76*nz)
            shade = (0.48 + 0.49*light) * (0.89 + 0.11*depth/radius)
            highlight = 57*max(0, light)**12
            fill = tuple(min(255, round(channel*shade + highlight)) for channel in color)
            polygons.append((depth, [p[:2] for p in vertices_2d], fill))
    for _, polygon, color in sorted(polygons, key=lambda item: item[0]):
        draw.polygon(polygon, fill=color)


def frame(scene, t, coords=None, font_path=None, motion_frame=None):
    from PIL import Image, ImageDraw, ImageFont, ImageOps
    image = Image.new('RGB', (DESIGN_WIDTH, DESIGN_HEIGHT), '#080b15')
    d = ImageDraw.Draw(image)
    font = lambda size: ImageFont.truetype(font_path, size) if font_path else ImageFont.load_default(size=size)
    d.text((52, 28), 'AGENT SCIENTIST · RESEARCH EXPLAINER', font=font(18), fill='#fe6ba6')
    kind = scene.get('kind', 'text')
    visual = scene.get('visual') or {}
    title = textwrap.wrap(scene['title'], 24 if kind == 'structure' else 58)
    if kind != 'structure' and len(title) > 2:
        raise ValueError('Shorten scene title to fit two lines.')
    if kind != 'structure':
        d.multiline_text((52, 64), '\n'.join(title), font=font(32), fill='white', spacing=6)
    if kind == 'structure':
        dual = visual.get('layout') == 'dual_panel'
        if motion_frame is None:
            d.ellipse((594, 80, 1130, 616), fill='#0c1425', outline='#172741', width=2)
            draw_structure(d, coords, t / scene['duration'])
            representation = '3D BACKBONE  /  FIRST MODEL'
            detail = 'C-alpha / P path from source coordinates'
        else:
            if dual:
                image.paste(motion_frame.resize((560, 500)), (35, 125))
            else:
                image.paste(motion_frame, (562, 80))
            representation = 'MOL*  /  STRUCTURE ORBIT'
            detail = 'Model from source coordinates'
        # Keep the title and labels in a separate region from the structure.
        size = 40 if len(title) <= 3 else 30
        d.rectangle((52, 185, 98, 189), fill='#69bfff')
        d.multiline_text((52, 212), '\n'.join(title), font=font(size), fill='white', spacing=9)
        d.text((52, 515), representation, font=font(19), fill='#a4d9f1')
        d.text((52, 547), detail, font=font(17), fill='#b6c4dc')
        preset = visual.get('molstar_preset', scene.get('molstar_preset', 'global_secondary_structure'))
        if preset == 'plddt_confidence_coloring':
            d.text((575, 92), 'pLDDT confidence', font=font(17), fill='white')
            for x, color, label in ((575, '#0053D6', '≥0.90'), (670, '#65CBF3', '0.70–0.89'),
                                    (785, '#FFDB13', '0.50–0.69'), (900, '#FF7D45', '<0.50')):
                d.rectangle((x, 120, x + 14, 134), fill=color)
                d.text((x + 19, 117), label, font=font(13), fill='#dce6fa')
        if preset == 'region_focus_zoom':
            d.text((575, 145), 'Focused region · inspect low-confidence loop', font=font(16), fill='#ffcf86')
        if dual and isinstance(visual.get('chart'), dict):
            chart = visual['chart']; labels = chart.get('labels', []); values = chart.get('values', [])
            if labels and len(labels) == len(values):
                d.text((650, 175), str(chart.get('title', 'Verified metrics'))[:35], font=font(24), fill='white')
                maximum = max(values) or 1
                for index, (label, value) in enumerate(zip(labels[:6], values[:6])):
                    y = 235 + index * 48
                    d.text((650, y), str(label)[:18], font=font(16), fill='#dce6fa')
                    end = 820 + max(1, int(300 * float(value) / maximum))
                    d.rectangle((820, y, end, y + 22), fill='#69bfff')
                    d.text((end + 8, y - 2), f'{value:g}', font=font(15), fill='white')
    elif kind == 'illustration_3d':
        draw_workflow_3d(d, scene['steps'], t / scene['duration'], font)
    elif kind == 'motion_3d':
        if motion_frame is None:
            raise ValueError('The 3D clip did not provide a frame.')
        image.paste(motion_frame, (75, 160))
    elif kind == 'image':
        with Image.open(scene['image']) as source:
            panel = ImageOps.contain(source.convert('RGB'), (1130, 385))
            image.paste(panel, ((WIDTH-panel.width)//2, 155))
    elif kind == 'chart':
        values = scene['values']; maximum = max(values) or 1
        for i, (label, value) in enumerate(zip(scene['labels'], values)):
            y = 165 + i * 47
            d.text((55,y), str(label)[:25], font=font(18), fill='white')
            end = 350 + max(1, int(650 * value / maximum))
            d.rectangle((350,y,end,y+26), fill='#69bfff')
            d.text((end+10,y), f'{value:g}', font=font(18), fill='white')
        d.text((55,555), str(scene['units'])[:90], font=font(18), fill='#b6c4dc')
    else:
        lines = textwrap.wrap(scene.get('body', scene['narration']), 73)
        if len(lines) > 9:raise ValueError('Text scene is too dense; split into more scenes.')
        d.multiline_text((65,170), '\n'.join(lines),font=font(27),fill='#dce6fa',spacing=12)
    label = scene.get('label', 'Research summary')
    d.text((52,600), label[:100], font=font(20), fill='#ffcf86')
    refs = 'Sources: ' + '; '.join(map(str, scene['sources']))
    if len(refs)>160: refs=refs[:145]+'… (sources.json)'
    d.multiline_text((52,638), '\n'.join(textwrap.wrap(refs,110)),font=font(15),fill='#aab9d1',spacing=3)
    d.rectangle((0,HEIGHT-5,int(WIDTH*t/scene['duration']),HEIGHT),fill='#fe6ba6')
    return image.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)


def stamp(seconds):
    ms = round(seconds*1000); hours, ms = divmod(ms,3600000); minutes, ms=divmod(ms,60000); sec,ms=divmod(ms,1000)
    return f'{hours:02}:{minutes:02}:{sec:02}.{ms:03}'


def molstar_frames(structure, folder, frames, preset='global_secondary_structure'):
    node = os.environ.get('AGSCI_MOLSTAR_NODE')
    web = os.environ.get('AGSCI_MOLSTAR_WEB')
    cache = os.environ.get('AGSCI_MOLSTAR_BROWSER_CACHE')
    if not (node and web and cache):
        return []
    folder.mkdir()
    format = 'pdb' if Path(structure).suffix.lower() in {'.pdb', '.ent'} else 'mmcif'
    try:
        subprocess.run([node, str(Path(__file__).with_name('molstar.mjs')), web, cache, structure,
                        format, str(folder), str(frames), preset], check=True, timeout=240,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        images = sorted(folder.glob('*.png'))
        if len(images) != frames:
            raise ValueError('Mol* did not return all orbit frames.')
        if len(images) > 1 and images[0].read_bytes() == images[len(images)//2].read_bytes():
            raise ValueError('Mol* did not return a changing orbit.')
        return images
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        detail = (getattr(error, 'stderr', None) or str(error)).strip().splitlines()
        print('Mol* export unavailable. Using shaded backbone. ' +
              ' '.join(detail[:8])[:500], flush=True)
        return []


def render(story_path, output):
    import imageio_ffmpeg
    from PIL import Image
    story_data = json.loads(story_path.read_text(encoding='utf-8'))
    if story_data.get('protocol_version') == 3:
        import importlib.util
        lint_path = Path(__file__).with_name('lint_explain_video.py')
        spec = importlib.util.spec_from_file_location('_research_video_lint', lint_path)
        linter = importlib.util.module_from_spec(spec); spec.loader.exec_module(linter)
        linter.lint(story_path)
    story = read_story(story_path)
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    if output.exists():raise FileExistsError('Choose a new output path; existing videos are never overwritten.')
    output.parent.mkdir(parents=True, exist_ok=True)
    fonts = story.get('font')
    with tempfile.TemporaryDirectory(prefix='render-',dir=output.parent) as tmp:
        tmp=Path(tmp); clips=[]; captions=['WEBVTT','']; cursor=0; transcript=[]
        orbits = {}
        for i, scene in enumerate(story['scenes']):
            coords, orbit = None, []
            frame_count = math.ceil(scene['duration'] * FPS)
            if scene.get('kind') == 'structure':
                structure = scene['structure']
                preset = (scene.get('visual') or {}).get('molstar_preset', scene.get('molstar_preset', 'global_secondary_structure'))
                if (structure, preset) not in orbits:
                    orbits[(structure, preset)] = molstar_frames(structure, tmp / f'orbit-{i}', min(144, frame_count), preset)
                orbit = orbits[(structure, preset)]
                scene['structure_renderer'] = 'molstar' if orbit else 'shaded_backbone'
                if not orbit:
                    coords = structure_mesh(structure_points(structure))
            clip = tmp/f'{i:03}.mp4'; clips.append(clip)
            cmd=[ffmpeg,'-hide_banner','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24',
                 '-s',f'{WIDTH}x{HEIGHT}','-r',str(FPS),'-i','pipe:0','-i',scene['audio'],
                 '-c:v','libx264','-preset','fast','-crf','22','-pix_fmt','yuv420p','-c:a','aac','-shortest','-y',str(clip)]
            with (tmp/'encoder.log').open('wb') as log:
                process=subprocess.Popen(cmd,stdin=subprocess.PIPE,stderr=log)
                motion = None
                try:
                    if scene.get('kind') == 'motion_3d':
                        motion_cmd = [ffmpeg, '-hide_banner', '-loglevel', 'error',
                                      '-protocol_whitelist', 'file,pipe', '-stream_loop', '-1',
                                      '-i', scene['video'], '-an', '-vf',
                                      'scale=1130:385:force_original_aspect_ratio=decrease,pad=1130:385:(ow-iw)/2:(oh-ih)/2',
                                      '-r', str(FPS), '-f', 'rawvideo', '-pix_fmt', 'rgb24', 'pipe:1']
                        motion = subprocess.Popen(motion_cmd, stdout=subprocess.PIPE, stderr=log)
                    for n in range(frame_count):
                        visual = None
                        if orbit:
                            with Image.open(orbit[n*len(orbit)//frame_count]) as frame_image:
                                visual = frame_image.convert('RGB')
                        elif motion:
                            size = 1130 * 385 * 3
                            raw = motion.stdout.read(size)
                            if len(raw) != size:
                                raise ValueError('The 3D clip could not be decoded; inspect its MP4 and renderer log.')
                            visual = Image.frombytes('RGB', (1130, 385), raw)
                        process.stdin.write(frame(scene,n/FPS,coords,fonts,visual).tobytes())
                    process.stdin.close()
                    if process.wait()!=0:raise RuntimeError('Encoder failed; check narration format and renderer dependencies.')
                except BaseException:
                    process.kill();process.wait();raise
                finally:
                    if motion:
                        motion.kill();motion.wait()
            words=scene['narration'].split()
            for begin in range(0,len(words),12):
                end=min(begin+12,len(words))
                captions.extend([f'{stamp(cursor+scene["duration"]*begin/len(words))} --> {stamp(cursor+scene["duration"]*end/len(words))}',
                                 ' '.join(words[begin:end]),''])
            transcript.append(scene['title']+'\n'+scene['narration'])
            cursor+=scene['duration']
        listing=tmp/'clips.txt';listing.write_text(''.join(f"file '{p.name}'\n" for p in clips))
        completed=tmp/'complete.mp4'
        subprocess.run([ffmpeg,'-hide_banner','-loglevel','error','-f','concat','-safe','1','-i',str(listing),
                        '-c','copy','-movflags','+faststart','-y',str(completed)],check=True)
        completed.replace(output)
        output.with_suffix('.vtt').write_text('\n'.join(captions),encoding='utf-8')
        output.with_suffix('.narration.txt').write_text('\n\n'.join(transcript),encoding='utf-8')
        output.with_suffix('.sources.json').write_text(json.dumps([
            {'title':s['title'],'sources':s['sources'],'label':s.get('label'),
             **({'structure_renderer': s['structure_renderer']} if 'structure_renderer' in s else {})}
            for s in story['scenes']],indent=2),encoding='utf-8')
    return output


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('storyboard',type=Path);parser.add_argument('output',type=Path,nargs='?')
    parser.add_argument('--check', action='store_true', help='Check storyboard and assets before narration.')
    args=parser.parse_args()
    if args.check == bool(args.output):
        parser.error('Supply an output path to render, or use --check.')
    try:
        if args.check:
            read_story(args.storyboard.resolve(strict=True), before_speech=True)
            print('Storyboard and visual assets passed preflight.')
        else:
            print(render(args.storyboard.resolve(strict=True),args.output.resolve()))
    except (OSError,ValueError,KeyError,subprocess.SubprocessError) as exc:raise SystemExit(f'Video rendering failed: {exc}')
