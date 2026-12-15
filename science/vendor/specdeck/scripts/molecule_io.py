"""Scientific-runtime helpers; import this module, not a second viewer CLI.

record, mol = load_molecule('/tmp/product.json')
# Generate/optimise a conformer on mol without removing/recreating its atoms.
write_geometry(record, mol, '/tmp/geometry-update.json', method='ETKDG / MMFF94')
# Pass the output as update_records(data_path=..., expected_revision=...).
"""
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from molecule_model import from_graph, set_geometry, to_graph


def load_molecule(path):
    document=json.loads(Path(path).read_text())
    record=document.get('molecule',document)
    mol=from_graph(record['graph'])
    if record.get('geometry'): set_geometry(mol,record['geometry'],record.get('hydrogen_reference'))
    return record,mol


def write_geometry(record,mol,path,*,method,conformer_id=-1):
    if to_graph(mol)!=record['graph']:
        raise ValueError('Molecular graph or atom order changed; compute on the exported molecule without rebuilding it')
    if not method.strip(): raise ValueError('Describe how the geometry was generated')
    conf=mol.GetConformer(conformer_id)
    geometry={'unit':'angstrom','method':method,'coordinates':{
        a.GetProp('_SpecDeckID'):list(conf.GetAtomPosition(a.GetIdx())) for a in mol.GetAtoms()}}
    set_geometry(mol,geometry,record.get('hydrogen_reference'))
    update={'updates':[{'target':{'section':'molecules','id':record['id']},'set':{'geometry':geometry}}]}
    Path(path).write_text(json.dumps(update,allow_nan=False))
    return update
