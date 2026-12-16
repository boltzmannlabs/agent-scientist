"""Search-only molecular normalization; never depicts or edits report molecules."""
import base64
import json
import sys
from rdkit import Chem, DataStructs, rdBase
from rdkit.Chem import rdFingerprintGenerator, rdMolDescriptors

GENERATOR = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048, includeChirality=True)


def index_structure(text):
    if not isinstance(text, str) or not text.strip() or len(text) > 100000:
        raise ValueError('Supply a nonempty SMILES/CXSMILES of at most 100000 characters')
    params = Chem.SmilesParserParams()
    params.parseName = False
    params.removeHs = False
    params.allowCXSMILES = True
    params.strictCXSMILES = True
    mol = Chem.MolFromSmiles(text, params)
    if mol is None or not mol.GetNumAtoms():
        raise ValueError('Invalid or empty SMILES/CXSMILES')
    if mol.GetNumAtoms() > 12000:
        raise ValueError('Molecule exceeds the search atom limit')
    # Variable attachments and substance groups are not ordinary fixed structures.
    if Chem.GetMolSubstanceGroups(mol) or mol.HasProp('_molLinkNodes') or any(
            b.HasProp('_MolFileBondEndPts') or b.HasProp('_MolFileBondAttach') for b in mol.GetBonds()):
        raise ValueError('Variable attachments and substance groups are not supported by molecular search')
    mol.RemoveAllConformers()
    for atom in mol.GetAtoms():
        atom.SetAtomMapNum(0)
    mol = Chem.RemoveHs(mol)
    if len(mol.GetStereoGroups()) > 12:
        raise ValueError('Molecular search supports at most 12 enhanced stereo groups')
    mol = Chem.CanonicalizeStereoGroups(mol)
    params = Chem.SmilesWriteParams()
    params.canonical = True
    params.doIsomericSmiles = True
    flags = (Chem.CXSmilesFields.CX_ENHANCEDSTEREO | Chem.CXSmilesFields.CX_BOND_ATROPISOMER |
             Chem.CXSmilesFields.CX_RADICALS | Chem.CXSmilesFields.CX_COORDINATE_BONDS |
             Chem.CXSmilesFields.CX_ZERO_BONDS)
    canonical = Chem.MolToCXSmiles(mol, params, flags)
    fp = GENERATOR.GetFingerprint(mol)
    return dict(canonical_structure=canonical, formula=rdMolDescriptors.CalcMolFormula(mol),
                similarity_fingerprint=base64.b64encode(DataStructs.BitVectToBinaryText(fp)).decode('ascii'))


if __name__ == '__main__':
    records = []
    for text in json.load(sys.stdin):
        try:
            records.append(index_structure(text))
        except Exception as error:
            records.append(dict(error=str(error)))
    json.dump(dict(rdkit_version=rdBase.rdkitVersion, records=records), sys.stdout, allow_nan=False)
