"""Reviewed presentation overlays; the generated native workspace is disposable."""
from pathlib import Path
import hashlib,json,shutil

def apply(root,build,prepared):
    source=prepared/'apps/desktop';original=build/'apps/desktop'
    rows=[]
    def write(name,data):
        path=source/name;path.parent.mkdir(parents=True,exist_ok=True)
        before=original/name
        rows.append({'file':name,'upstream_sha256':hashlib.sha256(before.read_bytes()).hexdigest() if before.exists() else None,
                     'distribution_sha256':hashlib.sha256(data).hexdigest()})
        path.write_bytes(data)
    write('src/components/brand-mark.tsx',(root/'distribution/branding/desktop-brand-mark.tsx').read_bytes())
    html=(original/'index.html').read_text()
    if '<title>Hermes</title>' not in html:raise ValueError('Review the changed native desktop title before branding.')
    write('index.html',html.replace('<title>Hermes</title>','<title>Agent Scientist</title>').replace('/apple-touch-icon.png','/boltzmann-favicon.svg').encode())
    main=(original/'electron/main.ts').read_text()
    if "title: 'Hermes'" not in main:raise ValueError('Review changed native desktop window identity.')
    write('electron/main.ts',main.replace("title: 'Hermes'","title: PRODUCT_IDENTITY.displayName").encode())
    presentation=json.loads((root/'distribution/branding/desktop-presentation.json').read_text())
    intro=(original/'src/components/chat/intro.tsx').read_text()
    if "const WORDMARK = 'HERMES AGENT'" not in intro:raise ValueError('Review changed native desktop introduction.')
    write('src/components/chat/intro.tsx',intro.replace("const WORDMARK = 'HERMES AGENT'","const WORDMARK = "+repr(presentation["wordmark"])).encode())
    presets=(original/'src/themes/presets.ts').read_text()
    for upstream,label in presentation['theme_labels'].items():
        token='label: '+repr(upstream)
        if token not in presets:raise ValueError('Review the changed desktop theme labels before branding.')
        presets=presets.replace(token,'label: '+repr(label))
    write('src/themes/presets.ts',presets.encode())
    for name in ('sci-mark-white.svg','sci-mark-black.svg','boltzmann-favicon.svg'):
        write('public/'+name,(root/'distribution/branding'/name).read_bytes())
    # These SCI authoring/view operations are CLI workflows, as in the source
    # product. Do not advertise an executable desktop slash action for them.
    registry=json.loads((original/'src/lib/desktop-slash-registry.json').read_text())
    for command in ('activate','profile_list','create_profile','update_profile','create_subagent',
                    'update_subagent','subagent','subagents','add_tool','add_mcp','add_skill','export-chat','side','rename'):
        registry['/'+command]='terminal'
    write('src/lib/desktop-slash-registry.json',(json.dumps(registry,indent=2,sort_keys=True)+'\n').encode())
    icons=root/'distribution/branding/desktop-icons'
    for path in sorted(icons.rglob('*')):
        if path.is_file() and path.suffix in {'.png','.ico','.icns'}:
            write('assets/'+path.relative_to(icons).as_posix(),path.read_bytes())
    for path in sorted((root/'distribution/branding/desktop-public').iterdir()):
        if path.is_file():write('public/'+path.name,path.read_bytes())
    (prepared/'.sci-branding.json').write_text(json.dumps(rows,indent=2)+'\n')
