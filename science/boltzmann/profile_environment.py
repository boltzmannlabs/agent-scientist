"""Prepare a native backend without pulling images or sharing another workspace."""
from copy import deepcopy
import json,re,subprocess,time


class ImageUnavailable(ValueError):
    def __init__(self,image):
        self.image=image
        super().__init__(f'Docker image {image} is unavailable locally. The CLI profile wizard can request an approved download. Nothing was created; no host fallback.')


class PreparationCancelled(Exception):
    pass


def docker():
    from tools.environments.docker import find_docker
    executable=find_docker()
    if not executable:raise ValueError('Docker is required. Install/start it and retry; no profile or host fallback was created.')
    return executable


def command(*args):
    try:result=subprocess.run([docker(),*args],capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=15)
    except subprocess.TimeoutExpired:raise ValueError('Docker metadata check timed out. Check/start the configured daemon and retry; no profile or host fallback was created.') from None
    return result


def image_reference(terminal):
    from hermes_cli.config_defaults import DEFAULT_SANDBOX_IMAGE
    image=terminal.get('docker_image') or DEFAULT_SANDBOX_IMAGE
    if not isinstance(image,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._:/@-]{0,511}',image):
        raise ValueError('Set a valid Docker image reference in native terminal configuration.')
    return image


def prepare(terminal):
    prepared=deepcopy(terminal)
    if prepared.get('backend','local')!='docker':return prepared
    if command('version','--format','{{.Server.Version}}').returncode:
        raise ValueError('Docker is not ready. Start the configured daemon and retry; no host fallback.')
    image=image_reference(prepared)
    result=command('image','inspect','--format','{{json .}}','--',image)
    if result.returncode:raise ImageUnavailable(image)
    try:metadata=json.loads(result.stdout)
    except json.JSONDecodeError:raise ValueError('Docker returned invalid image metadata; no profile was created.') from None
    if not isinstance(metadata,dict) or not re.fullmatch(r'sha256:[a-f0-9]{64}',str(metadata.get('Id',''))):
        raise ValueError('Docker returned an invalid image identity; no profile was created.')
    if metadata.get('Config',{}).get('Volumes'):
        raise ValueError('This image declares implicit volumes. Choose an image with explicit project mounts; nothing was created.')
    prepared.update(docker_image=metadata['Id'],docker_image_pinned=True)
    return prepared


def download(image,*,cancel,progress,timeout=900):
    image_reference({'docker_image':image})
    if cancel.is_set():raise PreparationCancelled()
    started=time.monotonic();heartbeat=0
    process=subprocess.Popen([docker(),'pull','--',image],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        while process.poll() is None:
            if cancel.is_set():raise PreparationCancelled()
            elapsed=time.monotonic()-started
            if elapsed>=timeout:raise TimeoutError('Docker download timed out; this client attempt stopped. Cached layers may remain.')
            if elapsed>=heartbeat:
                progress(f'Downloading configured image: {elapsed:.0f}s elapsed. Ctrl+C cancels this attempt; cached layers may remain.')
                heartbeat+=10
            try:process.wait(timeout=.2)
            except subprocess.TimeoutExpired:continue
        if cancel.is_set():raise PreparationCancelled()
        if process.returncode:raise ValueError(f'Docker image download failed (exit {process.returncode}). Check daemon/registry access. No profile was created; cached layers may remain.')
    finally:
        if process.poll() is None:
            process.terminate()
            try:process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                try:process.wait(timeout=5)
                except subprocess.TimeoutExpired:raise RuntimeError(f'Could not confirm cleanup of Docker download client PID {process.pid}. Check that client before retrying; cached layers may remain.') from None
