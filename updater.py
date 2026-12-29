"""Local or trusted HTTPS release updates. Never extract arbitrary archive paths."""
import hashlib, json, pathlib, re, shutil, tempfile, urllib.request, zipfile
VERSION='3.1.10'
DEFAULT_URL='https://github.com/thematsur/spellcheck-with-ai/releases/latest/download/update.json'
FILES=('app.py','report_import.py','updater.py','release.json')
def version(v):
 if not re.fullmatch(r'\d+(?:\.\d+){1,3}',v):raise ValueError('Неверная версия')
 return tuple(map(int,v.split('.')))
def read_https(url,limit):
 if not url.startswith('https://'):raise ValueError('Требуется HTTPS')
 with urllib.request.urlopen(url,timeout=15) as r:
  if not r.geturl().startswith('https://'):raise ValueError('Небезопасное перенаправление')
  data=r.read(limit+1)
 if len(data)>limit:raise ValueError('Файл слишком большой')
 return data
def check(url):
 m=json.loads(read_https(url,65536));return m if version(m['version'])>version(VERSION) else None
def download(m,path):
 data=read_https(m['url'],30*1024*1024)
 if hashlib.sha256(data).hexdigest()!=m['sha256'].lower():raise ValueError('Контрольная сумма не совпадает')
 path.write_bytes(data)
def install(path,base,backup_root):
 base=pathlib.Path(base);backup_root=pathlib.Path(backup_root)
 with zipfile.ZipFile(path) as z:
  if any(z.namelist().count(n)!=1 for n in FILES):raise ValueError('Неподдерживаемый архив обновления')
  names=list(FILES)
  for info in z.infolist():
   n=info.filename;p=pathlib.PurePosixPath(n)
   if info.is_dir() or n in FILES:continue
   if p.is_absolute() or '..' in p.parts or '\\' in n:continue
   if n=='AppIcon.icns' or (p.parts[0] in ('Documentation','dictionaries') and p.suffix.lower() in ('.txt','.pdf','.xlsx','.dic','.aff','.md')):
    # Do not replace user files; resources are inside the application only.
    if n in names:raise ValueError('Повтор имени файла')
    names.append(n)
  if sum(z.getinfo(n).file_size for n in names)>100*1024*1024:raise ValueError('Архив слишком большой')
  if any(z.getinfo(n).file_size>2*1024*1024 for n in FILES):raise ValueError('Файл кода слишком большой')
  data={n:z.read(n) for n in names}
  v=json.loads(data['release.json'])['version']
  if version(v)<=version(VERSION):raise ValueError('Версия не новее установленной')
  for n in FILES:
   if n.endswith('.py'):compile(data[n],n,'exec')
  backup_root.mkdir(parents=True,exist_ok=True)
  backup=pathlib.Path(tempfile.mkdtemp(prefix=VERSION+'-',dir=backup_root))
  existed=set()
  for n in names:
   dest=base/n
   if dest.exists():
    existed.add(n);b=backup/n;b.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(dest,b)
  changed=[]
  try:
   for n in names:
    dest=base/n;dest.parent.mkdir(parents=True,exist_ok=True)
    tmp=dest.with_name(dest.name+'.update');tmp.write_bytes(data[n]);tmp.replace(dest);changed.append(n)
  except Exception:
   for n in reversed(changed):
    if n in existed:shutil.copy2(backup/n,base/n)
    else:(base/n).unlink(missing_ok=True)
   raise
 return v,backup
