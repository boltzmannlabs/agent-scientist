"""Provision the renderer through the owning installed SCI runtime, via PM."""
from pathlib import Path
import sys

root=Path(__file__).resolve().parents[4]
if (root/'science_layer').is_dir():sys.path.insert(0,str(root))
from science_layer.explain_video_backend import prepare

if __name__=='__main__':print(prepare())
