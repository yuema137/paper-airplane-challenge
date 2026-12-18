"""Check package files and the pinned installed environment. No flight starts."""
from pathlib import Path
import hashlib,importlib.metadata,json,re,sys
ROOT=Path(__file__).resolve().parent
def check():
 if sys.version_info[:2]!=(3,12):raise ValueError('Use Python 3.12 (replays byte-identical on 3.12.0, 3.12.13, 3.12.14)')
 rows=(ROOT/'SHA256SUMS').read_text().splitlines()
 for row in rows:
  h,name=row.split('  ',1);p=ROOT/name
  if Path(name).is_absolute()or'..'in Path(name).parts or p.is_symlink()or not p.is_file()or hashlib.sha256(p.read_bytes()).hexdigest()!=h:raise ValueError('Package file mismatch: '+name)
 deps=[]
 for line in (ROOT/'requirements.txt').read_text().splitlines():
  line=line.strip()
  if not line or line.startswith('#'):continue
  name,version=line.split('==');actual=importlib.metadata.version(name)
  if actual!=version:raise ValueError('Dependency mismatch: '+name)
  deps.append(dict(package=name,version=actual))
 return dict(status='ready',version='paper-airplanes-v0.1',checked_files=len(rows),dependencies=deps)
if __name__=='__main__':
 try:print(json.dumps(check(),indent=2))
 except Exception as e:print(json.dumps(dict(status='not-ready',reason=str(e)),indent=2));raise SystemExit(1)
