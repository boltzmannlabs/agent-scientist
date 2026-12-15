"""Offline runtime checks; scientific examples test libraries, not analysis policy."""
import importlib.metadata
import io
import contextlib
import json
from pathlib import Path
import sys
import tempfile
import tomllib

root = Path(__file__).resolve().parent
expected_python = (root / ".python-version").read_text().strip()
if sys.version.split()[0] != expected_python:
    raise RuntimeError(f"Expected Python {expected_python}, got {sys.version}")
locked = {p["name"]: p["version"] for p in tomllib.loads((root / "uv.lock").read_text())["package"]}
versions = {}
for name in ("numpy", "scipy", "nmrglue", "nmrespy", "rdkit", "matplotlib", "msgpack", "pillow", "typst"):
    versions[name] = importlib.metadata.version(name)
    if versions[name] != locked[name]:
        raise RuntimeError(f"{name}: expected {locked[name]}, got {versions[name]}")

if "--versions" not in sys.argv:
    print("SpecDeck: checking scientific libraries and preparing plotting fonts…", file=sys.stderr, flush=True)
    import typst
    if not typst.compile(b"SpecDeck PDF runtime check", ignore_system_fonts=True).startswith(b"%PDF-"):
        raise RuntimeError("Typst PDF rendering failed")
    if not typst.compile(b"SpecDeck preview", format="png", ppi=30, ignore_system_fonts=True).startswith(b"\x89PNG"):
        raise RuntimeError("Typst preview rendering failed")
    import msgpack
    assert msgpack.unpackb(msgpack.packb([1, 2.5, "spectrum"])) == [1, 2.5, "spectrum"]
    import numpy as np
    import scipy.linalg
    import nmrglue as ng
    import nmrespy
    from rdkit import Chem
    from rdkit.Chem import AllChem
    try:
        from rdkit.Chem.Draw import rdMolDraw2D
    except ImportError as exc:
        raise RuntimeError("RDKit drawing libraries are unavailable. On Debian/Ubuntu, install libxrender1 and libxext6, then retry setup.") from exc
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg

    print("SpecDeck: checking numerical operations and rendering…", file=sys.stderr, flush=True)
    np.testing.assert_allclose(np.fft.ifft(np.fft.fft([1., 2., 3., 4.])).real, [1, 2, 3, 4])
    np.testing.assert_allclose(scipy.linalg.solve([[2., 0.], [0., 3.]], [4., 9.]), [2, 3])
    molecule = Chem.AddHs(Chem.MolFromSmiles("C[C@H](O)C(=O)O"))
    if AllChem.EmbedMolecule(molecule, randomSeed=42) != 0:
        raise RuntimeError("RDKit 3D embedding failed")
    if "@" not in Chem.MolToSmiles(Chem.RemoveHs(molecule)):
        raise RuntimeError("RDKit stereochemistry roundtrip failed")

    drawer = rdMolDraw2D.MolDraw2DSVG(200, 150)
    drawer.DrawMolecule(Chem.RemoveHs(molecule))
    drawer.FinishDrawing()
    if "<svg" not in drawer.GetDrawingText():
        raise RuntimeError("RDKit SVG depiction failed")

    # A native-format write/read exercises NMRGlue independently of SpecDeck.
    data = np.array([0., 1., -2., 3.], dtype=np.float32)
    udic = ng.fileiobase.create_blank_udic(1)
    udic[0].update(size=4, complex=False, sw=4000., obs=400., car=0., label="1H")
    dic = ng.pipe.create_dic(udic)
    with tempfile.TemporaryDirectory(prefix="specdeck-science-") as directory:
        filename = str(Path(directory) / "test.ft1")
        ng.pipe.write(filename, dic, data)
        _, loaded = ng.pipe.read(filename)
        np.testing.assert_array_equal(loaded, data)

    experiment = nmrespy.ExpInfo(dim=1, sw=1000., offset=0., sfo=400., nuclei="1H", default_pts=64)
    fid = experiment.make_fid(np.array([[1., 0., 100., 5.]]))
    if fid.shape != (64,) or not np.isfinite(fid).all():
        raise RuntimeError("NMR-ESPy FID synthesis failed")
    np.testing.assert_allclose(fid[0], 1.)
    parameters = np.array([[1., 0., 100., 5.]])
    # Exercise optimisation as well as import/synthesis. Suppress library banners
    # so the diagnostic command keeps machine-readable JSON on stdout.
    with contextlib.redirect_stdout(io.StringIO()):
        estimator = nmrespy.Estimator1D.new_from_parameters(parameters, pts=128, sw=1000., offset=0., snr=None)
        estimator.estimate(initial_guess=np.array([[0.9, 0.05, 99., 6.]]), max_iterations=50, output_mode=None)
    np.testing.assert_allclose(estimator.get_params(), parameters, atol=1e-3)
    figure = Figure(figsize=(2, 1))
    FigureCanvasAgg(figure)
    figure.subplots().plot(data)
    with io.BytesIO() as stream:
        figure.savefig(stream, format="png")
        if not stream.getvalue().startswith(b"\x89PNG"):
            raise RuntimeError("Matplotlib rendering failed")

print(json.dumps({"pythonVersion": expected_python, "versions": versions, "checks": "versions" if "--versions" in sys.argv else "scientific"}))
