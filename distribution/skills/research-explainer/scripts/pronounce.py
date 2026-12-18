"""Respell the science in a narration the way a researcher would say it out loud.

The voice engine reads text literally: CRISPR comes out as five letters, ΔG is
silence, and 4OO8 is forty thousand and eight. `spoken()` returns the text the
engine should say. The beat's explicit `say` respellings are applied first and are
never touched afterwards (they always win); then the dictionaries and rules below
run automatically. Matching is whole-word and case-aware, and plain numbers are
never altered. Everything here is local string work, so it is safe to test without
a voice engine.
"""
from __future__ import annotations

import re

# Written term -> spoken form. Matched without regard to case: an acronym reads the
# same however the planner capitalised it.
TERMS = {
    # Genome editing: the acronym a researcher says as one word, enzymes as "cas nine",
    # and the DNA-cutting elements letter by letter.
    'CRISPR': 'crisper', 'TALEN': 'tay len', 'ZFN': 'Z F N', 'PAM': 'P A M',
    'dCas9': 'dee cas nine', 'SpCas9': 'S P cas nine', 'SaCas9': 'S A cas nine',
    # Nucleic acids: spelled letters are the correct reading, so give the engine
    # separated letter names it cannot slur into a word.
    'DNA': 'D N A', 'RNA': 'R N A', 'cDNA': 'C D N A', 'dsDNA': 'D S D N A', 'ssDNA': 'S S D N A',
    'mRNA': 'M R N A', 'tRNA': 'T R N A', 'rRNA': 'R R N A', 'snRNA': 'S N R N A',
    'snoRNA': 'S N O R N A', 'siRNA': 'S I R N A', 'miRNA': 'M I R N A', 'shRNA': 'S H R N A',
    'lncRNA': 'L N C R N A', 'hnRNA': 'H N R N A', 'piRNA': 'P I R N A',
    'gRNA': 'G R N A', 'sgRNA': 'S G R N A', 'crRNA': 'C R R N A', 'tracrRNA': 'tracr R N A',
    'ATP': 'A T P', 'ADP': 'A D P', 'GTP': 'G T P', 'NGS': 'N G S',
    # Assays and methods: letter acronyms stay letters, word tools stay words
    # (BLAST is said "blast", not "B L A S T").
    'PCR': 'P C R', 'qPCR': 'q P C R', 'RT-PCR': 'R T P C R', 'ddPCR': 'D D P C R',
    'ELISA': 'el iza', 'FACS': 'facs', 'SDS-PAGE': 'S D S page',
    'cryo-EM': 'cryo E M', 'cryoEM': 'cryo E M', 'NMR': 'N M R', 'EPR': 'E P R',
    # Structures and predictions.
    'PDB': 'P D B', 'EMDB': 'E M D B', 'AlphaFold': 'alpha fold', 'AlphaFold2': 'alpha fold two',
    'AlphaFold3': 'alpha fold three', 'AF2': 'A F two', 'AF3': 'A F three',
    'UniProt': 'uni prot', 'ChEMBL': 'chem ble', 'BLAST': 'blast', 'TM-score': 'T M score',
    'RMSD': 'R M S D', 'RMSF': 'R M S F', 'pLDDT': 'p L D D T', 'PAE': 'P A E', 'GDT': 'G D T',
    'DFT': 'D F T', 'MD': 'M D', 'FEP': 'F E P', 'QM/MM': 'Q M M M',
    'MM/PBSA': 'M M P B S A', 'MM/GBSA': 'M M G B S A', 'SASA': 'S A S A',
    # Simulation and docking packages.
    'GFN2-xTB': 'G F N two x T B', 'xTB': 'x T B', 'PyMOL': 'pie mol', 'RDKit': 'R D kit',
    'OpenMM': 'open M M', 'GROMACS': 'gro macs', 'CHARMM': 'char m', 'AMBER': 'amber',
    'AutoDock': 'auto dock', 'Vina': 'vina',
    # Chemistry formats: SMILES is a word, InChI is officially "in key".
    'SMILES': 'smiles', 'InChI': 'in key', 'InChIKey': 'in key key', 'IUPAC': 'I U P A C',
    # Small molecules that engines misread as strings of letters.
    'H2O': 'H two O', 'CO2': 'C O two', 'PD-L1': 'P D L one', 'PD-L2': 'P D L two', 'PD-1': 'P D one',
    # Latin phrases: the "v"s are said like a "v" in "victory", not "vie".
    'de novo': 'day novo', 'in vitro': 'in vee tro', 'in vivo': 'in vee vo', 'ex vivo': 'ex vee vo',
    # Greek letters, folded case-insensitively so ΔG and δg both resolve.
    'ΔG': 'delta G', 'ΔΔG': 'delta delta G', 'α': 'alpha', 'β': 'beta', 'γ': 'gamma',
    'δ': 'delta', 'ε': 'epsilon', 'ζ': 'zeta', 'η': 'eta', 'θ': 'theta', 'ι': 'iota',
    'κ': 'kappa', 'λ': 'lambda', 'μ': 'micro', 'ν': 'nu', 'ξ': 'ksai', 'π': 'pi', 'ρ': 'rho',
    'σ': 'sigma', 'τ': 'tau', 'υ': 'upsilon', 'φ': 'fie', 'χ': 'kai', 'ψ': 'sigh', 'ω': 'omega',
    'Ω': 'omega',
    # Long names the engine would swallow: keep the two spoken halves apart.
    'ångström': 'angstrom', 'angström': 'angstrom',
    'michaelis–menten': 'michaelis menten', 'michaelis-menten': 'michaelis menten',
}

# Written term -> spoken form, matched with the exact case only. These are the pairs
# where case carries meaning: "nM" is nanomolar while "nm" is nanometres, and the
# Michaelis constant "Km" is not a kilometre.
CASED_TERMS = {
    # Molar concentrations and sizes: the capital M means molar.
    'mM': 'millimolar', 'nM': 'nanomolar', 'pM': 'picomolar', 'fM': 'femtomolar',
    'μM': 'micromolar', 'µM': 'micromolar', 'uM': 'micromolar',
    'nm': 'nanometres', 'μm': 'micrometres', 'µm': 'micrometres', 'mm': 'millimetres',
    'cm': 'centimetres', 'km': 'kilometres', 'mg': 'milligrams', 'kg': 'kilograms',
    'ml': 'millilitres', 'μL': 'microlitres', 'µL': 'microlitres',
    # Weights, energies and lengths said as words.
    'kDa': 'kilodaltons', 'kcal': 'kilocalories', 'kJ': 'kilojoules',
    'Å': 'angstrom', 'Å': 'angstrom', '°C': 'degrees Celsius',
    # Letter constants whose lower-case twins are ordinary words.
    'Ki': 'K i', 'Kd': 'K d', 'Km': 'K m', 'pH': 'P H', 'pKa': 'p K a',
}

_ONES = ('zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine',
         'ten', 'eleven', 'twelve', 'thirteen', 'fourteen', 'fifteen', 'sixteen',
         'seventeen', 'eighteen', 'nineteen')
_TENS = ('', '', 'twenty', 'thirty', 'forty', 'fifty', 'sixty', 'seventy', 'eighty', 'ninety')


def _number_words(number: int) -> str:
    """Forty-two -> "forty two"; enough for the counts that appear in names and codes."""
    if number < 20:
        return _ONES[number]
    if number < 100:
        return _TENS[number // 10] + (' ' + _ONES[number % 10] if number % 10 else '')
    if number < 1000:
        return _number_words(number // 100) + ' hundred' + (' ' + _number_words(number % 100) if number % 100 else '')
    return _number_words(number // 1000) + ' thousand' + (' ' + _number_words(number % 1000) if number % 1000 else '')


def _pdb_code(match: re.Match[str]) -> str:
    """4OO8 -> "four O O eight"; a code with no letter is a plain number and stays one."""
    code = match.group(0)
    if not any(character.isalpha() for character in code):
        return code
    return ' '.join(_number_words(int(character)) if character.isdigit() else character for character in code)


_AMINO_ACIDS = {'ALA': 'alanine', 'ARG': 'arginine', 'ASN': 'asparagine', 'ASP': 'aspartic acid', 'CYS': 'cysteine',
                 'GLN': 'glutamine', 'GLU': 'glutamic acid', 'GLY': 'glycine', 'HIS': 'histidine', 'ILE': 'isoleucine',
                 'LEU': 'leucine', 'LYS': 'lysine', 'MET': 'methionine', 'PHE': 'phenylalanine', 'PRO': 'proline',
                 'SER': 'serine', 'THR': 'threonine', 'TRP': 'tryptophan', 'TYR': 'tyrosine', 'VAL': 'valine'}


def _residue(match: re.Match[str]) -> str:
    """MET769 -> "methionine seven six nine": a residue is named, its number is spoken digit by digit."""
    return _AMINO_ACIDS[match.group(1).upper()] + ' ' + ' '.join(_ONES[int(digit)] for digit in match.group(2))


def _cas_enzyme(match: re.Match[str]) -> str:
    """Cas9 -> "cas nine", Cas12a -> "cas twelve a"."""
    tail = f' {match.group(2).lower()}' if match.group(2) else ''
    return 'cas ' + _number_words(int(match.group(1))) + tail


# Compiled rules for the names that are built from parts, ordered so the more
# specific shape wins: "Ki-67" is a gene, not the inhibition constant "Ki" plus a
# stray number.
_RULES = [
    # Gene-style names: "Ki-67", "CD4" and "p53" are letters followed by the number.
    (re.compile(r'\bKi[-\u2013 ]?(\d{1,3})\b'), lambda m: f'K i {_number_words(int(m.group(1)))}'),
    (re.compile(r'\bCD(\d{1,2})\b'), lambda m: f'C D {_number_words(int(m.group(1)))}'),
    (re.compile(r'\bp(\d{1,3})\b'), lambda m: f'p {_number_words(int(m.group(1)))}'),
    # Half-inhibition and half-effect doses: "IC50" is "I C fifty".
    (re.compile(r'\b(IC|EC)(\d{2})\b', re.IGNORECASE),
     lambda m: f'{m.group(1)[0].upper()} C {_number_words(int(m.group(2)))}'),
    # Structure database entries.
    (re.compile(r'\b\d[A-Z0-9]{3}\b'), _pdb_code),
    # Residues, as structure files name them.
    (re.compile(r'\b(' + '|'.join(_AMINO_ACIDS) + r')(\d{1,4})\b'), _residue),
    # Cas enzymes.
    (re.compile(r'\bCas(\d{1,2})([a-e])?\b', re.IGNORECASE), _cas_enzyme),
    # Per-quantity phrases the engine would spell: "kJ/mol" becomes "kilojoules per mole".
    (re.compile(r'/mol\b'), lambda m: ' per mole'),
]

_FOLDED = {key.casefold(): value for key, value in TERMS.items()}


def _lexicon(entries: dict[str, str], ignore_case: bool) -> re.Pattern[str]:
    keys = sorted(entries, key=len, reverse=True)
    # Whole words only: the look-arounds also let a key sit against a hyphen or a
    # symbol ("CRISPR-Cas9", "°C"), which \b would miss for keys that start with one.
    return re.compile(r'(?<!\w)(' + '|'.join(re.escape(key) for key in keys) + r')(?!\w)',
                      re.IGNORECASE if ignore_case else 0)


_CASED_LEXICON = _lexicon(CASED_TERMS, ignore_case=False)
_LEXICON = _lexicon(TERMS, ignore_case=True)


def spoken(written: str, say: dict | None = None) -> str:
    """The text the voice engine should say for a beat's narration.

    The beat's explicit `say` respellings are substituted first and guarded so the
    automatic pass cannot reword them; then the dictionaries and rules above apply.
    """
    text = str(written or '')
    guarded: list[str] = []
    for from_word, to_word in (say or {}).items():
        if from_word and from_word in text:
            text = text.replace(str(from_word), f'\x00{len(guarded)}\x00')
            guarded.append(str(to_word))
    for pattern, replace in _RULES:
        text = pattern.sub(replace, text)
    text = _CASED_LEXICON.sub(lambda m: CASED_TERMS[m.group(0)], text)
    text = _LEXICON.sub(lambda m: _FOLDED[m.group(0).casefold()], text)
    for index, to_word in enumerate(guarded):
        text = text.replace(f'\x00{index}\x00', to_word)
    return text
