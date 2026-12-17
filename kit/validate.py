"""Replay a submitted fold design. Validation alone earns no flight score."""
from pathlib import Path
import json,sys
ROOT=Path(__file__).resolve().parent;sys.path.insert(0,str(ROOT))
from preflight import check as preflight
from check_trials import runner,load

def validate(source):
 preflight();source=Path(source)
 if source.is_symlink()or not source.is_file()or source.stat().st_size>4_000_000:raise ValueError('Regular design.json of at most 4 MB required')
 trusted=runner();document,_=trusted.read(source);result=trusted.verify(document)
 return dict(status=result['status'],launch=result['launch'],properties=result['properties'])
if __name__=='__main__':
 try:
  if len(sys.argv)!=2:raise ValueError('Usage: python -I validate.py DESIGN.json')
  print(json.dumps(validate(sys.argv[1]),indent=2))
 except Exception as e:print(json.dumps(dict(status='invalid-input',reason=str(e)),indent=2));raise SystemExit(2)
