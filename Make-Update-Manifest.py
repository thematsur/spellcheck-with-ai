#!/usr/bin/env python3
import hashlib,json,pathlib,re,sys,urllib.parse,zipfile
if len(sys.argv)!=3:raise SystemExit('Usage: python3 Make-Update-Manifest.py OWNER/REPO archive.zip')
repo=sys.argv[1];p=pathlib.Path(sys.argv[2]);
if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',repo):raise SystemExit('Invalid owner/repository')
with zipfile.ZipFile(p) as z:m=json.loads(z.read('release.json'))
v=m['version'];assert re.fullmatch(r'\d+(?:\.\d+){1,3}',v)
m.update(url=f'https://github.com/{repo}/releases/download/v{v}/{urllib.parse.quote(p.name)}',sha256=hashlib.sha256(p.read_bytes()).hexdigest())
out=p.with_name('update.json');out.write_text(json.dumps(m,ensure_ascii=False,indent=2)+'\n');print(out)
