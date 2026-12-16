"""Expand/store molecule identities and derive 2D depictions in a bounded worker."""
import json
import sys
from pathlib import Path
# Python -I deliberately omits the script directory; import only this bundled module.
sys.path.insert(0,str(Path(__file__).resolve().parent))
from molecule_model import inspect_record
from molecule_depiction import prepare_depiction, style_svg
from rdkit import Chem
from rdkit.Chem.Draw import rdMolDraw2D


def depict(record):
    mol,result=inspect_record(record, validate_depiction=False)
    # All H remain in the authoritative graph; normal 2D rendering is uncluttered.
    styles={}
    if record.get('depiction') is not None:
        drawing,styles=prepare_depiction(mol,record['depiction'])
    else:
        drawing=Chem.RemoveHs(Chem.Mol(mol))
        drawing.RemoveAllConformers()
        for atom in drawing.GetAtoms(): atom.SetAtomMapNum(0)
        drawing=rdMolDraw2D.PrepareMolForDrawing(drawing,addChiralHs=False)
    drawer=rdMolDraw2D.MolDraw2DSVG(360,220)
    opts=drawer.drawOptions(); opts.useBWAtomPalette(); opts.clearBackground=False
    opts.padding=.12; opts.bondLineWidth=1.7; opts.fixedBondLength=30
    opts.addStereoAnnotation=True
    opts.prepareMolsBeforeDrawing=not bool(record.get('depiction'))
    drawer.DrawMolecule(drawing)
    positions={a.GetProp('_SpecDeckID'):drawer.GetDrawCoords(a.GetIdx()) for a in drawing.GetAtoms() if a.HasProp('_SpecDeckID')}
    for atom in result['atoms']:
        visible=atom['id'] in positions
        p=positions.get(atom['id']) or next((positions[id] for id in atom['bonded_to'] if id in positions),None)
        if p is None: raise ValueError('Cannot place atom in molecular depiction')
        atom.update(x=p.x,y=p.y,visible=visible)
    drawer.FinishDrawing(); svg=drawer.GetDrawingText(); svg=svg[svg.index('<svg'):]
    svg=style_svg(svg,drawing,styles,positions)
    return dict(result,svg=svg,width=360,height=220)

if __name__=='__main__':
    result=[]
    for record in json.load(sys.stdin):
        try: result.append(depict(record))
        except Exception as error: result.append({'error':str(error),**({'code':error.code} if hasattr(error,'code') else {})})
    json.dump(result,sys.stdout,allow_nan=False)
