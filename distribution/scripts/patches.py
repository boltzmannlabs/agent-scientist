"""Apply reviewed generic patches only to disposable assembled runtime trees."""
from pathlib import Path
import argparse,hashlib,json,os,subprocess,shutil,tempfile
ROOT=Path(__file__).resolve().parents[2]

def _isolated_git_env(cwd):
    env={k:v for k,v in os.environ.items() if k not in {'GIT_DIR','GIT_WORK_TREE'}}
    env['GIT_CEILING_DIRECTORIES']=str(Path(cwd).resolve().parent)
    return env

def verify_series(build,records):
    """Later patches may extend earlier seams; verify the ordered series without changing the runtime."""
    if not records:return
    files=set()
    for row in records:
        for line in (ROOT/row['source']).read_text(encoding='utf-8').splitlines():
            if line.startswith(('+++ b/','--- a/')):
                relative=Path(line[6:])
                if relative.is_absolute() or '..' in relative.parts:raise ValueError('Unsafe patch path')
                files.add(relative)
    cache=ROOT.parent/'cache';cache.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='sci-patch-check-',dir=cache) as temporary:
        scratch=Path(temporary)
        for relative in files:
            source=build/relative
            if source.exists():
                if source.is_symlink():raise ValueError('Patched source must not be linked')
                (scratch/relative).parent.mkdir(parents=True,exist_ok=True)
                shutil.copy2(source,scratch/relative)
        # Same flags as the apply loop: a strict plain apply here would disagree with the
        # applied result on Windows (global autocrlf), breaking every reverse check.
        def _apply_command(reverse):
            command=['git','-c','core.autocrlf=false','apply','--ignore-whitespace','--whitespace=nowarn']
            if reverse:command.append('--reverse')
            return command
        for rows,reverse in ((reversed(records),True),(records,False)):
            for row in rows:
                subprocess.run([*_apply_command(reverse),str(ROOT/row['source'])],cwd=scratch,env=_isolated_git_env(scratch),check=True)
        for relative in files:
            expected=build/relative;actual=scratch/relative
            if expected.exists()!=actual.exists() or (expected.exists() and expected.read_bytes()!=actual.read_bytes()):
                raise ValueError('Patch series does not reproduce '+str(relative))

def apply(build,*,verify=True):
    manifest=build/'.sci-patches.json'
    records=json.loads(manifest.read_text()) if manifest.exists() else []
    applied={r['patch']:r for r in records}
    for row in records:
        row.setdefault('source','distribution/patches/'+row['patch'])
        if hashlib.sha256((ROOT/row['source']).read_bytes()).hexdigest()!=row['sha256']:
            raise ValueError('Applied patch changed; assemble a fresh build: '+row['patch'])
    if verify:
        verify_series(build,records)
    version=json.loads((build/'.sci-build.json').read_text())['version']
    commit=json.loads((build/'.sci-build.json').read_text())['commit']
    for patch in sorted((ROOT/'distribution/patches').glob('*.patch')):
        if patch.name in {'0013-baseline-plugin-rpc-backport.patch','0014-baseline-rpc-example.patch','0034-baseline-title-ranking-parameter.patch'} and version!='baseline':continue
        source=patch
        variant={('0003-plugin-transport-deadlines.patch','candidate'):'0003-candidate.patch',
                 ('0033-conversation-wire-artifacts.patch','baseline'):'0033-conversation-wire-artifacts-baseline.patch',
                 ('0029-title-search-ranking.patch','baseline'):'0029-title-search-ranking-baseline.patch',
                 ('0030-web-conversation-controls.patch','baseline'):'0030-web-conversation-controls-baseline.patch',
                 ('0012-external-credential-ownership.patch','baseline'):'0012-baseline.patch',
                 ('0083-sci-command-branding.patch','baseline'):'0083-sci-command-branding-baseline.patch',
                 ('0084-loopback-dashboard-owner-identity.patch','baseline'):'0084-loopback-dashboard-owner-identity-baseline.patch',
                 ('0087-remove-dashboard-audio-routes.patch','baseline'):'0087-remove-dashboard-audio-routes-baseline.patch',
                 ('0096-sci-cli-branding.patch','baseline'):'0096-sci-cli-branding-baseline.patch'}.get((patch.name,version))
        if variant:source=patch.parent/'variants'/variant
        if commit == '89488a115aae2d6d5c9cbb2d8547ab4c52149112':
            updated=patch.parent/'variants/main-89488a11'/patch.name
            if updated.is_file():source=updated
        digest=hashlib.sha256(source.read_bytes()).hexdigest()
        if patch.name in applied:
            if applied[patch.name]['sha256']!=digest:
                raise ValueError('Applied patch changed; assemble a fresh build: '+patch.name)
            continue
        # --ignore-whitespace keeps CRLF checkouts on Windows applicable; autocrlf off
        # for this invocation so the applied result matches the locked LF context.
        # --whitespace=nowarn: the line-ending noise is informational only.
        subprocess.run(['git','-c','core.autocrlf=false','apply','--ignore-whitespace','--whitespace=nowarn',str(source)],cwd=build,env=_isolated_git_env(build),check=True)
        records.append({'patch':patch.name,'sha256':digest,'source':str(source.relative_to(ROOT))})
    manifest.write_text(json.dumps(records,indent=2)+'\n')
    # The installer shows this one line beside the step's result; everything else stays in the log.
    print(f'SCI_SUMMARY: {len(records)} patches applied',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('version',choices=['baseline','candidate']);p.add_argument('--skip-verify',action='store_true');a=p.parse_args();apply(ROOT.parent/'builds'/a.version,verify=not a.skip_verify)
