"""Synthesize reviewed scenes with Edge in an isolated PM environment."""
import argparse
import asyncio
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import wave


def synthesize(storyboard, voice, rate):
    import imageio_ffmpeg
    from render import read_story
    from local_tts import synthesize as local_synthesize
    import os
    provider = os.environ.get('AGSCI_TTS_PROVIDER', 'local')
    if provider != 'local':
        raise ValueError('Only the local TTS provider is permitted for the open-source research-video pipeline.')
    read_story(storyboard, before_speech=True)
    story=json.loads(storyboard.read_text(encoding='utf-8'))
    scenes=story.get('scenes',[])
    if not scenes or len(scenes)>30:raise ValueError('Expected 1–30 reviewed scenes.')
    for index,scene in enumerate(scenes,1):
        text=scene.get('narration')
        if not isinstance(text,str) or not text.strip() or len(text)>12000:
            raise ValueError('Each scene needs 1–12,000 narration characters.')
        relative=Path(scene['audio'])
        if relative.is_absolute() or '..' in relative.parts or relative.suffix.lower()!='.wav':
            raise ValueError('Scene audio must be a relative WAV path inside the storyboard folder.')
        target=storyboard.parent/relative
        if target.is_symlink() or not target.resolve().is_relative_to(storyboard.parent.resolve()):
            raise ValueError('Unsafe audio destination.')
        identity=hashlib.sha256(json.dumps([text,voice,rate]).encode()).hexdigest()
        receipt=target.with_suffix('.speech.json')
        if target.is_file() and receipt.is_file():
            record=json.loads(receipt.read_text())
            if (record.get('input_sha256')==identity and
                    record.get('audio_sha256')==hashlib.sha256(target.read_bytes()).hexdigest()):
                print(f'Scene {index}: reused verified speech',flush=True);continue
        if target.exists():raise FileExistsError(f'Existing audio has no matching speech receipt: {target}')
        target.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='speech-',dir=storyboard.parent) as temp:
            temp=Path(temp);mp3=temp/'voice.mp3';wav=temp/'voice.wav'
            local_synthesize(text, wav)
            # Normalize every scene to the pipeline's canonical PCM format.
            normalized = temp/'normalized.wav'
            subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-hide_banner','-loglevel','error',
                '-i',str(wav),'-ac','1','-ar','24000','-c:a','pcm_s16le','-y',str(normalized)],check=True)
            wav = normalized
            with wave.open(str(wav),'rb') as w:
                if w.getnframes()==0:raise ValueError('Speech service returned empty audio.')
            record={'provider':'edge','voice':voice,'rate':rate,'input_sha256':identity,
                    'audio_sha256':hashlib.sha256(wav.read_bytes()).hexdigest()}
            wav.replace(target)
            staged=temp/'receipt.json';staged.write_text(json.dumps(record,indent=2));staged.replace(receipt)
        print(f'Scene {index}: speech saved to {target.name}',flush=True)
    from beat_map import write as write_beat_map
    print(f'Beat map saved to {write_beat_map(storyboard)}', flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('storyboard',type=Path);parser.add_argument('--voice',default='en-US-AriaNeural')
    parser.add_argument('--rate',default='+0%');args=parser.parse_args()
    try:synthesize(args.storyboard.resolve(strict=True),args.voice,args.rate)
    except Exception as error:raise SystemExit('Speech synthesis failed: '+str(error))
