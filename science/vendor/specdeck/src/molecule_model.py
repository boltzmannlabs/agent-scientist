"""Persistent explicit-atom molecular graph and coordinate interchange.

Atom stereo is RDKit tetrahedral CW/CCW relative to bond insertion order. Bond
and atom array order are part of this internal serialization, not editable IDs.
SMILES/CXSMILES is the public structural input; this module owns graph writing.
"""
import hashlib
import json
import math

from rdkit import Chem
from rdkit.Chem import rdMolDescriptors

BONDS = {name.lower(): value for name, value in Chem.BondType.names.items()}
STEREO = {name.lower(): value for name, value in Chem.BondStereo.names.items()}
CHIRAL = {"cw": Chem.ChiralType.CHI_TETRAHEDRAL_CW,
          "ccw": Chem.ChiralType.CHI_TETRAHEDRAL_CCW}
GROUPS = {"absolute": Chem.StereoGroupType.STEREO_ABSOLUTE,
          "or": Chem.StereoGroupType.STEREO_OR, "and": Chem.StereoGroupType.STEREO_AND}


def graph_from_smiles(smiles):
    params = Chem.SmilesParserParams()
    params.removeHs = False
    params.parseName = False
    params.allowCXSMILES = True
    params.strictCXSMILES = True
    mol = Chem.MolFromSmiles(smiles, params)
    if mol is None or not mol.GetNumAtoms():
        raise ValueError('Invalid or empty SMILES/CXSMILES')
    if mol.GetNumAtoms() > 4000:
        raise ValueError('Molecule exceeds the 4000-atom display limit')
    # CX coordinates never become an unlabelled source of configuration or geometry.
    if mol.GetNumConformers():
        raise ValueError('CXSMILES coordinates are not accepted; submit labelled geometry separately')
    mol = Chem.AddHs(mol)
    if mol.GetNumAtoms() > 12000:
        raise ValueError('Molecule exceeds the 12000 explicit-atom display limit')
    for atom in mol.GetAtoms():
        atom.SetProp('_SpecDeckID', f'a{atom.GetIdx()+1}')
    return to_graph(mol)


def to_graph(mol):
    ids = [a.GetProp('_SpecDeckID') for a in mol.GetAtoms()]
    atoms = []
    for a in mol.GetAtoms():
        row = dict(id=ids[a.GetIdx()], element=a.GetSymbol())
        for key, value in [('charge', a.GetFormalCharge()), ('isotope', a.GetIsotope()),
                           ('radicals', a.GetNumRadicalElectrons()), ('map_number', a.GetAtomMapNum())]:
            if value: row[key] = value
        if a.GetChiralTag() != Chem.ChiralType.CHI_UNSPECIFIED:
            tag = next((k for k, v in CHIRAL.items() if v == a.GetChiralTag()), None)
            if tag is None: raise ValueError('Unsupported non-tetrahedral atom stereochemistry')
            row['stereo'] = tag
        atoms.append(row)
    bonds = []
    for b in mol.GetBonds():
        row = dict(atoms=[ids[b.GetBeginAtomIdx()], ids[b.GetEndAtomIdx()]], order=str(b.GetBondType()).lower())
        if b.GetStereo() != Chem.BondStereo.STEREONONE:
            if b.GetStereo() not in (Chem.BondStereo.STEREOZ, Chem.BondStereo.STEREOE,
                                    Chem.BondStereo.STEREOCIS, Chem.BondStereo.STEREOTRANS, Chem.BondStereo.STEREOANY):
                raise ValueError('Unsupported bond stereochemistry')
            row['stereo'] = str(b.GetStereo()).lower()
            if b.GetStereoAtoms(): row['stereo_atoms'] = [ids[i] for i in b.GetStereoAtoms()]
        bonds.append(row)
    result = dict(atoms=atoms, bonds=bonds)
    groups = [dict(type=next(k for k,v in GROUPS.items() if v == g.GetGroupType()),
                   atom_ids=[ids[a.GetIdx()] for a in g.GetAtoms()]) for g in mol.GetStereoGroups()]
    if groups: result['stereo_groups'] = groups
    return result


def from_graph(graph):
    """Reconstruct only the supported graph schema, preserving bond-neighbour order."""
    if not isinstance(graph, dict) or set(graph) - {'atoms', 'bonds', 'stereo_groups'}:
        raise ValueError('Invalid molecular graph')
    rows = graph.get('atoms', [])
    if not rows or len(rows) > 12000: raise ValueError('Invalid molecular atom count')
    ids = [a['id'] for a in rows]
    if len(set(ids)) != len(ids): raise ValueError('Duplicate atom IDs')
    index = {id: i for i,id in enumerate(ids)}
    rw = Chem.RWMol()
    for row in rows:
        a = Chem.Atom(row['element'])
        a.SetNoImplicit(True)
        a.SetFormalCharge(row.get('charge',0)); a.SetIsotope(row.get('isotope',0))
        a.SetNumRadicalElectrons(row.get('radicals',0)); a.SetAtomMapNum(row.get('map_number',0))
        if row.get('stereo'): a.SetChiralTag(CHIRAL[row['stereo']])
        a.SetProp('_SpecDeckID',row['id'])
        rw.AddAtom(a)
    for row in graph['bonds']:
        i,j = [index[x] for x in row['atoms']]
        if i==j or rw.GetBondBetweenAtoms(i,j): raise ValueError('Invalid duplicate/self bond')
        rw.AddBond(i,j,BONDS[row['order']])
        if row['order']=='aromatic':
            rw.GetAtomWithIdx(i).SetIsAromatic(True); rw.GetAtomWithIdx(j).SetIsAromatic(True)
    for row,b in zip(graph['bonds'],rw.GetBonds()):
        if row.get('stereo_atoms'): b.SetStereoAtoms(*[index[x] for x in row['stereo_atoms']])
        if row.get('stereo'): b.SetStereo(STEREO[row['stereo']])
    rw.SetStereoGroups([Chem.CreateStereoGroup(GROUPS[g['type']],rw,[index[x] for x in g['atom_ids']]) for g in graph.get('stereo_groups',[])])
    Chem.SanitizeMol(rw)
    Chem.AssignStereochemistry(rw,cleanIt=False,force=True)
    Chem.SetDoubleBondNeighborDirections(rw)
    return rw.GetMol()


def graph_fingerprint(graph):
    return hashlib.sha256(json.dumps(graph,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def chirality_sign(points):
    a,b,c,d=points
    u=[a[i]-d[i] for i in range(3)]; v=[b[i]-d[i] for i in range(3)]; w=[c[i]-d[i] for i in range(3)]
    det=u[0]*(v[1]*w[2]-v[2]*w[1])-u[1]*(v[0]*w[2]-v[2]*w[0])+u[2]*(v[0]*w[1]-v[1]*w[0])
    scale=math.prod(math.sqrt(sum(x*x for x in q)) for q in (u,v,w))
    if not scale or abs(det)/scale < 1e-4: raise ValueError('Indeterminate tetrahedral hydrogen geometry')
    return 1 if det>0 else -1


def alkene_side(first, second, left, right):
    """Labelled substituent relationship, independent of global orientation."""
    axis=[second[i]-first[i] for i in range(3)]
    norm=sum(v*v for v in axis)
    if norm < 1e-10: raise ValueError('Indeterminate terminal alkene hydrogen geometry')
    vectors=[]
    for origin,point in ((first,left),(second,right)):
        vector=[point[i]-origin[i] for i in range(3)]
        along=sum(vector[i]*axis[i] for i in range(3))/norm
        perpendicular=[vector[i]-along*axis[i] for i in range(3)]
        length=math.sqrt(sum(v*v for v in perpendicular))
        bond_length=math.sqrt(sum(v*v for v in vector))
        if bond_length < 1e-5 or length/bond_length < 1e-4:
            raise ValueError('Indeterminate terminal alkene hydrogen geometry')
        vectors.append([v/length for v in perpendicular])
    cosine=sum(vectors[0][i]*vectors[1][i] for i in range(3))
    if abs(cosine) < 1e-4: raise ValueError('Indeterminate terminal alkene hydrogen geometry')
    return 1 if cosine > 0 else -1


def set_geometry(mol, geometry, reference=None):
    if geometry.get('unit') != 'angstrom': raise ValueError('Geometry unit must be angstrom')
    if not isinstance(geometry.get('method'),str) or not geometry['method'].strip():
        raise ValueError('Geometry method/provenance text required')
    coords=geometry.get('coordinates',{})
    ids=[a.GetProp('_SpecDeckID') for a in mol.GetAtoms()]
    if set(coords)!=set(ids): raise ValueError('Geometry must contain exactly one coordinate for every atom ID')
    conf=Chem.Conformer(len(ids)); conf.Set3D(True)
    for i,id in enumerate(ids):
        p=coords[id]
        if not isinstance(p,list) or len(p)!=3 or any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) for v in p):
            raise ValueError(f'Invalid finite xyz coordinates for {id}')
        conf.SetAtomPosition(i,p)
    candidate=Chem.Mol(mol); candidate.RemoveAllConformers(); candidate.AddConformer(conf)
    Chem.AssignAtomChiralTagsFromStructure(candidate,replaceExistingTags=True)
    # Enhanced groups allow joint inversion, not independent flips within a group.
    flexible=set()
    for g in mol.GetStereoGroups():
        if g.GetGroupType()==Chem.StereoGroupType.STEREO_ABSOLUTE: continue
        states=[]
        for a in g.GetAtoms():
            other=candidate.GetAtomWithIdx(a.GetIdx()).GetChiralTag()
            if other not in CHIRAL.values(): raise ValueError('Geometry does not resolve specified stereochemistry')
            states.append(other!=a.GetChiralTag()); flexible.add(a.GetIdx())
        if len(set(states))>1: raise ValueError('Geometry violates relative stereochemistry')
    for a in mol.GetAtoms():
        if a.GetChiralTag() in CHIRAL.values() and a.GetIdx() not in flexible and candidate.GetAtomWithIdx(a.GetIdx()).GetChiralTag()!=a.GetChiralTag():
            raise ValueError('Geometry violates specified absolute stereochemistry')
    # Determine alkene stereo from coordinates rather than trusting copied flags.
    for b in mol.GetBonds():
        if b.GetStereo() in (Chem.BondStereo.STEREOE,Chem.BondStereo.STEREOZ,Chem.BondStereo.STEREOCIS,Chem.BondStereo.STEREOTRANS):
            # Stereo perception is checked using the explicit reference substituents below.
            i,j=b.GetStereoAtoms(); a,bidx=b.GetBeginAtomIdx(),b.GetEndAtomIdx()
            axis=[coords[ids[bidx]][k]-coords[ids[a]][k] for k in range(3)]
            norm=sum(v*v for v in axis)
            if norm<1e-10: raise ValueError('Coincident double-bond atoms')
            u=[coords[ids[i]][k]-coords[ids[a]][k] for k in range(3)]
            v=[coords[ids[j]][k]-coords[ids[bidx]][k] for k in range(3)]
            dot=sum(u[k]*v[k] for k in range(3))-sum(u[k]*axis[k] for k in range(3))*sum(v[k]*axis[k] for k in range(3))/norm
            if abs(dot)<1e-6 or (dot<0)!=(b.GetStereo() in (Chem.BondStereo.STEREOE,Chem.BondStereo.STEREOTRANS)): raise ValueError('Geometry violates double-bond stereochemistry')
    signs={}
    for a in mol.GetAtoms():
        neighbors=list(a.GetNeighbors())
        if len(neighbors)==4 and sum(n.GetAtomicNum()==1 for n in neighbors)==2:
            signs[a.GetProp('_SpecDeckID')]=chirality_sign([coords[n.GetProp('_SpecDeckID')] for n in neighbors])
        elif a.GetAtomicNum()==6 and len(neighbors)==3 and sum(n.GetAtomicNum()==1 for n in neighbors)==2:
            # Terminal C=C hydrogens have no tetrahedral tag. Preserve their
            # sides using fixed graph neighbours; cumulenes are not this case.
            bonds=[b for b in a.GetBonds() if b.GetBondType()==Chem.BondType.DOUBLE]
            if len(bonds)!=1: continue
            partner=bonds[0].GetOtherAtom(a)
            if partner.GetAtomicNum()!=6 or partner.GetDegree()!=3: continue
            hydrogens=[n for n in neighbors if n.GetAtomicNum()==1]
            substituent=next(n for n in partner.GetNeighbors() if n.GetIdx()!=a.GetIdx())
            first,second,right=[coords[n.GetProp('_SpecDeckID')] for n in (a,partner,substituent)]
            sides=[alkene_side(first,second,coords[h.GetProp('_SpecDeckID')],right) for h in hydrogens]
            if sides[0]==sides[1]: raise ValueError('Indeterminate terminal alkene hydrogen geometry')
            signs[a.GetProp('_SpecDeckID')]=sides[0]
    if reference is not None and signs!=reference:
        raise ValueError('Geometry swaps the established CH2 hydrogen correspondence; retain the exported atom mapping')
    mol.RemoveAllConformers(); mol.AddConformer(conf)
    return signs


def inspect_record(record, *, validate_depiction=True):
    parsed = graph_from_smiles(record['smiles'])
    graph = record.get('graph', parsed)
    if graph != parsed:
        raise ValueError('Stored graph does not match its source SMILES/CXSMILES; do not author or reorder the graph')
    mol=from_graph(graph)
    if validate_depiction and record.get('depiction') is not None:
        from molecule_depiction import prepare_depiction
        prepare_depiction(mol, record['depiction'])
    reference=record.get('hydrogen_reference')
    if record.get('geometry') is not None:
        reference=set_geometry(mol,record['geometry'],reference)
    elif reference is not None:
        expected = set()
        for atom in mol.GetAtoms():
            neighbors = list(atom.GetNeighbors())
            if sum(n.GetAtomicNum() == 1 for n in neighbors) != 2:
                continue
            if len(neighbors) == 4:
                expected.add(atom.GetProp('_SpecDeckID'))
            elif atom.GetAtomicNum() == 6 and len(neighbors) == 3:
                double = [b for b in atom.GetBonds() if b.GetBondType() == Chem.BondType.DOUBLE]
                if len(double) == 1:
                    partner = double[0].GetOtherAtom(atom)
                    if partner.GetAtomicNum() == 6 and partner.GetDegree() == 3:
                        expected.add(atom.GetProp('_SpecDeckID'))
        if not isinstance(reference, dict) or set(reference) != expected or any(type(v) is not int or v not in (-1, 1) for v in reference.values()):
            error = ValueError('Invalid hydrogen reference')
            error.code = 'invalid_geometry'
            raise error
    groups=record.get('groups',{})
    ids={a['id'] for a in graph['atoms']}
    if not isinstance(groups, dict):
        raise ValueError('Molecular groups must be keyed by group ID')
    for id,g in groups.items():
        if not isinstance(g, dict):
            raise ValueError(f'Invalid molecular group {id}')
        members=g.get('atom_ids',[])
        if not isinstance(members, list) or any(not isinstance(a, str) for a in members):
            raise ValueError(f'Invalid atoms in group {id}')
        if not members or len(set(members))!=len(members) or not set(members)<=ids: raise ValueError(f'Invalid atoms in group {id}')
    formula=rdMolDescriptors.CalcMolFormula(mol)
    plain=Chem.RemoveHs(Chem.Mol(mol)); plain.RemoveAllConformers()
    smiles=Chem.MolToCXSmiles(plain,canonical=True)
    stereo_groups=graph.get('stereo_groups',[])
    notes=[]
    if any(g['type']=='or' for g in stereo_groups): notes.append('Relative configuration; absolute configuration unassigned')
    if any(g['type']=='and' for g in stereo_groups): notes.append('Stereoisomer mixture; geometry shows one representative')
    unspecified=[mol.GetAtomWithIdx(i).GetProp('_SpecDeckID') for i,label in Chem.FindMolChiralCenters(mol,includeUnassigned=True) if label=='?']
    if unspecified: notes.append('Unspecified stereocentres: '+', '.join(unspecified))
    atoms=[]
    for a,row in zip(mol.GetAtoms(),graph['atoms']):
        atoms.append(dict(row,charge=a.GetFormalCharge(),isotope=a.GetIsotope(),map_number=a.GetAtomMapNum(),
                          bonded_to=[n.GetProp('_SpecDeckID') for n in a.GetNeighbors()],
                          hydrogens=sum(n.GetAtomicNum()==1 for n in a.GetNeighbors()),
                          **({'cip':a.GetProp('_CIPCode')} if a.HasProp('_CIPCode') else {})))
    return mol,dict(graph=graph,atoms=atoms,bonds=graph['bonds'],canonical_smiles=smiles,formula=formula,
                    fingerprint=graph_fingerprint(graph),stereo_notes=notes,
                    **({'hydrogen_reference':reference} if reference is not None else {}),
                    **({'depiction':record['depiction']} if record.get('depiction') is not None else {}))
