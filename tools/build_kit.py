"""Rebuild kit/SHA256SUMS and the deterministic evaluator ZIP from kit/.

Reproduces the v0.1 archive layout exactly: every regular file under kit/
except caches, sorted by path, DEFLATE, fixed timestamp, mode 0644, with
SHA256SUMS listing every other file. Running this on the v0.1 tree
reproduced paper-airplanes-v0.1.zip byte for byte (969c613a...).

    python tools/build_kit.py [--version 1.0] [--date 2026-12-17]
"""
from pathlib import Path
import argparse,hashlib,json,zipfile
ROOT=Path(__file__).resolve().parents[1];KIT=ROOT/'kit'

def kit_files():
    return {f.relative_to(KIT).as_posix():f for f in sorted(KIT.rglob('*'))
            if f.is_file() and '__pycache__' not in f.parts and not f.name.endswith('.pyc') and f.name!='.DS_Store'}

def build(version,date):
    files={k:p.read_bytes()for k,p in kit_files().items()if k!='SHA256SUMS'}
    sums=''.join(hashlib.sha256(v).hexdigest()+'  '+k+'\n'for k,v in sorted(files.items())).encode()
    (KIT/'SHA256SUMS').write_bytes(sums);files['SHA256SUMS']=sums
    out=ROOT/'docs'/f'paper-airplanes-v{version}.zip'
    with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED)as z:
        for k,v in sorted(files.items()):
            info=zipfile.ZipInfo(k,date);info.external_attr=0o100644<<16
            z.writestr(info,v,compress_type=zipfile.ZIP_DEFLATED)
    return dict(zip=out.name,files=len(files),sha256=hashlib.sha256(out.read_bytes()).hexdigest())

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('--version',default='1.0');a.add_argument('--date',default='2026-12-17')
    args=a.parse_args();y,m,d=map(int,args.date.split('-'))
    print(json.dumps(build(args.version,(y,m,d,0,0,0)),indent=2))
