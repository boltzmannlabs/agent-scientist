"""File-level provenance comparison; never modifies the extraction source."""
from pathlib import Path
import csv,hashlib,json,re,subprocess
ROOT=Path(__file__).resolve().parents[2];BASE=ROOT.parent
SOURCE=Path(json.loads((ROOT/'distribution/source-provenance.json').read_text())['source'])
lock=json.loads((ROOT/'distribution/upstream.lock.yaml').read_text());pin=lock['versions']['candidate']['commit']
def canonical(text):
 for old,new in [('sci','hermes'),('SCI','HERMES'),('Sci','Hermes')]:text=re.sub(r'(?<![A-Za-z])'+old+r'(?![A-Za-z])',new,text)
 return text

def signatures(data):
 exact=hashlib.sha256(data).hexdigest()
 try:normalized=hashlib.sha256(canonical(data.decode('utf-8')).encode()).hexdigest() if b'\0' not in data else None
 except UnicodeDecodeError:normalized=None
 return exact,normalized

tree={}
for row in subprocess.check_output(['git','ls-tree','-rz',pin],cwd=BASE/'upstream/hermes').split(b'\0'):
 if not row:continue
 meta,name=row.split(b'\t',1);mode,kind,sha=meta.decode().split()
 if kind=='blob':tree[canonical(name.decode())]=(name.decode(),sha)
proc=subprocess.Popen(['git','cat-file','--batch'],cwd=BASE/'upstream/hermes',stdin=subprocess.PIPE,stdout=subprocess.PIPE)
upstream={}
for name,sha in tree.values():
 proc.stdin.write((sha+'\n').encode());proc.stdin.flush()
 size=int(proc.stdout.readline().split()[2]);data=proc.stdout.read(size);proc.stdout.read(1)
 upstream[canonical(name)]=(name,*signatures(data))
proc.stdin.close();proc.wait()
paths=subprocess.check_output(['git','ls-files','-z'],cwd=SOURCE).split(b'\0')
local={}
for raw in paths:
 if not raw:continue
 name=raw.decode();p=SOURCE/name
 if p.is_file() and not p.is_symlink():local[canonical(name)]=(name,*signatures(p.read_bytes()))
rows=[]
for name in sorted(upstream.keys()|local.keys()):
 a=local.get(name);b=upstream.get(name)
 category='SCI path only' if not b else 'Hermes path only' if not a else 'identical' if a[1]==b[1] else 'mechanical name substitutions candidate' if a[2] and a[2]==b[2] else 'content review required'
 rows.append({'canonical_path':name,'sci_path':a[0] if a else '', 'hermes_path':b[0] if b else '', 'classification':category,'renamed':bool(a and b and a[0]!=b[0])})
with (BASE/'evidence/current-source-comparison.csv').open('w') as f:
 w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
from collections import Counter
summary={'source_head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=SOURCE,text=True).strip(),'target_pin':pin,'counts':dict(Counter(row['classification'] for row in rows)),'note':'Current tracked working-tree content; mechanical classification is not semantic equivalence. Path-only entries may reflect moves/deletions, not solely authorship. No common ancestor is assumed.'}
(BASE/'evidence/current-source-comparison.json').write_text(json.dumps(summary,indent=2)+'\n')
print(summary)
