"""Storyboard validation and molecular geometry use supplied evidence, not invented data."""
import importlib.util
import json
from pathlib import Path
import wave

import pytest


def renderer():
    import science_layer
    root=Path(science_layer.__file__).resolve().parent.parent
    path=root/'skills/sci-distribution/research-explainer/scripts/render.py'
    spec=importlib.util.spec_from_file_location('research_video_renderer_test',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def test_story_requires_sources_and_audio_and_preserves_relative_input_paths(science_home):
    module=renderer()
    audio=science_home/'voice.wav'
    with wave.open(str(audio),'wb') as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000);w.writeframes(b'\x00\x00'*8000)
    scene={'title':'Verified fixture','narration':'A controlled test.','audio':'voice.wav',
           'sources':['fixture.json:measurement'],'kind':'chart','labels':['A'],'values':[2.0],'units':'score'}
    path=science_home/'story.json';path.write_text(json.dumps({'scenes':[scene]}))
    actual=module.read_story(path)['scenes'][0]
    assert actual['audio']==str(audio) and actual['duration']==1
    assert actual['values']==[2.0]
    for bad in ({**scene,'sources':[]},{**scene,'values':[-1]}, {**scene,'audio':'missing.wav'}):
        path.write_text(json.dumps({'scenes':[bad]}))
        with pytest.raises((OSError,ValueError)):module.read_story(path)


def test_molecular_views_preserve_actual_coordinates_across_pdb_and_mmcif(science_home):
    import gemmi
    module=renderer();path=science_home/'structure.pdb'
    path.write_text('ATOM      1  CA  ALA A   1       1.000   2.000   3.000  1.00 75.00           C\n'
                    'ATOM      2  CA  ALA A   2       4.000   2.000   3.000  1.00 75.00           C\nEND\n')
    pdb=module.structure_points(path)
    cif=science_home/'structure.cif'
    gemmi.read_structure(str(path)).make_mmcif_document().write_file(str(cif))
    assert module.structure_points(cif)==pdb
    assert pdb==[[(-1.5,0.,0.),(1.5,0.,0.)]]
    with pytest.raises(FileNotFoundError):module.structure_points(science_home/'missing.pdb')


def test_v2_requires_purposeful_3d_and_labels_illustrative_motion(science_home):
    module=renderer()
    audio=science_home/'voice.wav'
    with wave.open(str(audio),'wb') as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000);w.writeframes(b'\x00\x00'*8000)
    base={'title':'Conceptual workflow','narration':'A test narration.','audio':'voice.wav',
          'sources':['workflow.json:step 1'],'visual_intent':'Rotate the conceptual process model'}
    path=science_home/'story.json'
    path.write_text(json.dumps({'protocol_version':2,'scenes':[dict(base,kind='text')]}))
    with pytest.raises(ValueError,match='moving 3D'):module.read_story(path)
    scene=dict(base,kind='motion_3d',video='concept.mp4',visual_origin='illustrative',label='Observed geometry')
    path.write_text(json.dumps({'protocol_version':2,'scenes':[scene]}))
    with pytest.raises(ValueError,match='labelled'):module.read_story(path)
    (science_home/'concept.mp4').write_bytes(b'fixture clip path')
    scene['label']='Illustrative 3D'
    path.write_text(json.dumps({'protocol_version':2,'scenes':[scene]}))
    assert module.read_story(path)['scenes'][0]['video']==str(science_home/'concept.mp4')


