import ctypes as C, ctypes.util, pathlib, re, unicodedata, zipfile, xml.etree.ElementTree as ET, collections, csv, tkinter as tk
from tkinter import ttk, filedialog, messagebox
BASE=pathlib.Path(__file__).resolve().parent/'dictionaries'
USER=pathlib.Path.home()/'Library/Application Support/AzeriSpellCheck/CUSTOM.DIC'

import json, locale, sys
from contextlib import closing
FILTER_NAMES=('Все','Необработанные','Исправленные','Отклонённые','Пропущенные')
def initial_ui_language():
 try:
  saved=USER.with_name('ui-language.txt').read_text(encoding='utf-8').strip()
  if saved in ('az','ru','tr','en'):return saved
 except (OSError,UnicodeError):pass
 try:
  saved=json.loads(USER.with_name('sessions.json').read_text()).get('ui_language')
  if saved in ('az','ru','tr','en'):return saved
 except (OSError,ValueError,AttributeError,UnicodeError):pass
 if sys.platform=='darwin':
  try:
   import subprocess
   result=subprocess.run(['/usr/bin/defaults','read','-g','AppleLanguages'],capture_output=True,text=True,timeout=2).stdout
   m=re.search(r'[a-z]{2}(?=[-_\s",)])',result)
   if m and m.group() in ('az','ru','tr','en'):return m.group()
  except (OSError,subprocess.SubprocessError):pass
 try:
  lang=(locale.getlocale()[0] or '').split('_')[0]
  if lang in ('az','ru','tr','en'):return lang
 except ValueError:pass
 return 'ru'
UI_LANGUAGE=initial_ui_language()
try:_LOCALES=json.loads((BASE.parent/'Documentation'/'locales.txt').read_text(encoding='utf-8'))
except (OSError,ValueError):_LOCALES={}
def tr(message,*args):
 result=_LOCALES.get(message,{}).get(UI_LANGUAGE,message)
 return result.format(*args) if args else result
def localized_error(exc):
 message=str(exc)
 if message in _LOCALES:return tr(message)
 for key in ('Некорректная строка REPORT: ',):
  if message.startswith(key):return tr(key)+message[len(key):]
 return message
_CATEGORY={'spelling':('Орфография','Spelling','Orfoqrafiya','Yazım'), 'grammar':('Грамматика','Grammar','Qrammatika','Dil bilgisi'), 'punctuation':('Пунктуация','Punctuation','Punktuasiya','Noktalama'), 'ocr':('OCR','OCR','OCR','OCR'), 'typography':('Типографика','Typography','Tipoqrafiya','Tipografi'), 'consistency':('Единообразие','Consistency','Ardıcıllıq','Tutarlılık'), 'fact':('Факт','Fact','Fakt','Olgu'), 'other':('Прочее','Other','Digər','Diğer')}
_PART={'body':('Основной текст','Body','Əsas mətn','Ana metin'),'heading':('Заголовок','Heading','Başlıq','Başlık'),'footnote':('Сноска','Footnote','Haşiyə','Dipnot'),'endnote':('Концевая сноска','Endnote','Son qeyd','Sonnot'),'table':('Таблица','Table','Cədvəl','Tablo'),'header':('Верхний колонтитул','Header','Üst kolontitul','Üstbilgi'),'footer':('Нижний колонтитул','Footer','Alt kolontitul','Altbilgi'),'unknown':('Неизвестно','Unknown','Naməlum','Bilinmiyor')}
def category_name(code):return _CATEGORY.get(code,(code,)*4)[('ru','en','az','tr').index(UI_LANGUAGE)]
def part_name(code):return _PART.get(code,(code,)*4)[('ru','en','az','tr').index(UI_LANGUAGE)]

def review_symbol(key,char=''):
 key=key.lower()
 aliases={'registered':'r','ssharp':'s','partialderivative':'d','ß':'s','®':'r','∂':'d','cyrillic_yeru':'s','cyrillic_ka':'r','cyrillic_ve':'d','ы':'s','к':'r','в':'d','return':'return','kp_enter':'return'}
 return aliases.get(key,aliases.get(char.lower(),key))
def norm(s): return unicodedata.normalize('NFC',s)
LANGUAGE='az'
LANG_NAMES={'az':'Azərbaycan dili','ru':'Русский','tr':'Türkçe','en':'English'}
DICT_NAMES={'az':('az','az_AZ'),'ru':('ru_RU','ru'),'tr':('tr_TR','tr'),'en':('en_US','en_GB','en')}
def lower_for(s,lang):
 s=norm(s)
 return norm((s.replace('İ','i').replace('I','ı') if lang in ('az','tr') else s).lower())
def lower(s):return lower_for(s,LANGUAGE)
def upper(s):return (s.replace('i','İ').replace('ı','I') if LANGUAGE in ('az','tr') else s).upper()
def dict_pair(lang):
 for folder in (USER.parent/'dictionaries',BASE,pathlib.Path('/opt/local/share/hunspell'),pathlib.Path('/usr/share/hunspell'),pathlib.Path('/usr/local/share/hunspell')):
  for name in DICT_NAMES[lang]:
   aff=folder/(name+'.aff');dic=folder/(name+'.dic')
   if aff.is_file() and dic.is_file():return aff,dic
 raise FileNotFoundError(tr('Не найден словарь ')+LANG_NAMES[lang]+tr('. Словари → Установить словарь языка…'))
def detect_language(text):
 sample=text[:30000]; letters=[x for x in sample if x.isalpha()]
 if len(letters)<30:return None
 if sum('а'<=x.lower()<='я' or x.lower()=='ё' for x in letters)>len(letters)*.45:return 'ru'
 if 'ə' in sample.lower():return 'az'
 words=collections.Counter(re.findall(r'[^\W\d_]+',sample.lower()))
 signals={'az':('və','üçün','ilə','deyil','olan','həm','bu','bir'),'tr':('ve','için','ile','değil','olan','hem','bir','bu'),'en':('the','and','of','to','is','was','with','that')}
 scores={lang:sum(words[w] for w in ls) for lang,ls in signals.items()};rank=sorted(scores,key=scores.get,reverse=True)
 return rank[0] if scores[rank[0]]>=5 and scores[rank[0]]>=scores[rank[1]]*1.6 else None
def preserve_case(old,new):
 if old.isupper(): return upper(new)
 if old.islower(): return lower(new)
 if old[:1].isupper() and old[1:].islower(): return upper(new[:1])+lower(new[1:])
 return new
class Engine:
 def __init__(self,readonly=False,lang=None):
  self.lang=lang or LANGUAGE;self.path=USER if self.lang=='az' else USER.with_name('CUSTOM_'+self.lang.upper()+'.DIC');self.key=lambda w:lower_for(w,self.lang)
  paths=['/opt/local/lib/libhunspell-1.7.dylib','/opt/local/lib/libhunspell.dylib',*map(str,pathlib.Path('/opt/local/lib').glob('libhunspell*.dylib')),ctypes.util.find_library('hunspell'),'/opt/homebrew/lib/libhunspell-1.7.dylib','/usr/local/lib/libhunspell-1.7.dylib','libhunspell-1.7.so.0']
  for p in paths:
   if not p: continue
   try: self.lib=C.CDLL(p); break
   except OSError: pass
  else: raise RuntimeError('Hunspell library not found. On MacPorts run: sudo port install hunspell')
  l=self.lib; l.Hunspell_create.argtypes=[C.c_char_p,C.c_char_p]; l.Hunspell_create.restype=C.c_void_p; l.Hunspell_spell.argtypes=[C.c_void_p,C.c_char_p]; l.Hunspell_spell.restype=C.c_int
  aff,dic=dict_pair(self.lang);self.h=l.Hunspell_create(str(aff).encode(),str(dic).encode())
  if not self.h: raise RuntimeError('Cannot load dictionary')
  l.Hunspell_destroy.argtypes=[C.c_void_p];l.Hunspell_get_dic_encoding.argtypes=[C.c_void_p];l.Hunspell_get_dic_encoding.restype=C.c_char_p
  self.encoding=l.Hunspell_get_dic_encoding(self.h).decode('ascii')
  self.words=set()
  if self.lang=='az':
   for p in BASE.glob('Azerbaijani-*.dic'):
    if 'Custom' not in p.name:self.words.update(self.key(x.strip()) for x in p.read_text(encoding='utf-8-sig').splitlines()[4:] if x.strip())
  self.personal=set(self.path.read_text(encoding='utf-16').splitlines()) if self.path.exists() else (set((BASE/'Azerbaijani-Custom.dic').read_text(encoding='utf-8-sig').splitlines()[4:]) if self.lang=='az' and (BASE/'Azerbaijani-Custom.dic').is_file() else set())
  old=USER.with_name('personal.txt')
  if self.lang=='az' and old.exists():self.personal.update(old.read_text(encoding='utf-8').splitlines())
  if not readonly:self.persist()
  else:self.keys={self.key(x) for x in self.personal}
  l.Hunspell_suggest.argtypes=[C.c_void_p,C.POINTER(C.POINTER(C.c_char_p)),C.c_char_p]; l.Hunspell_suggest.restype=C.c_int
  l.Hunspell_free_list.argtypes=[C.c_void_p,C.POINTER(C.POINTER(C.c_char_p)),C.c_int]
 def __del__(self):
  if getattr(self,'h',None):
   try:self.lib.Hunspell_destroy(self.h)
   except Exception:pass
   self.h=None
 def persist(self):
  self.path.parent.mkdir(parents=True,exist_ok=True)
  if self.path.exists(): self.path.with_suffix('.bak').write_bytes(self.path.read_bytes())
  tmp=self.path.with_suffix('.tmp'); tmp.write_text('\n'.join(sorted(self.personal))+'\n',encoding='utf-16'); tmp.replace(self.path)
  self.keys={self.key(x) for x in self.personal}
 def correct(self,w):
  if self.key(w) in self.keys or self.key(w) in self.words:return True
  try:return bool(self.lib.Hunspell_spell(self.h,w.encode(self.encoding)))
  except UnicodeEncodeError:return False
 def add(self,w): self.add_many([w])
 def add_many(self,words,automatic=False):
  fresh=set()
  for raw in words:
   w=self.key(raw.strip())
   if w and w not in self.keys and (not automatic or not self.correct(w)):fresh.add(w)
  if not fresh:return
  # Append only new words; full atomic rewrite remains available for undo/import.
  if self.path.exists():
   with self.path.open('rb') as f: bom=f.read(2)
   with self.path.open('ab') as f:f.write(('\n'.join(sorted(fresh))+'\n').encode('utf-16-le' if bom==b'\xff\xfe' else 'utf-16-be'))
  else:
   self.path.parent.mkdir(parents=True,exist_ok=True)
   tmp=self.path.with_suffix('.tmp'); tmp.write_text('\n'.join(sorted(self.personal|fresh))+'\n',encoding='utf-16'); tmp.replace(self.path)
  self.personal.update(fresh); self.keys.update(fresh)
 def suggest(self,w):
  try:w.encode(self.encoding)
  except UnicodeEncodeError:return []
  a=C.POINTER(C.c_char_p)(); n=self.lib.Hunspell_suggest(self.h,C.byref(a),w.encode(self.encoding)); result=[a[i].decode(self.encoding,errors='replace') for i in range(n)]; self.lib.Hunspell_free_list(self.h,C.byref(a),n); return result
import shutil, copy, difflib, io, json, hashlib, bisect, threading, queue
from concurrent.futures import Future
import os, time, tempfile, uuid

class ReviewExecutor:
 """One cancellable queue per worker; no non-daemon interpreter join."""
 def __init__(self,max_workers=1):
  self._queue=queue.Queue();self._lock=threading.Lock();self._closed=False;self._threads=[]
  for _ in range(max_workers):
   t=threading.Thread(target=self._worker,daemon=True);t.start();self._threads.append(t)
 def _worker(self):
  while True:
   item=self._queue.get()
   if item is None:return
   future,fn,args,kwargs=item
   if not future.set_running_or_notify_cancel():continue
   try:future.set_result(fn(*args,**kwargs))
   except BaseException as exc:future.set_exception(exc)
   finally:item=future=fn=args=kwargs=None
 def submit(self,fn,*args,**kwargs):
  with self._lock:
   if self._closed:raise RuntimeError('Worker closed')
   future=Future();self._queue.put((future,fn,args,kwargs));return future
 def shutdown(self,wait=False,cancel_futures=True):
  with self._lock:
   if not self._closed:
    self._closed=True
    if cancel_futures:
     while True:
      try:item=self._queue.get_nowait()
      except queue.Empty:break
      if item is not None:item[0].cancel()
    for t in self._threads:self._queue.put(None)
  if wait:
   for t in self._threads:t.join()

class BoundedCache(collections.OrderedDict):
 def __init__(self,limit):
  super().__init__();self.limit=limit
 def __setitem__(self,key,value):
  super().__setitem__(key,value);self.move_to_end(key)
  while len(self)>self.limit:self.popitem(last=False)
 def __getitem__(self,key):
  value=super().__getitem__(key);self.move_to_end(key);return value

class InstanceGuard:
 """Local exclusive lock, automatically released on exit; forward launch requests."""
 def __init__(self,directory):
  import fcntl
  self.directory=pathlib.Path(directory);self.directory.mkdir(parents=True,exist_ok=True)
  self.inbox=self.directory/'instance-requests';self.inbox.mkdir(mode=0o700,exist_ok=True)
  self.lock=(self.directory/'app-instance.lock').open('a+')
  try:fcntl.flock(self.lock.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB);self.owner=True
  except BlockingIOError:self.owner=False
 def forward(self,path=None):
  dest=self.inbox/(uuid.uuid4().hex+'.json');tmp=dest.with_suffix('.tmp')
  tmp.write_text(json.dumps({'path':str(pathlib.Path(path).resolve()) if path else '', 'time':time.time()}),encoding='utf-8')
  tmp.replace(dest)
 def requests(self):
  for entry in sorted(self.inbox.glob('*.json'),key=lambda p:p.name):
   try:
    data=json.loads(entry.read_text(encoding='utf-8'))
    if abs(time.time()-float(data['time']))<60:yield data['path']
   except (OSError,ValueError,KeyError,TypeError):pass
   finally:
    try:entry.unlink()
    except OSError:pass
 def close(self):
  self.lock.close()

from xml.sax.saxutils import escape
NS='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
TOKEN=re.compile(r'[A-Za-zÀ-ÖØ-öø-ÿƏəİıĞğŞşА-Яа-яЁё]+')
# Conservative OCR candidates, kept separate from dictionary words.
OCR_PATTERNS=[(r'(?<!\w)[A-ZƏİÖÜĞÇŞ]\.[A-ZƏİÖÜĞÇŞ][a-zəıöüğçşi]{2,}', tr('Пробел после точки / одиночная буква')),
 (r'(?<=[a-zəıöüğçşi]{2})[,;:!?][A-Za-zƏəİıÖöÜüĞğÇçŞş]+',tr('Нет пробела после знака')),
 (r'(?<=[a-zəıöüğçşi]{2})\.[A-ZƏİÖÜĞÇŞ][a-zəıöüğçşi]{2,}',tr('Нет пробела после точки')),
 (r' +[,.;:!?]',tr('Пробел перед знаком')),(r'[,;:]{2,}|[!?]{3,}',tr('Повтор знаков')),
 (r'(?<!\w)[A-Za-zƏəİıÖöÜüĞğÇçŞş][a-zəıöüğçşi]+[A-ZƏİÖÜĞÇŞ][a-zəıöüğçşi]+',tr('Слитные слова / регистр')),
 (r'(?<![\w(])[A-ZƏİÖÜĞÇŞ](?= [A-ZƏİÖÜĞÇŞ][a-zəıöüğçşi]{2,})',tr('Одиночная буква'))]
def ocr_candidates(text,lang=None):
 lang=LANGUAGE if lang is None else lang
 found=[]
 extra=[(r' {2,}', tr('Лишние пробелы')),(r'(?i)\b([^\W\d_]+)[ \t]+\1\b',tr('Повтор слова')),(r'[\u200b\u200c\u200d\ufeff\u00ad]',tr('Невидимый символ')),(r'(?<!\w)(?=[A-Za-zƏəİıÖöÜüĞğÇçŞşА-Яа-яЁё]*[А-Яа-яЁё])(?=[A-Za-zƏəİıÖöÜüĞğÇçŞşА-Яа-яЁё]*[A-Za-zƏəİıÖöÜüĞğÇçŞş])[A-Za-zƏəİıÖöÜüĞğÇçŞşА-Яа-яЁё]+',tr('Смешение алфавитов'))]
 for pattern,label in OCR_PATTERNS+extra:
  if lang in ('en','ru') and label==tr('Одиночная буква'):continue
  if lang=='ru':pattern=pattern.replace('A-ZƏİÖÜĞÇŞ','A-ZƏİÖÜĞÇŞА-ЯЁ').replace('a-zəıöüğçşi','a-zəıöüğçşiа-яё').replace('A-Za-zƏəİıÖöÜüĞğÇçŞş','A-Za-zƏəİıÖöÜüĞğÇçŞşА-Яа-яЁё') if label!=tr('Смешение алфавитов') else pattern
  for m in re.finditer(pattern,text):
   a,b=m.span(); w=m.group()
   found.append((a,b,w,label))
 result=[]
 for item in sorted(found,key=lambda h:(h[0],-h[1])):
  if not result or item[0]>=result[-1][1]:result.append(item)
 return result
def ocr_suggestions(w):
 v=re.sub(r'[\u200b\u200c\u200d\ufeff\u00ad]','',w)
 v=re.sub(r' {2,}',' ',v)
 v=re.sub(r'(?i)\b([^\W\d_]+)[ \t]+\1\b',r'\1',v)
 v=re.sub(r' +([,.;:!?])',r'\1',v)
 v=re.sub(r'([,.;:!?])(?=[A-Za-zƏəİıÖöÜüĞğÇçŞş])',r'\1 ',v)
 v=re.sub(r'([,;:])\1+',r'\1',v)
 v=re.sub(r'(?<=[a-zəıöüğçşi])(?=[A-ZƏİÖÜĞÇŞ])',' ',v)
 return [v] if v!=w else []
def scan(text,correct):
 return [(m.start(),m.end(),m.group()) for m in TOKEN.finditer(text) if len(m.group())>1 and not correct(m.group())]
def paragraph_style_groups(paras):
 """Reuse identical Tk text tags and merge consecutive ranges of the same style."""
 groups={}
 for i,para in enumerate(paras,1):
  pr=para.find(NS+'pPr')
  if pr is None:continue
  opts={};ind=pr.find(NS+'ind');jc=pr.find(NS+'jc')
  if ind is not None:
   def px(k):
    try:return int(int(ind.get(NS+k,'0'))/15)
    except ValueError:return 0
   opts.update(lmargin1=max(0,px('left')+px('firstLine')-px('hanging')),lmargin2=max(0,px('left')),rmargin=max(0,px('right')))
  if jc is not None and jc.get(NS+'val') in ('left','right','center'):opts['justify']=jc.get(NS+'val')
  if not opts:continue
  key=tuple(sorted(opts.items()));ranges=groups.setdefault(key,[])
  if ranges and ranges[-1][1]==i:ranges[-1]=(ranges[-1][0],i+1)
  else:ranges.append((i,i+1))
 return [(dict(k),ranges) for k,ranges in groups.items()]

def scan_index(text):
 """Cheap direct Tk line/column indices for immutable BMP text.
 Fallback to the historical +Nc expression where Tk's non-BMP counting varies."""
 if any(ord(ch)>0xffff for ch in text):return lambda n:'1.0 + %dc'%n
 starts=[0]+[m.end() for m in re.finditer(r'\n',text)]
 def index(n):
  line=bisect.bisect_right(starts,n)-1
  return f'{line+1}.{n-starts[line]}'
 return index

def scan_snapshot(text,lang,active,ignored,skipped,cancel,progress=lambda n:None,engine_factory=Engine):
 """A worker owns its own readonly Hunspell handle; never access Tk or mutate the book."""
 if cancel.is_set():return None
 engine=engine_factory(readonly=True,lang=lang)
 cache=BoundedCache(60000);bad=[];total=0;size=max(1,len(text));progress(5)
 for m in TOKEN.finditer(text):
  total+=1
  if total%256==0:
   if cancel.is_set():return None
   progress(5+int(65*m.start()/size))
  w=m.group()
  if len(w)<=1:continue
  k=lower_for(w,lang)
  if k not in cache:cache[k]=engine.correct(w)
  if not cache[k]:bad.append((m.start(),m.end(),w))
 if cancel.is_set():return None
 progress(72)
 ocr={(a,b,w):label for a,b,w,label in ocr_candidates(text,lang)}
 if cancel.is_set():return None
 visible={};counts=collections.Counter()
 for tag,items in (('bad',bad),('ocr',ocr)):
  rows=[]
  for i,(a,b,w) in enumerate(items):
   if i%256==0 and cancel.is_set():return None
   k=lower_for(w,lang);prefix='ocr:' if tag=='ocr' else ''
   if prefix+k in ignored or (a,prefix+w) in skipped:continue
   rows.append((a,b,w))
   if tag==active:counts[k]+=1
  visible[tag]=rows
 progress(80)
 return total,ocr,visible,counts,cache

def remap_hits(hits,edits):
 edits=sorted(edits); ends=[b for a,b,v in edits]; starts={a for a,b,v in edits}; sums=[0]
 for a,b,v in edits:sums.append(sums[-1]+len(v)-(b-a))
 return [(a+sums[bisect.bisect_right(ends,a)],b+sums[bisect.bisect_right(ends,a)],w) for a,b,w in hits if a not in starts]
def own_text_nodes(para):
 result=[]
 def walk(el):
  for child in el:
   if child.tag==NS+'p':continue
   if child.tag==NS+'t':result.append(child)
   else:walk(child)
 walk(para);return result
def declared_outline(element):
 if element is None:return None
 prop=element.find('./'+NS+'pPr/'+NS+'outlineLvl')
 if prop is None:return None
 try:return int(prop.get(NS+'val','9'))
 except ValueError:return None

def heading_name_level(name):
 name=unicodedata.normalize('NFC',name or '').strip().casefold()
 if name in ('title','heading','название','заголовок','başlık','başlıq','sərlövhə'):return 0
 match=re.fullmatch(r'(?:heading|заголовок|başlık|başlıq|sərlövhə)[ _-]*([1-9])',name)
 return int(match.group(1))-1 if match else None

def heading_styles(z):
 try:root=ET.fromstring(z.read('word/styles.xml'))
 except (KeyError,ET.ParseError):return {}
 styles={el.get(NS+'styleId'):el for el in root.findall(NS+'style') if el.get(NS+'type')=='paragraph'}
 resolved={}
 def lookup(key,seen=()):
  if key in resolved:return resolved[key]
  if key in seen:return None
  el=styles.get(key)
  if el is None:return heading_name_level(key)
  level=declared_outline(el)
  if level is None:
   name=el.find(NS+'name')
   level=heading_name_level(name.get(NS+'val') if name is not None else key)
  if level is None:level=heading_name_level(key)
  if level is None:
   based=el.find(NS+'basedOn')
   if based is not None:level=lookup(based.get(NS+'val'),seen+(key,))
  resolved[key]=level
  return level
 for key in styles:lookup(key)
 return resolved

def paragraph_heading(para,styles):
 level=declared_outline(para)
 if level is None:
  style=para.find('./'+NS+'pPr/'+NS+'pStyle')
  key=style.get(NS+'val','') if style is not None else ''
  level=styles.get(key,heading_name_level(key))
 return level if level is not None and 0<=level<9 else None

def chapter_items(doc):
 if not doc:return []
 levels=getattr(doc,'heading_levels',[])
 return [(i+1,level,' '.join(doc.parts[i].split())) for i,level in enumerate(levels) if level is not None and doc.parts[i].strip()]

def chapter_at(lines,line):
 return bisect.bisect_right(lines,line)-1

# PDF source mapping from OCR-generated bookmarks. 0 = unknown, never a PDF page.
SOURCE_BOOKMARK=re.compile(r'^SC_P(\d{6,})_B(\d{6,})$')
def paragraph_pdf_marks(para):
 result=[];offset=0
 def walk(el):
  nonlocal offset
  for c in el:
   if c.tag==NS+'p':continue
   if c.tag==NS+'bookmarkStart':
    m=SOURCE_BOOKMARK.fullmatch(c.get(NS+'name',''))
    if m:result.append((offset,int(m[1]) or None))
   elif c.tag==NS+'t':offset+=len(c.text or '')
   else:walk(c)
 walk(para)
 return result

def pdf_mark_page(marks,offset):
 page=None
 for pos,p in marks:
  if pos>offset:break
  page=p
 return page

def source_page(doc,offset):
 if not doc or doc.xml is None or not doc.parts:return None
 starts=doc.starts();i=bisect.bisect_right(starts,max(0,offset))-1
 if not 0<=i<len(doc.paras):return None
 return pdf_mark_page(paragraph_pdf_marks(doc.paras[i]),max(0,offset-starts[i]))

def pdf_edit_marks(paras,parts,x,y,value):
 # Remap source ranges through a structural edit, including unknown boundaries.
 if not any(paragraph_pdf_marks(p) for p in paras):return None
 marks=[];pos=0
 for para,text in zip(paras,parts):
  marks.append((pos,None))
  marks.extend((pos+a,page) for a,page in paragraph_pdf_marks(para))
  pos+=len(text)+1
 delta=len(value)-(y-x)
 out=[(a,p) for a,p in marks if a<x]
 if value:out.append((x,pdf_mark_page(marks,x)))
 out.append((x+len(value),pdf_mark_page(marks,y)))
 out.extend((a+delta,p) for a,p in marks if a>y)
 return sorted(dict(out).items())

def add_pdf_marks(para,text,marks,next_id,run_prop=None):
 # Use fresh, unique IDs; do not make bookmark text visible in Word.
 if not marks or not any(p is not None for _,p in marks):
  marks=[]
 def run(value):
  r=ET.SubElement(para,NS+'r')
  if run_prop is not None:r.append(copy.deepcopy(run_prop))
  t=ET.SubElement(r,NS+'t',{'{http://www.w3.org/XML/1998/namespace}space':'preserve'});t.text=value
 pos=0
 for a,p in marks:
  a=max(pos,min(len(text),a))
  if a>pos:run(text[pos:a])
  ident=next_id(); ET.SubElement(para,NS+'bookmarkStart',{NS+'id':str(ident),NS+'name':f'SC_P{p or 0:06d}_B{ident:06d}'})
  ET.SubElement(para,NS+'bookmarkEnd',{NS+'id':str(ident)});pos=a
 if pos<len(text) or not marks:run(text[pos:])

# Treat the editor's character stream as Word text while retaining inline
# XML whose visual representation is not part of that stream.
def inline_len(el):
 return len(el.text or '') if el.tag==NS+'t' else sum(len(t.text or '') for t in own_text_nodes(el))

def split_inline(items,offset,zero_left=None):
 """Copy and split only text runs/hyperlinks. Zero-width elements stay intact."""
 total=sum(inline_len(el) for el in items)
 if not 0<=offset<=total:raise ValueError('Invalid paragraph offset')
 if zero_left is None:zero_left=offset>0
 left=[];right=[];pos=0
 for el in items:
  n=inline_len(el)
  if not n:
   # At internal boundaries keep adjacent zero-width markers on one side.
   (left if pos<offset or pos==offset and zero_left else right).append(copy.deepcopy(el))
  elif pos+n<=offset:left.append(copy.deepcopy(el))
  elif pos>=offset:right.append(copy.deepcopy(el))
  else:
   k=offset-pos
   if el.tag==NS+'t':
    a,b=copy.deepcopy(el),copy.deepcopy(el)
    a.text=(el.text or '')[:k];b.text=(el.text or '')[k:]
    for node in (a,b):node.set('{http://www.w3.org/XML/1998/namespace}space','preserve')
   elif el.tag in (NS+'r',NS+'hyperlink'):
    props=[c for c in el if c.tag==NS+'rPr']
    x,y=split_inline([c for c in el if c.tag!=NS+'rPr'],k,True)
    a,b=ET.Element(el.tag,el.attrib),ET.Element(el.tag,el.attrib)
    for node,content in ((a,x),(b,y)):
     node.extend(copy.deepcopy(props));node.extend(content)
   else:
    raise ValueError(tr('Разрыв или объединение сложного абзаца не поддерживается'))
   left.append(a);right.append(b)
  pos+=n
 return left,right

def editable_inline(para):
 # Strip only our own paired, zero-length OCR bookmarks; recreate their
 # page map below. User bookmarks, comments and references are not stripped.
 items=[el for el in para if el.tag!=NS+'pPr']
 skip=set()
 for i,(a,b) in enumerate(zip(items,items[1:])):
  if a.tag==NS+'bookmarkStart' and SOURCE_BOOKMARK.fullmatch(a.get(NS+'name','')) and b.tag==NS+'bookmarkEnd' and a.get(NS+'id')==b.get(NS+'id'):
   skip.update((i,i+1))
 return [el for i,el in enumerate(items) if i not in skip]

def deletable_inline(items):
 # Removing ordinary text is safe; silently dropping a drawing, reference,
 # bookmark, field, or another unrepresented Word object is not.
 return all(el.tag in (NS+'t',NS+'rPr') or el.tag in (NS+'r',NS+'hyperlink') and deletable_inline(list(el)) for el in items)

def new_text_run(text,prop):
 r=ET.Element(NS+'r')
 if prop is not None:r.append(copy.deepcopy(prop))
 ET.SubElement(r,NS+'t',{'{http://www.w3.org/XML/1998/namespace}space':'preserve'}).text=text
 return r

def insert_source_marks(items,marks,next_id):
 if not marks or not any(page is not None for _,page in marks):return items
 out=[];pos=0;rest=items
 for offset,page in marks:
  left,rest=split_inline(rest,offset-pos,False);out.extend(left)
  ident=next_id()
  out.extend([ET.Element(NS+'bookmarkStart',{NS+'id':str(ident),NS+'name':f'SC_P{page or 0:06d}_B{ident:06d}'}),ET.Element(NS+'bookmarkEnd',{NS+'id':str(ident)})])
  pos=offset
 out.extend(rest);return out


def pdf_pdfium():
 try:import pypdfium2 as pdfium
 except (ImportError,OSError):return None
 return pdfium

class MacPDF:
 """CoreGraphics/ImageIO renderer on macOS, no Python packages required."""
 class Point(C.Structure):_fields_=[('x',C.c_double),('y',C.c_double)]
 class Size(C.Structure):_fields_=[('width',C.c_double),('height',C.c_double)]
 class Transform(C.Structure):_fields_=[('a',C.c_double),('b',C.c_double),('c',C.c_double),('d',C.c_double),('tx',C.c_double),('ty',C.c_double)]
 def __init__(self,path):
  if sys.platform!='darwin':raise RuntimeError(tr('Для просмотра PDF установите PDFium (pypdfium2) и Pillow.'))
  class Rect(C.Structure):_fields_=[('origin',self.Point),('size',self.Size)]
  self.Rect=Rect;P=C.c_void_p;D=C.c_double;S=C.c_size_t;I=C.c_int;L=C.c_long
  cf=C.CDLL('/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation')
  cg=C.CDLL('/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics')
  im=C.CDLL('/System/Library/Frameworks/ImageIO.framework/ImageIO')
  def fn(lib,name,args,result):
   f=getattr(lib,name);f.argtypes=args;f.restype=result;setattr(self,name,f)
  fn(cf,'CFURLCreateFromFileSystemRepresentation',[P,C.c_char_p,L,C.c_ubyte],P)
  fn(cf,'CFStringCreateWithCString',[P,C.c_char_p,C.c_uint32],P)
  fn(cf,'CFDataCreateMutable',[P,L],P);fn(cf,'CFDataGetLength',[P],L);fn(cf,'CFDataGetBytePtr',[P],P);fn(cf,'CFRelease',[P],None)
  fn(cg,'CGPDFDocumentCreateWithURL',[P],P);fn(cg,'CGPDFDocumentRelease',[P],None)
  fn(cg,'CGPDFDocumentGetNumberOfPages',[P],S);fn(cg,'CGPDFDocumentGetPage',[P,S],P)
  fn(cg,'CGPDFPageGetBoxRect',[P,I],Rect);fn(cg,'CGPDFPageGetRotationAngle',[P],I)
  fn(cg,'CGPDFPageGetDrawingTransform',[P,I,Rect,I,C.c_ubyte],self.Transform)
  fn(cg,'CGColorSpaceCreateDeviceRGB',[],P);fn(cg,'CGColorSpaceRelease',[P],None)
  fn(cg,'CGBitmapContextCreate',[P,S,S,S,S,P,C.c_uint32],P);fn(cg,'CGContextRelease',[P],None)
  fn(cg,'CGContextSetRGBFillColor',[P,D,D,D,D],None);fn(cg,'CGContextFillRect',[P,Rect],None)
  fn(cg,'CGContextConcatCTM',[P,self.Transform],None);fn(cg,'CGContextDrawPDFPage',[P,P],None)
  fn(cg,'CGBitmapContextCreateImage',[P],P);fn(cg,'CGImageRelease',[P],None)
  fn(im,'CGImageDestinationCreateWithData',[P,P,S,P],P);fn(im,'CGImageDestinationAddImage',[P,P,P],None)
  fn(im,'CGImageDestinationFinalize',[P],C.c_ubyte)
  raw=str(path).encode('utf-8');url=self.CFURLCreateFromFileSystemRepresentation(None,raw,len(raw),False)
  if not url:raise ValueError(tr('Не удалось открыть PDF'))
  try:self.pdf=self.CGPDFDocumentCreateWithURL(url)
  finally:self.CFRelease(url)
  if not self.pdf:raise ValueError(tr('Не удалось открыть PDF'))
 def close(self):
  if getattr(self,'pdf',None):self.CGPDFDocumentRelease(self.pdf);self.pdf=None
 def __enter__(self):return self
 def __exit__(self,*_):self.close()
 def count(self):return int(self.CGPDFDocumentGetNumberOfPages(self.pdf))
 def render(self,page,width):
  pg=self.CGPDFDocumentGetPage(self.pdf,page)
  if not pg:raise ValueError(tr('Страница PDF не найдена'))
  crop=self.CGPDFPageGetBoxRect(pg,1);w,h=crop.size.width,crop.size.height
  if self.CGPDFPageGetRotationAngle(pg)%180:w,h=h,w
  if w<=0 or h<=0:raise ValueError(tr('Страница PDF не найдена'))
  width,height=pdf_size(w,h,width);rect=self.Rect(self.Point(0,0),self.Size(width,height))
  cs=self.CGColorSpaceCreateDeviceRGB();ctx=None;image=None;data=None;uti=None;dest=None
  try:
   ctx=self.CGBitmapContextCreate(None,width,height,8,width*4,cs,1)
   if not ctx:raise RuntimeError(tr('Не удалось отобразить PDF'))
   self.CGContextSetRGBFillColor(ctx,1,1,1,1);self.CGContextFillRect(ctx,rect)
   self.CGContextConcatCTM(ctx,self.CGPDFPageGetDrawingTransform(pg,1,rect,0,True));self.CGContextDrawPDFPage(ctx,pg)
   image=self.CGBitmapContextCreateImage(ctx);data=self.CFDataCreateMutable(None,0);uti=self.CFStringCreateWithCString(None,b'public.png',0x08000100)
   if not image or not data or not uti:raise RuntimeError(tr('Не удалось отобразить PDF'))
   dest=self.CGImageDestinationCreateWithData(data,uti,1,None)
   if not dest:raise RuntimeError(tr('Не удалось отобразить PDF'))
   self.CGImageDestinationAddImage(dest,image,None)
   if not self.CGImageDestinationFinalize(dest):raise RuntimeError(tr('Не удалось отобразить PDF'))
   return C.string_at(self.CFDataGetBytePtr(data),self.CFDataGetLength(data)),width,height
  finally:
   for obj in (dest,uti,data):
    if obj:self.CFRelease(obj)
   if image:self.CGImageRelease(image)
   if ctx:self.CGContextRelease(ctx)
   if cs:self.CGColorSpaceRelease(cs)

def pdf_size(w,h,width):
 scale=min(max(100,min(1800,width))/w,2600/max(w,h),(4500000/(w*h))**.5)
 return max(1,round(w*scale)),max(1,round(h*scale))

def pdf_count(path):
 pdfium=pdf_pdfium()
 if pdfium is not None:
  with pdfium.PdfDocument(str(path)) as pdf:return len(pdf)
 with MacPDF(path) as pdf:return pdf.count()

def pdf_render(path,page,width):
 pdfium=pdf_pdfium()
 if pdfium is not None:
  try:from PIL import Image
  except ImportError:pass
  else:
   with pdfium.PdfDocument(str(path)) as pdf:
    with closing(pdf[page-1]) as pg:
     pw,ph=pg.get_size();w,h=pdf_size(pw,ph,width)
     with closing(pg.render(scale=min(w/pw,h/ph))) as bitmap:
      im=bitmap.to_pil().convert('RGB');out=io.BytesIO();im.save(out,format='PNG')
      return out.getvalue(),im.width,im.height
 with MacPDF(path) as pdf:return pdf.render(page,width)

_PDF_CYR=dict(zip('АБВГҒДЕӘЖЗИЫЈКҜЛМНОӨПРСТУҮФХҺЧҸШ','ABVQĞDEƏJZİIYKG LMNOÖPRSTUÜFXHÇCŞ'.replace(' ','')))
_PDF_CYR.update({c.lower():v.replace('İ','i').replace('I','ı').lower() for c,v in list(_PDF_CYR.items())})
_PDF_CYR.update({'Й':'Y','й':'y','Ь':'','ь':'','Ъ':'','ъ':''})
def pdf_terms(text):
 text=''.join(_PDF_CYR.get(c,c) for c in text)
 return re.findall(r'[^\W\d_]+',norm(text).replace('İ','i').replace('I','ı').casefold())

def pdf_text_index(path,total,cancel):
 # Real PDF text layer, or already-paid OCR cache; never call an API.
 index=[]; pdfium=pdf_pdfium()
 try:
  if pdfium is not None:
   with pdfium.PdfDocument(str(path)) as pdf:
    for i in range(len(pdf)):
     if cancel.is_set():return []
     with closing(pdf[i]) as page:
      with closing(page.get_textpage()) as textpage:words=pdf_terms(textpage.get_text_range())
     if len(words)>=4:index.append((i+1,i+1,words))
  else:
   from pypdf import PdfReader
   for i,page in enumerate(PdfReader(str(path)).pages,1):
    if cancel.is_set():return []
    words=pdf_terms(page.extract_text() or '')
    if len(words)>=4:index.append((i,i,words))
 except Exception:pass
 folder=pathlib.Path(path).with_name(pathlib.Path(path).stem+'_out')
 for cache_name in ('ocr_cache_pages_v1','ocr_cache_v2'):
  cache=folder/cache_name
  if not cache.is_dir():continue
  for f in sorted(cache.glob('chunk_*.txt')):
   if cancel.is_set():return []
   m=re.fullmatch(r'chunk_(\d+)-(\d+)',f.stem)
   if not m:continue
   a,b=map(int,m.groups())
   if not 1<=a<=b<=total:continue
   try:text=f.read_text(encoding='utf-8')
   except (OSError,UnicodeError):continue
   pieces=re.split(r'(?im)^\s*\[PAGE:(\d+)\]\s*$',text)
   nums=[int(v) for v in pieces[1::2]]
   if nums==list(range(1,b-a+2)):
    for n,t in zip(nums,pieces[2::2]):
     words=pdf_terms(t)
     if len(words)>=4:index.append((a+n-1,a+n-1,words))
   else:
    words=pdf_terms(text)
    if len(words)>=4:index.append((a,b,words))
  # Deduplicate exact/range hits below, so both caches may coexist.
 return index

def pdf_find(index,context):
 words=pdf_terms(context)
 if len(words)<4:return None
 n=3 if len(words)>=6 else 2
 grams=set(zip(*(words[i:] for i in range(n))))
 scores={}
 for a,b,tokens in index:
  hits=len(grams.intersection(zip(*(tokens[i:] for i in range(n)))))
  if hits:scores[(a,b)]=max(hits,scores.get((a,b),0))
 if not scores:return None
 ranked=sorted(scores.items(),key=lambda t:(-t[1],t[0][1]-t[0][0]))
 best,score=ranked[0]
 if score<max(2, min(4, len(grams)//3)):return None
 rival=next((v for (a,b),v in ranked[1:] if b<best[0] or a>best[1]),0)
 if rival and score<rival*1.4:return None
 return best

class Document:
 def __init__(self,p):
  self.path=pathlib.Path(p); self.xml=None;self.heading_levels=[]
  if self.path.suffix.lower()=='.docx':
   self.sources={}; self.part_names=[]; self.part_kinds=[]; self.paras=[]; self.nodes=[]; self.parts=[]; self.structural=False
   with zipfile.ZipFile(p) as z:
    styles=heading_styles(z)
    names=['word/document.xml']+[n for n in z.namelist() if re.fullmatch(r'word/(?:footnotes|endnotes|header[^/]*|footer[^/]*)\.xml',n)]
    for name in names:
     raw=z.read(name); root=ET.fromstring(raw); namespaces=dict((prefix,uri) for _,(prefix,uri) in ET.iterparse(io.BytesIO(raw),events=('start-ns',)))
     self.sources[name]=(raw,root,namespaces); parents={c:e for e in root.iter() for c in e}
     for para in root.iter(NS+'p'):
      ancestors=[]; x=para
      while x in parents:x=parents[x];ancestors.append(x)
      if any(x.get(NS+'type') in ('separator','continuationSeparator','continuationNotice') for x in ancestors):continue
      table=any(x.tag==NS+'tbl' for x in ancestors)
      level=paragraph_heading(para,styles) if name=='word/document.xml' and not table else None
      kind='footnote' if 'footnotes' in name else 'endnote' if 'endnotes' in name else 'header' if '/header' in name else 'footer' if '/footer' in name else 'table' if table else 'heading' if level is not None else 'body'
      nodes=own_text_nodes(para); self.paras.append(para);self.nodes.append(nodes);self.parts.append(''.join(t.text or '' for t in nodes));self.part_names.append(name);self.part_kinds.append(kind);self.heading_levels.append(level)
   self.xml,self.root,self.namespaces=self.sources['word/document.xml']
  else: self.parts=self.path.read_text(encoding='utf-8-sig').split('\n')

 def text(self): return '\n'.join(self.parts)
 def starts(self):
  starts=getattr(self,'_starts',None)
  if starts is None:
   starts=[]; pos=0
   for part in self.parts:starts.append(pos); pos+=len(part)+1
   self._starts=starts
  return starts
 def slice_text(self,a,b):
  starts=self.starts(); i=bisect.bisect_right(starts,a)-1
  if i>=0 and 0<=a<=b<=starts[i]+len(self.parts[i]):
   return self.parts[i][a-starts[i]:b-starts[i]]
  return self.text()[a:b]
 def replace(self,a,b,value):
  starts=self.starts()
  i=bisect.bisect_right(starts,a)-1
  if i>=0:
   pos=starts[i]; p=self.parts[i]
   end=pos+len(p)
   if pos<=a<=b<=end:
    x,y=a-pos,b-pos
    if self.xml is not None:
     offset=0; inserted=False; consumed=0
     for node in self.nodes[i]:
      t=node.text or ''; e=offset+len(t)
      if (offset<y and e>x) or (x==y and offset<=x<=e and not inserted):
       start=max(0,x-offset); stop=min(len(t),y-offset); take=len(value)-consumed if e>=y else min(len(value)-consumed,max(0,stop-start)); node.text=t[:start]+value[consumed:consumed+take]+t[stop:]; consumed+=take; inserted=True; node.set('{http://www.w3.org/XML/1998/namespace}space','preserve')
      offset=e
     if not inserted:
      r=ET.SubElement(self.paras[i],NS+"r"); t=ET.SubElement(r,NS+"t"); t.text=value; self.nodes[i].append(t); self.structural=True
    self.parts[i]=p[:x]+value+p[y:]
    delta=len(value)-(b-a)
    if delta:
     for j in range(i+1,len(starts)):starts[j]+=delta
    return
  raise ValueError(tr('Замена через границу абзаца не поддерживается'))
 def edit(self,a,b,value):
  if '\n' not in value and '\n' not in self.text()[a:b]: self.replace(a,b,value); return
  self._starts=None
  if self.xml is None:
   self.parts=(self.text()[:a]+value+self.text()[b:]).split('\n'); return
  # Structural edits are limited to truly adjacent paragraphs in the same
  # XML container, and are assembled off-document before a commit.
  starts=self.starts();i=bisect.bisect_right(starts,a)-1;j=bisect.bisect_right(starts,b)-1
  if not 0<=i<=j<len(self.parts) or not 0<=a<=b<=starts[-1]+len(self.parts[-1]):raise ValueError('Invalid document offsets')
  if len(set(self.part_names[i:j+1]))!=1:raise ValueError(tr('Нельзя объединять разные части документа'))
  source=self.sources[self.part_names[i]][1]
  parents={child:parent for parent in source.iter() for child in parent};parent=parents[self.paras[i]]
  group=self.paras[i:j+1]
  if any(parents[x] is not parent for x in group):raise ValueError(tr('Нельзя объединять абзацы из разных таблиц или разделов'))
  at=list(parent).index(group[0])
  if list(parent)[at:at+len(group)]!=group:raise ValueError(tr('Нельзя объединять абзацы из разных таблиц или разделов'))
  # Complex fields, tracked changes, nested paragraphs, and section breaks
  # cannot safely be split by their plain-text projection alone.
  protected={NS+x for x in ('sectPr','fldChar','fldSimple','instrText','ins','del','moveFrom','moveTo','sdt','customXml','altChunk','pPrChange','rPrChange')}
  if any(el.tag in protected or el.tag==NS+'p' and el is not para for para in group for el in para.iter()):
   raise ValueError(tr('Разрыв или объединение сложного абзаца не поддерживается'))
  mapped=pdf_edit_marks(group,self.parts[i:j+1],a-starts[i],b-starts[i],value)
  x,y=a-starts[i],b-starts[j]
  before,rest=split_inline(editable_inline(group[0]),x)
  if i==j:
   if x==y:removed=[];after=rest
   else:removed,after=split_inline(rest,y-x)
  else:
   removed2,after=split_inline(editable_inline(group[-1]),y,False if y==0 else None)
   removed=rest+[el for para in group[1:-1] for el in editable_inline(para)]+removed2
   # At an end/start boundary retain every trailing/leading zero-width
   # marker (including a footnote reference in a textless paragraph).
   if x==len(self.parts[i]) and rest:before.extend(rest);removed=removed[len(rest):]
  if not deletable_inline(removed):raise ValueError(tr('Изменение удалило бы скрытый элемент Word. Разделите правку на несколько небольших изменений.'))
  bookmark_ids=[int(el.get(NS+'id')) for _,r,_ in self.sources.values() for el in r.iter(NS+'bookmarkStart') if (el.get(NS+'id') or '').isdigit()]
  bookmark_id=max(bookmark_ids,default=0)
  def next_id():
   nonlocal bookmark_id
   bookmark_id+=1;return bookmark_id
  # Inherit the format at the edit location rather than flattening the
  # entire paragraph to its first run.
  runs=[r for el in before for r in el.iter(NS+'r') if inline_len(r)]
  if not runs:runs=[r for el in after for r in el.iter(NS+'r') if inline_len(r)]
  rp=runs[-1].find(NS+'rPr') if runs else group[0].find('.//'+NS+'rPr')
  inserts=value.split('\n')
  prefix=self.parts[i][:x];suffix=self.parts[j][y:]
  vals=(prefix+value+suffix).split('\n');new=[];mapped_offset=0
  kinds=[];levels=[]
  for n,(val,inserted) in enumerate(zip(vals,inserts)):
   last=n==len(vals)-1
   # A surviving last paragraph keeps its own paragraph style. New
   # paragraphs inherit the first paragraph's style.
   use_last=last and n>0 and i!=j
   template=group[-1] if use_last else group[0]
   attrs=dict(template.attrib)
   if n>0 and not use_last:attrs={k:v for k,v in attrs.items() if k.rsplit('}',1)[-1] not in ('paraId','textId')}
   para=ET.Element(NS+'p',attrs);prop=template.find(NS+'pPr')
   if prop is not None:para.append(copy.deepcopy(prop))
   content=(before if n==0 else [])+([new_text_run(inserted,rp)] if inserted else [])+(after if last else [])
   marks=([(0,pdf_mark_page(mapped,mapped_offset))]+[(m-mapped_offset,page) for m,page in mapped if mapped_offset<m<=mapped_offset+len(val)]) if mapped is not None else []
   para.extend(insert_source_marks(content,marks,next_id));mapped_offset+=len(val)+1
   if ''.join(t.text or '' for t in own_text_nodes(para))!=val:raise ValueError('Paragraph edit validation failed')
   new.append(para);kinds.append(self.part_kinds[j if use_last else i]);levels.append(self.heading_levels[j if use_last else i])
  for para in group:parent.remove(para)
  for n,para in enumerate(new):parent.insert(at+n,para)
  self.paras[i:j+1]=new;self.nodes[i:j+1]=[own_text_nodes(x) for x in new];self.parts[i:j+1]=vals;self.part_names[i:j+1]=[self.part_names[i]]*len(vals);self.part_kinds[i:j+1]=kinds;self.heading_levels[i:j+1]=levels;self._starts=None;self.structural=True

 def save(self,p):
  p=pathlib.Path(p)
  if self.xml is None:
   tmp=p.with_name(p.name+'.tmp'); tmp.write_text(self.text(),encoding='utf-8'); tmp.replace(p); return
  # Serialize each changed XML part independently; preserve all other ZIP entries.
  output={}
  from xml.sax.saxutils import quoteattr
  for name,(raw,root,namespaces) in self.sources.items():
   original=ET.fromstring(raw)
   if ET.tostring(original)==ET.tostring(root):continue
   for prefix,uri in namespaces.items():
    try:ET.register_namespace(prefix,uri)
    except ValueError:pass
   xml=ET.tostring(root,encoding='utf-8',xml_declaration=True)
   extra=b''
   for prefix,uri in namespaces.items():
    if prefix and not re.search(rb'xmlns:'+re.escape(prefix.encode())+rb'=',xml):extra+=(' xmlns:'+prefix+'='+quoteattr(uri)).encode()
   if extra:xml=re.sub(rb'(<[^!?][^ >]*)',lambda m:m[0]+extra,xml,count=1)
   output[name]=xml
  tmp=p.with_name(p.name+'.tmp')
  with zipfile.ZipFile(self.path) as src,zipfile.ZipFile(tmp,'w') as dst:
   for info in src.infolist(): dst.writestr(info,output.get(info.filename,src.read(info.filename)))
  tmp.replace(p)
  if p.resolve()==self.path.resolve():
   self.__init__(p)
def main(instance=None):
 root=tk.Tk(className='SpellCheckWithAI'); root.title('SpellCheck with AI 3.1.10'); root.geometry('1150x760'); root.minsize(850,560)
 def callback_error(exc,val,tb):
  import traceback
  try:
   USER.parent.mkdir(parents=True,exist_ok=True)
   with USER.with_name('errors.log').open('a',encoding='utf-8') as f:traceback.print_exception(exc,val,tb,file=f)
  except OSError:pass
  try:stop_autoplay(tr('Пауза: ошибка исправления.'));cancel_check(False)
  except (NameError,tk.TclError):pass
  messagebox.showerror(tr('Ошибка операции'),str(val),parent=root)
 root.report_callback_exception=callback_error
 try: engine=Engine()
 except Exception as e: messagebox.showerror(tr('Ошибка'),localized_error(e)); root.destroy(); return
 doc=None; hits=[]; current=None; ignored=set(); skipped=set(); history=[]; dirty=False; cache=BoundedCache(60000); searchhits=[]; searchindex=-1; search_signature=None; suggestcache=BoundedCache(512); pending=None; rendering=False; manual_changed=False; auto=tk.BooleanVar(value=False); redo_history=[]
 statefile=USER.parent/"sessions.json"
 try: sessions=json.loads(statefile.read_text())
 except Exception: sessions={}
 if not isinstance(sessions,dict):sessions={}
 sessions["ui_language"]=UI_LANGUAGE
 learned=sessions.setdefault("learned",{})
 pool=ReviewExecutor(max_workers=1); update_pool=ReviewExecutor(max_workers=1); check_pool=ReviewExecutor(max_workers=1); local_suggest=threading.local(); suggest_job=None; closing=False; autoplay={"running":False,"timer":None,"processed":0,"button":None,"caption":None}
 def compute_suggestions(w,lang):
  if not hasattr(local_suggest,'engine') or local_suggest.engine.lang!=lang:local_suggest.engine=Engine(readonly=True,lang=lang)
  return local_suggest.engine.suggest(w)
 def request_suggestions(w,widget,valid):
  nonlocal suggest_job
  if closing:return
  def display():
   if not widget.winfo_exists() or not valid():return
   widget.delete(0,'end')
   for v in dict.fromkeys(([learned[lower(w)]] if lower(w) in learned else [])+suggestcache.get(w,[])):widget.insert('end',v)
   if not widget.size():widget.insert('end',tr('Нет рекомендаций') if w in suggestcache else tr('Загрузка…'))
  display()
  if w in suggestcache:return
  lang=LANGUAGE
  if suggest_job is not None:suggest_job.cancel()
  future=pool.submit(compute_suggestions,w,lang);suggest_job=future
  def poll_suggest():
   if closing or not widget.winfo_exists() or not valid() or lang!=LANGUAGE or future.cancelled():return
   if not future.done():root.after(40,poll_suggest);return
   try:suggestcache[w]=future.result()
   except Exception as exc:
    widget.delete(0,'end');widget.insert('end',tr('Ошибка рекомендаций'));status.set(localized_error(exc));return
   display()
  root.after(40,poll_suggest)
 check_task=None;check_incomplete=False
 ai_highlight_index=None; ai_rendered=None; ai_timer=None; ai_last_ms=0.0; ai_index_ms=0.0; ai_palette_dark=False
 report_navigating=False;report_deciding=False;review_busy=False;warning_open=False
 mode=tk.StringVar(value='spell' if sessions.get('check_mode')=='report' else sessions.get('check_mode','spell')); report=None; ocr_types={}; scope=tk.BooleanVar(value=False); occurrence=tk.StringVar(); status=tk.StringVar(); word=tk.StringVar(); replacement=tk.StringVar(); query=tk.StringVar(); repl=tk.StringVar(); case=tk.BooleanVar(); whole=tk.BooleanVar(value=True); zoom=tk.IntVar(value=max(50,min(200,int(sessions.get('zoom_percent',100)))));zoom_label=tk.StringVar(value=str(zoom.get())+'%')
 bar=ttk.Frame(root,padding=8); search=ttk.Frame(root,padding=6); 
 pane=ttk.Panedwindow(root,orient='horizontal'); pane.pack(fill='both',expand=True)
 sidebar=ttk.Frame(pane,padding=10); left=tk.Frame(pane,bg='#e2e3e7'); right=ttk.Frame(pane,padding=14); pane.add(sidebar,weight=1); pane.add(left,weight=5); pane.add(right,weight=2)
 sidebar_title=tk.StringVar(value=tr('Проблемные слова')); ttk.Label(sidebar,textvariable=sidebar_title,font=('Arial',12,'bold'),wraplength=180).pack(anchor='w',pady=(0,10))
 chapter_lines=[];chapter_labels=[];chapter_timer=None;chapter_index=-2
 chapterbar=ttk.Frame(left,padding=(8,5));chapterbar.pack(side='top',fill='x',padx=22,pady=(8,0))
 ttk.Label(chapterbar,text=tr('Оглавление')).pack(side='left',padx=(0,8))
 chapter_var=tk.StringVar(value=tr('Нет заголовков'))
 chapter_combo=ttk.Combobox(chapterbar,textvariable=chapter_var,state='disabled',width=12);chapter_combo.pack(side='left',fill='x',expand=True)
 # The original PDF is an optional vertical split; nothing is decoded while hidden.
 centerpane=ttk.Panedwindow(left,orient='vertical');centerpane.pack(fill='both',expand=True)
 editorframe=tk.Frame(centerpane,bg='#e2e3e7');centerpane.add(editorframe,weight=1)
 pdf_panel=ttk.Frame(centerpane,padding=(5,3))
 pdf_bar=ttk.Frame(pdf_panel);pdf_bar.pack(fill='x')
 ttk.Label(pdf_bar,text=tr('Оригинал PDF')).pack(side='left',padx=(0,4))
 pdf_page_var=tk.StringVar(value='1');pdf_total_var=tk.StringVar(value='/ —');pdf_scale_var=tk.StringVar(value='100%');pdf_note=tk.StringVar()
 ttk.Button(pdf_bar,text='‹',width=2,command=lambda:pdf_move(-1)).pack(side='left')
 pdf_page_entry=ttk.Entry(pdf_bar,width=5,textvariable=pdf_page_var,justify='center');pdf_page_entry.pack(side='left',padx=2)
 ttk.Label(pdf_bar,textvariable=pdf_total_var).pack(side='left')
 ttk.Button(pdf_bar,text='›',width=2,command=lambda:pdf_move(1)).pack(side='left')
 ttk.Button(pdf_bar,text='−',width=2,command=lambda:pdf_zoom_change(-25)).pack(side='left',padx=(6,0))
 ttk.Button(pdf_bar,textvariable=pdf_scale_var,width=5,command=lambda:pdf_zoom_change(0)).pack(side='left')
 ttk.Button(pdf_bar,text='+',width=2,command=lambda:pdf_zoom_change(25)).pack(side='left')
 ttk.Button(pdf_bar,text=tr('К ошибке'),command=lambda:pdf_follow(pdf_current_offset())).pack(side='left',padx=(5,0))
 ttk.Button(pdf_bar,text='×',width=2,command=lambda:pdf_close()).pack(side='right')
 ttk.Label(pdf_panel,textvariable=pdf_note,wraplength=700).pack(fill='x',anchor='w')
 pdf_frame=ttk.Frame(pdf_panel);pdf_frame.pack(fill='both',expand=True)
 pdf_canvas=tk.Canvas(pdf_frame,highlightthickness=0,bg='#b8b8bc',takefocus=0)
 pdf_scroll=ttk.Scrollbar(pdf_frame,orient='vertical',command=pdf_canvas.yview);pdf_scroll.pack(side='right',fill='y')
 pdf_hscroll=ttk.Scrollbar(pdf_frame,orient='horizontal',command=pdf_canvas.xview);pdf_hscroll.pack(side='bottom',fill='x')
 pdf_canvas.configure(yscrollcommand=pdf_scroll.set,xscrollcommand=pdf_hscroll.set);pdf_canvas.pack(fill='both',expand=True)
 pdf_links=sessions.setdefault('pdf_links',{})
 if not isinstance(pdf_links,dict):pdf_links={};sessions['pdf_links']=pdf_links
 pdf_state={'path':None,'total':0,'page':1,'zoom':100,'generation':0,'render_key':None,'desired':None,'timer':None,'image':None,'lookup':None,'index':None,'lookup_timer':None,'cancel':threading.Event(),'target':None}
 pdf_render_pool=ReviewExecutor(max_workers=1);pdf_search_pool=ReviewExecutor(max_workers=1)
 pdf_cache=collections.OrderedDict();pdf_render_future=None;pdf_lookup_future=None
 def pdf_visible():return str(pdf_panel) in centerpane.panes()
 def pdf_book_key():return str(doc.path.resolve()) if doc else ''
 def pdf_current_offset():
  if not doc:return None
  if mode.get()=='report' and report and report.get('rows'):
   i=report_active_index()
   if i is None:return None
   from report_import import display_anchor
   c=display_anchor(doc,report['rows'][i],report['decisions'])
   return c[0] if c else None
  if current:return current[0]
  try:return offset_at(view.index('insert'))
  except Exception:return None
 def pdf_set_picture(result,key):
  import base64
  data,w,h=result
  if pdf_state['desired']!=key or not pdf_visible():return
  img=tk.PhotoImage(master=root,data=base64.b64encode(data).decode('ascii'))
  pdf_state['image']=img;pdf_state['render_key']=key
  pdf_canvas.delete('all')
  # Page centered in the viewport at fit-width or smaller zoom.
  x=max(0,(pdf_canvas.winfo_width()-w)//2)
  pdf_canvas.create_image(x+5,5,image=img,anchor='nw')
  pdf_canvas.configure(scrollregion=(0,0,max(w+10,pdf_canvas.winfo_width()),h+10))
  pdf_canvas.yview_moveto(0);pdf_canvas.xview_moveto(0)
 def pdf_render_poll():
  nonlocal pdf_render_future
  if pdf_render_future is not None:
   job,key=pdf_render_future
   if not job.done():root.after(35,pdf_render_poll);return
   pdf_render_future=None
   try:
    data=job.result()
    if key==pdf_state['desired'] and pdf_visible():
     pdf_cache[key[1:]]=data
     while len(pdf_cache)>2 or sum(len(x[0]) for x in pdf_cache.values())>12*1024*1024:pdf_cache.popitem(last=False)
     pdf_set_picture(data,key)
   except Exception as exc:
    if key==pdf_state['desired'] and pdf_visible():pdf_note.set(tr('Не удалось отобразить PDF')+': '+str(exc))
  if pdf_visible() and pdf_state['desired'] and pdf_state['render_key']!=pdf_state['desired']:
   # A newer page was requested while previous rendering was running.
   if 'key' in locals() and key==pdf_state['desired']:return
   pdf_start_render()
 def pdf_start_render():
  nonlocal pdf_render_future
  pdf_state['timer']=None
  key=pdf_state['desired']
  if not pdf_visible() or not key or key==pdf_state['render_key'] or pdf_render_future is not None:return
  if key[1:] in pdf_cache:
   data=pdf_cache[key[1:]];pdf_cache.move_to_end(key[1:]);pdf_set_picture(data,key);return
  _,path,stamp,page,width=key
  pdf_render_future=(pdf_render_pool.submit(pdf_render,path,page,width),key)
  root.after(35,pdf_render_poll)
 def pdf_request_render():
  if not pdf_visible() or not pdf_state['total']:return
  path=pdf_state['path']
  try:stamp=pathlib.Path(path).stat().st_mtime_ns
  except OSError:pdf_note.set(tr('Не удалось открыть PDF'));return
  width=max(150,round((max(160,pdf_canvas.winfo_width()-16))*pdf_state['zoom']/100/16)*16)
  key=(pdf_state['generation'],path,stamp,pdf_state['page'],width)
  if key==pdf_state['desired'] and (pdf_state['render_key']==key or pdf_render_future is not None or pdf_state['timer'] is not None):return
  pdf_state['desired']=key
  if pdf_state['timer'] is not None:root.after_cancel(pdf_state['timer'])
  pdf_state['timer']=root.after(85,pdf_start_render)
 def pdf_goto(page,note=None,manual=False):
  if not pdf_state['total']:return
  if manual:pdf_state['lookup']=None;pdf_state['target']=None
  page=max(1,min(pdf_state['total'],int(page)));pdf_state['page']=page;pdf_page_var.set(str(page))
  if note is not None:pdf_note.set(note)
  elif manual:pdf_note.set(tr('Ручной выбор страницы'))
  pdf_request_render()
 def pdf_move(delta):
  pdf_goto(pdf_state['page']+delta,manual=True)
 def pdf_enter_page(event=None):
  try:pdf_goto(int(pdf_page_var.get()),manual=True)
  except ValueError:pdf_page_var.set(str(pdf_state['page']))
  focus_review();return 'break'
 pdf_page_entry.bind('<Return>',pdf_enter_page);pdf_page_entry.bind('<KP_Enter>',pdf_enter_page)
 def pdf_zoom_change(delta):
  pdf_state['zoom']=max(50,min(250,pdf_state['zoom']+delta)) if delta else 100
  pdf_scale_var.set(str(pdf_state['zoom'])+'%');pdf_request_render()
 def pdf_wheel(event):
  delta=event.delta
  if delta:pdf_canvas.yview_scroll(-int(delta/120) if abs(delta)>=120 else (-1 if delta>0 else 1),'units')
  return 'break'
 pdf_canvas.bind('<MouseWheel>',pdf_wheel)
 pdf_canvas.bind('<Button-4>',lambda e:pdf_canvas.yview_scroll(-1,'units'))
 pdf_canvas.bind('<Button-5>',lambda e:pdf_canvas.yview_scroll(1,'units'))
 pdf_canvas.bind('<Configure>',lambda e:pdf_request_render())
 def pdf_lookup_poll():
  nonlocal pdf_lookup_future
  if pdf_lookup_future is None:return
  future,gen,context=pdf_lookup_future
  if not future.done():root.after(60,pdf_lookup_poll);return
  pdf_lookup_future=None
  try:index,result=future.result()
  except Exception:index,result=[],None
  if gen==pdf_state['generation'] and pdf_visible():
   pdf_state['index']=index
   if context==pdf_state['lookup']:
    pdf_state['lookup']=None
    if result:
     a,b=result;pdf_goto(a,tr('Приблизительное совпадение: стр. {0}',a if a==b else f'{a}–{b}'))
    else:pdf_note.set(tr('Страница не найдена. Выберите её вручную.'))
  if pdf_visible() and pdf_state['lookup'] is not None:pdf_start_lookup()
 def pdf_start_lookup():
  nonlocal pdf_lookup_future
  pdf_state['lookup_timer']=None
  if pdf_lookup_future is not None or not pdf_visible() or pdf_state['lookup'] is None or not pdf_state['total']:return
  context=pdf_state['lookup'];gen=pdf_state['generation'];path=pdf_state['path'];total=pdf_state['total'];index=pdf_state['index'];cancel=pdf_state['cancel']
  def work():
   source=index if index is not None else pdf_text_index(path,total,cancel)
   return source,None if cancel.is_set() else pdf_find(source,context)
  pdf_lookup_future=(pdf_search_pool.submit(work),gen,context);root.after(60,pdf_lookup_poll)
 def pdf_follow(offset):
  if autoplay["running"] or not pdf_visible() or not doc or offset is None:return
  pdf_state['target']=offset
  if not pdf_state['total']:return
  page=source_page(doc,offset)
  if page is not None and 1<=page<=pdf_state['total']:
   pdf_state['lookup']=None;pdf_goto(page,tr('Страница по закладке DOCX'));return
  starts=doc.starts();i=bisect.bisect_right(starts,offset)-1
  if not 0<=i<len(doc.parts):return
  local=max(0,offset-starts[i]);context=doc.parts[i][max(0,local-150):local+150]
  if len(pdf_terms(context))<4:
   pdf_state['lookup']=None;pdf_note.set(tr('Нет точной привязки. Выберите страницу вручную.'));return
  if pdf_state['lookup']==context:return
  pdf_state['lookup']=context;pdf_note.set(tr('Поиск страницы в PDF и локальном OCR-кэше…'))
  if pdf_state['lookup_timer'] is not None:root.after_cancel(pdf_state['lookup_timer'])
  pdf_state['lookup_timer']=root.after(160,pdf_start_lookup)
 def pdf_close():
  pdf_cache.clear()
  if not pdf_visible():return
  pdf_state['cancel'].set();pdf_state['generation']+=1
  for name in ('timer','lookup_timer'):
   if pdf_state[name] is not None:root.after_cancel(pdf_state[name]);pdf_state[name]=None
  pdf_state.update(total=0,path=None,desired=None,render_key=None,image=None,lookup=None,index=None,target=None)
  pdf_canvas.delete('all');centerpane.forget(pdf_panel);pdf_note.set('')
 def pdf_open(path=None):
  stop_autoplay()
  if not doc:messagebox.showinfo(tr('Оригинал PDF'),tr('Сначала откройте книгу'),parent=root);return
  if path is None:path=filedialog.askopenfilename(title=tr('Прикрепить PDF…'),filetypes=[('PDF','*.pdf')],parent=root)
  if not path:return
  path=str(pathlib.Path(path).expanduser().resolve())
  if not pathlib.Path(path).is_file() or pathlib.Path(path).suffix.lower()!='.pdf':
   messagebox.showinfo(tr('Оригинал PDF'),tr('Не удалось открыть PDF'),parent=root);return
  sync()
  target=pdf_current_offset();pdf_close();pdf_state['generation']+=1
  gen=pdf_state['generation'];book=pdf_book_key();pdf_state.update(path=path,page=1,total=0,zoom=100,target=target,cancel=threading.Event(),index=None,lookup=None)
  pdf_page_var.set('1');pdf_total_var.set('/ —');pdf_scale_var.set('100%');pdf_note.set(tr('Открываю PDF…'))
  centerpane.insert(0,pdf_panel,weight=1);root.update_idletasks()
  centerpane.sashpos(0,max(120,int(centerpane.winfo_height()*.5)))
  if target is not None:center_error(target,ai_ix(target) if mode.get()=='report' else ix(target))
  job=pdf_render_pool.submit(pdf_count,path)
  def ready():
   if gen!=pdf_state['generation'] or book!=pdf_book_key() or not pdf_visible():return
   if not job.done():root.after(60,ready);return
   try:total=job.result()
   except Exception as exc:pdf_note.set(tr('Не удалось открыть PDF')+': '+str(exc));return
   if total<1:pdf_note.set(tr('Не удалось открыть PDF'));return
   pdf_state['total']=total;pdf_total_var.set('/ '+str(total));pdf_links[book]=path;schedule_store()
   offset=pdf_state['target'];pdf_note.set(tr('Ручной выбор страницы'))
   pdf_goto(1)
   if offset is not None:pdf_follow(offset)
  root.after(50,ready);focus_review()
 def pdf_show_current():
  if pdf_visible():
   pdf_follow(pdf_current_offset());focus_review();return
  path=pdf_links.get(pdf_book_key())
  pdf_open(path if path and pathlib.Path(path).is_file() else None)
 def pdf_toggle():
  if pdf_visible():pdf_close()
  else:pdf_show_current()

 def on_scroll(a,b):
  scroll.set(a,b);schedule_ai_highlight();schedule_chapter()
 scroll=ttk.Scrollbar(editorframe); scroll.pack(side='right',fill='y'); view=tk.Text(editorframe,exportselection=False,wrap='word',font=('Times New Roman',round(14*zoom.get()/100)),padx=50,pady=40,background='white',yscrollcommand=on_scroll,spacing3=6); view.pack(fill='both',expand=True,padx=22,pady=12); scroll.config(command=view.yview); view.config(state='disabled')
 view.tag_config('ocr',foreground='#b66a00',underline=True); view.tag_config('bad',foreground='#b00020',underline=True); view.tag_config('active',background='#ffdf70'); view.tag_config('found',background='#fff2a0')
 tabs=ttk.Frame(right);tabs.pack(fill='x',pady=(0,8))
 mode_labels={'spell':tr('Орфография'),'ocr':tr('OCR и прочее'),'report':tr('Отчёт ИИ')}
 mode_choice=tk.StringVar(value=mode_labels.get(mode.get(),mode_labels['spell']))
 mode_combo=ttk.Combobox(tabs,textvariable=mode_choice,values=list(mode_labels.values()),state='readonly',width=19);mode_combo.pack(fill='x')
 def choose_mode(key):
  if report_deciding or sync() is False:
   mode_choice.set(mode_labels.get(mode.get(),mode_labels['spell']));return
  stop_autoplay();mode.set(key);switch_mode();focus_review()
 mode_combo.bind('<<ComboboxSelected>>',lambda e:choose_mode(next(k for k,v in mode_labels.items() if v==mode_choice.get())))
 kind=tk.StringVar();ttk.Label(right,textvariable=kind,wraplength=200).pack(anchor='w'); ttk.Label(right,textvariable=word,style='ReviewWord.TLabel',wraplength=230,font=('Arial',13,'bold')).pack(anchor='w'); suggestions=tk.Listbox(right,height=5,exportselection=False); suggestions.pack(fill='x'); ttk.Label(right,text=tr('Свой вариант исправления')).pack(anchor='w'); spell_entry=ttk.Entry(right,textvariable=replacement);spell_entry.pack(fill='x')
 buttons=ttk.Frame(right); buttons.pack(fill='x'); listframe=ttk.Frame(sidebar); listframe.pack(fill='both',expand=True); tree=ttk.Treeview(listframe,columns=('word','count'),show='headings',selectmode='extended'); tree.heading('word',text=tr('Слово')); tree.heading('count',text=tr('Повторы')); tree.column('word',width=125,minwidth=65); tree.column('count',width=55,minwidth=40,stretch=False); ts=ttk.Scrollbar(listframe,orient='vertical',command=tree.yview); ts.pack(side='right',fill='y'); tree.configure(yscrollcommand=ts.set); tree.pack(side='left',fill='both',expand=True)
 sort_by_count=False; navigation="list"
 alphabet={c:i for i,c in enumerate('abcçdeəfgğhxıijkqlmnoöprsştuüvyz')}
 def az_key(w):
  return tuple((alphabet.get(c,1000+ord(c))) for c in lower(w)) if LANGUAGE=='az' else lower(w)
 def reorder():
  rows=tree.get_children()
  def key(w):
   return (-int(tree.set(w,'count')),az_key(w)) if sort_by_count else (az_key(w),)
  for i,w in enumerate(sorted(rows,key=key)):tree.move(w,'',i)
  tree.heading('word',text=tr('Слово') if sort_by_count else tr('Слово ↑'))
  tree.heading('count',text=tr('Повторы ↓') if sort_by_count else tr('Повторы'))
 def toggle_sort():
  nonlocal sort_by_count
  if check_task is not None:return
  sort_by_count=not sort_by_count
  reorder()
 tree.heading('word',command=toggle_sort,text=tr('Слово ↑'))
 tree.heading('count',command=toggle_sort)
 def ix(n): return '1.0 + %dc'%n
 def center_error(a,index=None):
  target=index or ix(a);view.see(target);view.update_idletasks()
  box=view.dlineinfo(target)
  if box:
   delta=box[1]-int(view.winfo_height()*0.40)
   try:view.yview_scroll(delta,"pixels")
   except tk.TclError:
    total=view.count("1.0","end","ypixels")
    if total and total[0]:view.yview_moveto(max(0,view.yview()[0]+delta/total[0]))
 def schedule_chapter():
  nonlocal chapter_timer
  if chapter_timer is None:chapter_timer=root.after_idle(update_chapter)
 def update_chapter():
  nonlocal chapter_index,chapter_timer
  chapter_timer=None
  if not chapter_lines:
   if chapter_index!=-1:chapter_var.set(tr('Нет заголовков'));chapter_index=-1
   return
  line=int(view.index('@0,0').split('.')[0]);i=chapter_at(chapter_lines,line)
  if i!=chapter_index:
   chapter_index=i
   if i<0:chapter_var.set(tr('До первого заголовка'))
   else:chapter_combo.current(i)
 def rebuild_chapters():
  nonlocal chapter_lines,chapter_labels,chapter_index
  items=chapter_items(doc);chapter_lines=[line for line,_,_ in items];chapter_labels=[];seen=set()
  view.tag_remove('chapter_heading','1.0','end')
  view.tag_config('chapter_heading',font=('Times New Roman',max(7,round(14*zoom.get()/100)),'bold'))
  for line,level,title in items:
   base_label='  '*min(level,4)+title;label=base_label;n=2
   while label in seen:label=base_label+' ('+str(n)+')';n+=1
   seen.add(label);chapter_labels.append(label)
   view.tag_add('chapter_heading',f'{line}.0',f'{line}.end')
  chapter_combo.configure(values=chapter_labels,state='readonly' if items else 'disabled')
  chapter_index=-2;update_chapter()
 def edited_heading(a,b=None):
  if not doc or not getattr(doc,'heading_levels',[]):return False
  starts=doc.starts();first=max(0,bisect.bisect_right(starts,a)-1);last=max(first,bisect.bisect_right(starts,a if b is None else b)-1)
  return any(x is not None for x in doc.heading_levels[first:last+1])
 def jump_chapter(event=None):
  i=chapter_combo.current()
  if i<0 or i>=len(chapter_lines):return
  if check_task is None:sync()
  if i>=len(chapter_lines):return
  target=f'{chapter_lines[i]}.0'
  view.yview(target);view.mark_set('insert',target);view.focus_set();schedule_chapter()
 chapter_combo.bind('<<ComboboxSelected>>',jump_chapter)
 def render():
  nonlocal rendering,manual_changed
  manual_changed=False;invalidate_ai()
  rendering=True
  view.config(state='normal'); view.delete('1.0','end')
  for tag in view.tag_names():
   if re.fullmatch(r'para\d+',tag):view.tag_delete(tag)
  view.insert('1.0',doc.text() if doc else ''); view.config(state='normal' if doc else 'disabled'); view.edit_modified(False); rendering=False
  if doc and doc.xml is not None:
   for i,(opts,spans) in enumerate(paragraph_style_groups(doc.paras)):
    tag='para'+str(i);view.tag_config(tag,**opts)
    ranges=[idx for a,b in spans for idx in (f'{a}.0',f'{b}.0')]
    for j in range(0,len(ranges),400):view.tag_add(tag,*ranges[j:j+400])
  rebuild_chapters()
 def active_tag():return 'ocr' if mode.get()=='ocr' else 'bad'
 def switch_mode():
  stop_autoplay();sync();top=view.index('@0,0');report_layout();start_check();view.yview(top);sessions['check_mode']=mode.get();schedule_store()
 def clear_spell_results():
  nonlocal hits,current
  hits=[];current=None;ocr_types.clear()
  for tag in ('bad','ocr','active'):view.tag_remove(tag,'1.0','end')
  tree.delete(*tree.get_children());kind.set('');word.set('');replacement.set('');occurrence.set('');suggestions.delete(0,'end')
 def end_check(task,finished=False):
  nonlocal check_task,check_incomplete
  if check_task is not task:return False
  check_task=None;check_incomplete=not finished
  if task.get('timer') is not None:
   try:root.after_cancel(task['timer'])
   except tk.TclError:pass
  task['timer']=None
  if not finished:task['cancel'].set();task['future'].cancel();clear_spell_results()
  check_panel.pack_forget();list_entry.configure(state='normal')
  view.configure(state='normal' if doc else 'disabled')
  return True
 def cancel_check(show=True):
  if check_task is not None and end_check(check_task):
   if show:status.set(tr('Проверка остановлена. Запустите проверку заново.'))
 def start_check(restore_hit=None,warning=''):
  nonlocal check_task,check_incomplete
  cancel_check(False)
  if not doc or mode.get()=='report':refresh();return
  clear_ai_tags();clear_spell_results()
  text=doc.text();lang=LANGUAGE;active=active_tag()
  task={'book':doc,'text':text,'lang':lang,'active':active,'progress':0,'cancel':threading.Event(),'timer':None}
  check_task=task;check_incomplete=True
  view.configure(state='disabled');list_entry.configure(state='disabled')
  check_progress.set(0);check_caption.set(tr('Проверка текста: {0}%',0))
  check_panel.pack(side='bottom',fill='x',before=pane)
  status.set(tr('Книга открыта. Идёт проверка.'))
  task['future']=check_pool.submit(scan_snapshot,text,lang,active,frozenset(ignored),frozenset(skipped),task['cancel'],lambda n:task.update(progress=n))
  def valid():
   return not closing and check_task is task and doc is task['book'] and LANGUAGE==lang and mode.get()!='report' and active_tag()==active
  def schedule(fn,delay=10):
   if valid():task['timer']=root.after(delay,fn)
  def fail(exc):
   if end_check(task):status.set(tr('Ошибка проверки')+': '+localized_error(exc))
  def poll():
   nonlocal hits,current,check_incomplete
   task['timer']=None
   if not valid():return
   check_progress.set(task['progress']);check_caption.set(tr('Проверка текста: {0}%',task['progress']))
   if not task['future'].done():schedule(poll,60);return
   try:result=task['future'].result()
   except Exception as exc:fail(exc);return
   if result is None:cancel_check();return
   total,ocr,visible,counts,checked_cache=result
   # The editor has remained read-only; reject any stale result instead of painting wrong offsets.
   if doc.text()!=text:cancel_check();return
   index=scan_index(text);needle=lower(list_query.get())
   rows=sorted((k for k in counts if needle in k),key=(lambda k:(-counts[k],az_key(k))) if sort_by_count else az_key)
   tree.heading('word',text=tr('Слово') if sort_by_count else tr('Слово ↑'))
   tree.heading('count',text=tr('Повторы ↓') if sort_by_count else tr('Повторы'))
   def painting():
    for tag,items in visible.items():
     view.tag_remove(tag,'1.0','end')
     for i in range(0,len(items),200):
      ranges=[index(n) for h in items[i:i+200] for n in h[:2]]
      view.tag_add(tag,*ranges);yield
    for i in range(0,len(rows),100):
     for k in rows[i:i+100]:tree.insert('','end',iid=k,values=(k,counts[k]))
     yield
   steps=sum((len(v)+199)//200 for v in visible.values())+(len(rows)+99)//100
   gen=painting();done=0
   def paint():
    nonlocal done,hits,current,check_incomplete
    task['timer']=None
    if not valid():return
    try:
     next(gen);done+=1
     percent=min(99,80+int(19*done/max(1,steps)))
     check_progress.set(percent);check_caption.set(tr('Подсветка ошибок: {0}%',percent));schedule(paint,1)
    except StopIteration:
     if not valid():return
     ocr_types.update(ocr);hits=sorted(visible[active]);cache.update(checked_cache)
     dict_button.configure(state='disabled' if active=='ocr' else 'normal')
     check_progress.set(100);end_check(task,True)
     status.set(tr('Слов: {0} | Подозрительных: {1} | Вхождений: {2}',total,len(counts),len(hits)))
     if warning:status.set(warning+' · '+status.get())
     if restore_hit and restore_hit in hits:
      top=view.yview()[0];select(restore_hit);view.yview_moveto(top)
     schedule_store()
    except Exception as exc:fail(exc)
   schedule(paint,1)
  schedule(poll,30)
 def refresh():
  nonlocal hits,current,check_incomplete
  cancel_check(False);check_incomplete=False
  if mode.get()=='report':
   hits=[];current=None;view.tag_remove('bad','1.0','end');view.tag_remove('ocr','1.0','end');view.tag_remove('active','1.0','end');report_refresh();return
  clear_ai_tags()
  if not doc:
   dict_button.configure(state='disabled' if mode.get()=='ocr' else 'normal');return
  previous=current; hits=[]; current=None; view.tag_remove('bad','1.0','end'); view.tag_remove('ocr','1.0','end'); view.tag_remove('active','1.0','end'); tree.delete(*tree.get_children()); counts=collections.Counter(); total=0
  def known(w):
   k=lower(w)
   if k not in cache:cache[k]=engine.correct(w)
   return cache[k]
  total=len(TOKEN.findall(doc.text()))
  text=doc.text();index=scan_index(text);ocr_types.clear();ocr_types.update({(a,b,w):label for a,b,w,label in ocr_candidates(text)})
  for tag,items in [('bad',scan(text,known)),('ocr',list(ocr_types))]:
   visible=[]
   for a,b,w in items:
    k=lower(w)
    if (('ocr:'+k if tag=='ocr' else k) in ignored) or (a,('ocr:'+w if tag=='ocr' else w)) in skipped:continue
    visible.append((a,b,w))
    if tag==active_tag():hits.append((a,b,w));counts[k]+=1
   ranges=[index(n) for h in visible for n in h[:2]]
   for i in range(0,len(ranges),400):view.tag_add(tag,*ranges[i:i+400])
  hits.sort()
  kind.set(''); dict_button.configure(state='disabled' if mode.get()=='ocr' else 'normal')
  for w,n in sorted(counts.items()):
   if lower(list_query.get()) in w:tree.insert('','end',iid=w,values=(w,n))
  reorder()
  status.set(tr('Слов: {0} | Подозрительных: {1} | Вхождений: {2}',total,len(counts),len(hits))); word.set(''); replacement.set(''); occurrence.set(''); suggestions.delete(0,'end')
 def select(h):
  nonlocal current
  current=h; a,b,w=h; view.tag_remove('active','1.0','end'); view.tag_add('active',ix(a),ix(b)); center_error(a);pdf_follow(a); word.set(w); replacement.set(w); suggestions.delete(0,'end')
  if mode.get()=='ocr':
   kind.set(ocr_types.get(h,tr('Ошибка OCR'))); opts=ocr_suggestions(w)
   for v in opts:suggestions.insert('end',v if v else tr('Удалить символ'))
   if opts:replacement.set(opts[0])
   else:suggestions.insert('end',tr('Нет рекомендаций'))
  else:
   kind.set('');request_suggestions(w,suggestions,lambda:current==h and mode.get()=='spell')
  group=[x for x in hits if lower(x[2])==lower(w)]; occurrence.set(f'{group.index(h)+1} / {len(group)}');
  if tree.exists(lower(w)):
   tree.selection_set(lower(w)); tree.see(lower(w))
 def navigate(delta):
  if current not in hits:return
  group=[h for h in hits if lower(h[2])==lower(current[2])]; select(group[(group.index(current)+delta)%len(group)])
 def pick(event=None):
  nonlocal navigation
  if mode.get()=='report':
   if report_navigating or report_deciding or (event is not None and event.widget is not report_tree):return
   sel=report_tree.selection()
   if sel and report and int(sel[0])!=report['index']:stop_autoplay();report_show(int(sel[0]));focus_review()
   return
  sel=tree.selection()
  if sel:
   h=next((h for h in hits if lower(h[2])==sel[0]),None)
   if h and (not current or lower(current[2])!=sel[0]):navigation="list"; select(h);focus_review()
 def click(e):
  nonlocal navigation
  if view.tag_ranges('sel'):return
  navigation='text'
  n=view.count('1.0',view.index('@%d,%d'%(e.x,e.y)),'chars'); n=n[0] if n else 0
  for h in hits:
   if h[0]<=n<h[1]:select(h);focus_review();break
 def next_hit():
  if hits:select(next((h for h in hits if current and h[0]>current[0]),hits[0]))
 def next_word(delta):
  nonlocal navigation
  if check_task is not None:return
  sync();navigation='text'
  if not hits:return
  pos=current[0] if current in hits else int((view.count('1.0',view.index('@0,0'),'chars') or (0,))[0])
  if delta>0:target=next((h for h in hits if h[0]>pos),hits[0])
  else:target=next((h for h in reversed(hits) if h[0]<pos),hits[-1])
  select(target)
 def update_list(keys):
  counts=collections.Counter(lower(h[2]) for h in hits);inserted=False;needle=lower(list_query.get())
  for key in keys:
   if tree.exists(key):
    if counts[key] and needle in key:tree.item(key,values=(key,counts[key]))
    else:tree.delete(key)
   elif counts[key] and needle in key:tree.insert('','end',iid=key,values=(key,counts[key]));inserted=True
  if keys and (inserted or sort_by_count):reorder()
  status.set(tr('Подозрительных: {0} | Вхождений: {1}',len(counts),len(hits)))
 def shift_skips(a,b,old,new):
  nonlocal skipped
  delta=len(new)-len(old)
  if report:
   from report_import import shift_rows
   shift_rows(report["rows"],a,b,old,new,doc,report["decisions"]);invalidate_ai()
  skipped={(x+delta if x>=b else x,w) for x,w in skipped if x>=b or x+len((w[4:] if w.startswith('ocr:') else w))<=a}
 def position():
  return (view.index('@0,0'),view.index('insert'),current,tree.yview()[0],tuple(tree.selection()))
 def state():
  return (copy.deepcopy(doc),engine.personal.copy(),ignored.copy(),skipped.copy(),position(),(copy.deepcopy(report['decisions']),copy.deepcopy(report['rows'])) if report else None,report['index'] if report else None)
 def restore_position(pos):
  top,cursor,h,scroll,selection=pos
  if h in hits:select(h)
  elif h:
   view.tag_add('active',ix(h[0]),ix(h[1]))
  valid=[k for k in selection if tree.exists(k)]
  if valid:tree.selection_set(valid)
  tree.yview_moveto(scroll)
  view.mark_set('insert',cursor); view.yview(top)
 def snapshot():
  redo_history.clear()
  history.append(state())
  if len(history)>15:history.pop(0)
 def change(all_=False,skip=False,add=False):
  nonlocal dirty,hits,current
  if mode.get()=='report' or check_task is not None:return
  sync()
  if current not in hits:
   selected=tree.selection()
   candidate=next((h for h in hits if selected and lower(h[2])==selected[0]),None)
   if candidate is None:
    status.set(tr('Выберите проблемное слово')); return
   select(candidate)
  a,b,w=current; k=lower(w); keys={k}; order=list(tree.get_children()); successors=order[order.index(k)+1:]+order[:order.index(k)] if k in order else order
  special=mode.get()=='ocr'
  if add and special:
   status.set(tr('OCR: используйте Пропустить или Исправить'));return
  if skip or add:
   snapshot()
   if add:
    keys={k}; engine.add_many(keys); cache.update({key:True for key in keys})
   elif all_:ignored.add('ocr:'+k if special else k)
   else:skipped.add((a,'ocr:'+w if special else w))
   removed=[h for h in hits if (lower(h[2]) in keys if add or all_ else h==current)]
   ranges=[ix(n) for h in removed for n in h[:2]]
   for start,end in zip(ranges[::2],ranges[1::2]):view.tag_remove(active_tag(),start,end)
   gone=set(removed); hits=[h for h in hits if h not in gone]
  else:
   v=replacement.get() if special else replacement.get().strip()
   if (not v and not special) or v==w:return
   if '\n' in v or '\r' in v:status.set(tr('Переносы строк в исправлении не поддерживаются'));return
   targets=[h for h in hits if lower(h[2])==k] if all_ else [current]
   if any('\n' in old for _,_,old in targets):status.set(tr('Исправление через границу абзаца не поддерживается'));return
   snapshot()
   if not special:learned[k]=v
   edits=[(x,y,preserve_case(old,v) if all_ and not special else v) for x,y,old in targets]
   outline_dirty=any(edited_heading(x,y) for x,y,_ in edits)
   for x,y,val in reversed(edits):
    start,end=ix(x),ix(y);original=doc.slice_text(x,y);doc.replace(x,y,val)
    if report:
     from report_import import shift_rows
     shift_rows(report['rows'],x,y,original,val,doc,report['decisions']);invalidate_ai()
    view.delete(start,end);view.insert(start,val);view.tag_remove('bad',ix(x),ix(x+len(val)));view.tag_remove('ocr',ix(x),ix(x+len(val)))
   if view.get('1.0','end-1c')!=doc.text():
    top=view.index('@0,0');render();view.yview(top)
   if outline_dirty:rebuild_chapters()
   hits=remap_hits(hits,edits)
   skipped_new=remap_hits([(x,x+len((t[4:] if t.startswith('ocr:') else t)),t) for x,t in sorted(skipped)],edits)
   skipped.clear(); skipped.update((x,t) for x,y,t in skipped_new)
   if not special:engine.add_many(TOKEN.findall(v),automatic=True); cache.update({lower(t):True for t in TOKEN.findall(v)})
   accepted=set() if special else {lower(t) for t in TOKEN.findall(v)}
   extra=[h for h in hits if lower(h[2]) in accepted]
   for x,y,t in extra:view.tag_remove('bad',ix(x),ix(y))
   keys.update(lower(h[2]) for h in extra)
   hits=[h for h in hits if lower(h[2]) not in accepted]
   view.edit_modified(False); dirty=True
  if special and not (skip or add):refresh()
  update_list(keys); view.tag_remove('active','1.0','end'); current=None
  if hits:
   select(next((h for h in hits if h[0]>=a),hits[0]))
  else:word.set(''); replacement.set(''); occurrence.set(''); suggestions.delete(0,'end')
  schedule_store()
 def undo():
  nonlocal dirty,doc,ignored,skipped
  stop_autoplay()
  sync()
  if not history:return
  if isinstance(history[-1],dict):
   record=history.pop();apply_report_undo(record,False);redo_history.append(record);return
  redo_history.append(state())
  active_path=doc.path; doc,personal,ignored,skipped,pos,rd,ri=history.pop(); doc.path=active_path; 
  if engine.personal!=personal:engine.personal=personal; engine.persist(); cache.clear()
  if report and rd is not None:report['decisions'],report['rows']=rd;report['index']=ri
  dirty=True; render(); refresh(); restore_position(pos)
 def redo():
  nonlocal dirty,doc,ignored,skipped
  stop_autoplay()
  sync()
  if not redo_history:return
  if isinstance(redo_history[-1],dict):
   record=redo_history.pop();apply_report_undo(record,True);history.append(record);return
  history.append(state())
  active_path=doc.path; doc,personal,ignored,skipped,pos,rd,ri=redo_history.pop(); doc.path=active_path; 
  if engine.personal!=personal:engine.personal=personal; engine.persist(); cache.clear()
  if report and rd is not None:report['decisions'],report['rows']=rd;report['index']=ri
  dirty=True; render(); refresh(); restore_position(pos)
 def manual(event=None):
  nonlocal pending,manual_changed
  if not view.edit_modified():return
  view.edit_modified(False)
  if rendering or not doc:return
  stop_autoplay();manual_changed=True
  if pending:root.after_cancel(pending)
  if auto.get() or mode.get()=='report':pending=root.after(800,sync)
  else:status.set(tr('Текст изменён — проверка при сохранении или по команде'))
 def sync():
  nonlocal pending,dirty,manual_changed
  cancel_check()
  if pending:root.after_cancel(pending); pending=None
  if not doc or (not manual_changed and not view.edit_modified()):return
  manual_changed=False;view.edit_modified(False)
  old=doc.text(); new=view.get('1.0','end-1c')
  if old==new:return
  pos=position(); old_dirty=dirty; backup=None
  try:
   a=0
   while a<min(len(old),len(new)) and old[a]==new[a]:a+=1
   z=0
   while z<min(len(old)-a,len(new)-a) and old[-1-z]==new[-1-z]:z+=1
   b=len(old)-z; val=new[a:len(new)-z];outline_dirty=edited_heading(a,b) or old.count('\n')!=new.count('\n')
   snapshot();backup=history[-1]
   if old.count('\n')==new.count('\n') and '\n' in old[a:b]:
    before=old.split('\n');after=new.split('\n');offset=0;edits=[]
    for x,y in zip(before,after):
     if x!=y:
      for tag,i,j,k,l in difflib.SequenceMatcher(None,x,y,autojunk=False).get_opcodes():
       if tag!='equal':edits.append((offset+i,offset+j,y[k:l]))
     offset+=len(x)+1
    for x,y,v in reversed(edits):doc.replace(x,y,v);shift_skips(x,y,old[x:y],v)
    dirty=True;refresh()
   else:
    doc.edit(a,b,val); shift_skips(a,b,old[a:b],val); dirty=True
    incremental(a,b,val,old,new)
   if outline_dirty:rebuild_chapters()
   return True
  except Exception as e:
   if backup is not None:
    doc.parts=backup[0].parts;doc.__dict__.update(backup[0].__dict__);skipped.clear();skipped.update(backup[3]);history.pop()
    if report and backup[5] is not None:report['decisions'],report['rows']=backup[5]
   dirty=old_dirty;render();refresh();restore_position(pos);messagebox.showerror(tr('Редактирование'),localized_error(e));return False
 def incremental(a,b,val,old,new):
  nonlocal hits,current
  if mode.get()=='report':
   if report:
    if report_active_index() is not None:report_show(report['index'],False,False)
    else:report_empty()
   return
  if check_incomplete or mode.get()=='ocr':refresh();return
  delta=len(val)-(b-a); lo=old.rfind('\n',0,a)+1; hi=old.find('\n',b); hi=len(old) if hi<0 else hi
  end=hi+delta; removed=[h for h in hits if lo<=h[0]<hi]; keys={lower(h[2]) for h in removed}
  hits=[(x+delta,y+delta,w) if x>=hi else (x,y,w) for x,y,w in hits if not lo<=x<hi]
  view.tag_remove('bad',ix(lo),ix(end)); view.tag_remove('active','1.0','end'); current=None
  def known(w):
   k=lower(w)
   if k not in cache:cache[k]=engine.correct(w)
   return cache[k]
  for x,y,w in scan(new[lo:end],known):
   x+=lo;y+=lo;k=lower(w)
   if k in ignored or (x,w) in skipped:continue
   hits.append((x,y,w));keys.add(k);view.tag_add('bad',ix(x),ix(y))
  hits.sort(); update_list(keys)
 def clipboard_action(action,widget=None):
  widget=widget if widget is not None else root.focus_get()
  if not isinstance(widget,(tk.Text,tk.Entry,ttk.Entry)):return
  text=isinstance(widget,tk.Text)
  if widget is view and action in ('Cut','Paste'):cancel_check()
  try:
   if action=='SelectAll':
    if text:widget.tag_add('sel','1.0','end-1c')
    else:widget.selection_range(0,'end')
   elif action in ('Copy','Cut'):
    a,b=('sel.first','sel.last') if text else (widget.index('sel.first'),widget.index('sel.last'))
    value=widget.get(a,b) if text else widget.get()[a:b]
    widget.clipboard_clear();widget.clipboard_append(value)
    if action=='Cut':widget.delete(a,b)
   elif action=='Paste':
    value=widget.clipboard_get()
    try:
     if text:
      a=widget.index('sel.first');widget.delete('sel.first','sel.last');widget.mark_set('insert',a)
     elif widget.selection_present():
      a=widget.index('sel.first');widget.delete(a,widget.index('sel.last'));widget.icursor(a)
    except tk.TclError:pass
    widget.insert('insert',value)
  except tk.TclError:pass
 def context(e):
  e.widget.focus_set(); m=tk.Menu(root,tearoff=False)
  for label,action in [(tr('Копировать'),'Copy'),(tr('Вырезать'),'Cut'),(tr('Вставить'),'Paste'),(tr('Выделить всё'),'SelectAll')]:m.add_command(label=label,command=lambda a=action:clipboard_action(a))
  m.tk_popup(e.x_root,e.y_root)
 def theme_apply(theme_name):
  nonlocal ai_palette_dark
  sessions['theme']=theme_name
  dark=theme_name=='dark'
  if theme_name=='system':
   import subprocess
   try:dark=subprocess.run(['defaults','read','-g','AppleInterfaceStyle'],capture_output=True,text=True).stdout.strip()=='Dark'
   except OSError:pass
  bg='#29292d' if dark else '#ececef'; fg='#eeeeef' if dark else '#222222'; paper='#343438' if dark else 'white'
  style=ttk.Style(root); style.theme_use('aqua' if not dark and 'aqua' in style.theme_names() else 'clam'); style.configure('.',background=bg,foreground=fg,fieldbackground=paper); style.configure('Treeview',background=paper,fieldbackground=paper,foreground=fg,rowheight=23); style.map('Treeview',background=[('selected','#365d91')],foreground=[('selected','white')]); style.configure('TButton',padding=5); style.configure('ReviewWord.TLabel',foreground='#ff9b9b' if dark else '#a52036'); info_label.configure(bg=paper,fg=fg,insertbackground=fg); style.configure('TEntry',insertcolor=fg); root.configure(bg=bg); left.configure(bg=bg);editorframe.configure(bg=bg);pdf_canvas.configure(bg='#232326' if dark else '#b8b8bc'); view.configure(bg=paper,fg=fg,insertbackground=fg,selectbackground='#567ca9'); suggestions.configure(bg=paper,fg=fg,selectbackground='#365d91'); view.tag_config('bad',foreground='#ff8585' if dark else '#b00020',underline=True); view.tag_config('active',background='#765d36' if dark else '#ffdf70'); ai_palette_dark=dark;configure_ai_tags();
  if mode.get()=='report' and report:
   i=report_active_index()
   if i is not None:report_current_tag(report['rows'][i],False)
   else:view.tag_remove('ai_current','1.0','end');paint_ai()
  store()
 batch_commands={}
 def batch():
  stop_autoplay()
  import threading,queue
  batch_lang=LANGUAGE
  sync()
  win=tk.Toplevel(root); win.title(tr('Пакетная проверка — ')+LANG_NAMES[batch_lang]); win.geometry('1100x700'); docs=[]; groups={}; q=queue.Queue(); changed=set(); ignored_batch=set(); busy=False; sortcol='n'; reverse=True; batch_history=[]; batch_redo=[]
  msg=tk.StringVar(value=tr('Добавьте книги')); value=tk.StringVar(); selected=[]; current_key=None
  top=ttk.Frame(win,padding=10);top.pack(fill='x');ttk.Label(top,textvariable=msg).pack(side='left')
  split=ttk.Panedwindow(win,orient='horizontal');split.pack(fill='both',expand=True,padx=10,pady=5)
  lf=ttk.Frame(split);rf=ttk.Frame(split,padding=10);split.add(lf,weight=2);split.add(rf,weight=3)
  table=ttk.Treeview(lf,columns=('w','books','n'),show='headings',selectmode='browse'); sb=ttk.Scrollbar(lf,command=table.yview);sb.pack(side='right',fill='y');table.configure(yscrollcommand=sb.set);table.pack(fill='both',expand=True)
  for col,label,width in [('w',tr('Слово'),170),('books',tr('Книг'),65),('n',tr('Повторы'),80)]:table.heading(col,text=label,command=lambda c=col:sort(c));table.column(col,width=width,anchor='w' if col=='w' else 'e')
  ttk.Label(rf,text=tr('Загруженные книги (выберите нужные)'),font=('Arial',13,'bold')).pack(anchor='w'); detail=tk.Listbox(rf,height=6,selectmode='extended',exportselection=False);detail.pack(fill='x')
  ttk.Label(rf,text=tr('Контекст выбранного слова')).pack(anchor='w',pady=(8,0)); preview=tk.Text(rf,height=8,wrap='word');preview.pack(fill='both',expand=True);preview.tag_config('hit',background='#ffdf70',foreground='black');preview.configure(state='disabled')
  ttk.Label(rf,text=tr('Варианты исправления')).pack(anchor='w'); variants=tk.Listbox(rf,height=4,exportselection=False);variants.pack(fill='x');ttk.Label(rf,text=tr('Свой вариант исправления')).pack(anchor='w');entry=ttk.Entry(rf,textvariable=value);entry.pack(fill='x');install_keys(entry)
  def sort(c):
   nonlocal sortcol,reverse
   reverse=not reverse if c==sortcol else c!='w';sortcol=c;populate(current_key)
  def populate(keep=None):
   table.delete(*table.get_children()); rows=[(k,len({h[0] for h in hs}),len(hs)) for k,hs in groups.items() if hs and k not in ignored_batch]
   idx={'w':0,'books':1,'n':2}[sortcol]
   for row in sorted(rows,key=lambda r:az_key(r[0]) if idx==0 else r[idx],reverse=reverse):table.insert('','end',iid=row[0],values=row)
   if keep and table.exists(keep):table.selection_set(keep);table.see(keep)
   elif table.get_children():table.selection_set(table.get_children()[0])
   else:value.set(''); variants.delete(0,'end'); detail.delete(0,'end')
   msg.set(tr('Книг: {0} | Слов: {1} | Изменено: {2}',len(docs),len(rows),len(changed)))
  batch_cancel=threading.Event()
  win.bind('<Destroy>',lambda e:batch_cancel.set() if e.widget==win else None,add='+')
  def worker(paths):
   try:
    local=Engine(readonly=True,lang=batch_lang);loaded=[];result={};memo=BoundedCache(60000)
    for x in paths:
     if batch_cancel.is_set():return
     loaded.append(Document(x))
    for i,d in enumerate(loaded):
     for m in TOKEN.finditer(d.text()):
      if batch_cancel.is_set():return
      w=m.group();k=lower_for(w,batch_lang)
      if len(w)<2:continue
      if k not in memo:memo[k]=local.correct(w)
      if not memo[k]:result.setdefault(k,[]).append((i,m.start(),m.end(),w))
    q.put((loaded,result,None))
   except Exception as e:q.put(([],{},localized_error(e)))
  def poll():
   nonlocal busy
   if not win.winfo_exists():return
   try:d,g,err=q.get_nowait()
   except queue.Empty:win.after(100,poll);return
   busy=False
   if err:messagebox.showerror(tr('Ошибка'),err,parent=win);return
   batch_history.clear();batch_redo.clear();offset=len(docs);docs.extend(d)
   for k,hs in g.items():
    if not engine.correct(k):groups.setdefault(k,[]).extend((i+offset,a,b,w) for i,a,b,w in hs)
   populate()
  def load(folder=False):
   nonlocal busy
   if busy:return
   if folder:
    f=filedialog.askdirectory(parent=win);paths=[str(p) for p in pathlib.Path(f).iterdir() if p.suffix.lower() in ('.docx','.txt') and not p.name.startswith('~$')] if f else []
   else:paths=filedialog.askopenfilenames(parent=win,filetypes=[(tr('Документы'),('*.docx','*.txt'))])
   existing={d.path.resolve() for d in docs};paths=[p for p in paths if pathlib.Path(p).resolve() not in existing]
   if paths:busy=True;msg.set(tr('Загрузка…'));threading.Thread(target=worker,args=(paths,),daemon=True).start();poll()
  def show_context(e=None):
   preview.configure(state='normal');preview.delete('1.0','end')
   if current_key:
    ids=set(detail.curselection()); texts={i:docs[i].text() for i in ids}
    for i,a,b,w in groups.get(current_key,[]):
     if i not in ids:continue
     t=texts[i];preview.insert('end',docs[i].path.name+' — '+t[max(0,a-55):a]);preview.insert('end',w,'hit');preview.insert('end',t[b:b+55]+'\n\n')
   preview.configure(state='disabled')
  def pick_batch(e=None):
   nonlocal current_key
   if not table.selection():return
   k=table.selection()[0];current_key=k;hs=groups[k];value.set(hs[0][3]);detail.delete(0,'end');variants.delete(0,'end')
   counts=collections.Counter(h[0] for h in hs)
   for i,d in enumerate(docs):
    detail.insert('end',f'{d.path.name} ({counts[i]})')
    if counts[i]:detail.selection_set(i)
   request_suggestions(hs[0][3],variants,lambda:current_key==k and bool(table.selection()) and table.selection()[0]==k)
   show_context()
  def action(mode):
   if busy or not current_key or not groups.get(current_key):return
   k=current_key;order=list(table.get_children()); successors=order[order.index(k)+1:]+order[:order.index(k)] if k in order else order;ids=set(detail.curselection());targets=[h for h in groups.get(k,[]) if h[0] in ids];v=value.get().strip()
   if mode=='replace':
    targets=[h for h in targets if h[3]!=preserve_case(h[3],v)]
    if not v or not targets:return
    if '\n' in v: return
    batch_snapshot()
    by_doc=collections.defaultdict(list)
    for i,a,b,w in targets:by_doc[i].append((a,b,preserve_case(w,v)))
    for i,edits in by_doc.items():
     for a,b,val in sorted(edits,reverse=True):docs[i].replace(a,b,val)
     changed.add(i)
    for key,hs in list(groups.items()):
     partition=collections.defaultdict(list)
     for j,x,y,t in hs:partition[j].append((x,y,t))
     groups[key]=[(j,x,y,t) for j,items in partition.items() for x,y,t in (remap_hits(items,by_doc[j]) if j in by_doc else items)]
    learned[k]=v;engine.add_many(TOKEN.findall(v),automatic=True);cache.update({lower(t):True for t in TOKEN.findall(v)})
    for key in list(groups):
     if key in engine.keys or key in {lower(t) for t in TOKEN.findall(v)}:groups.pop(key)
   elif mode=='add':batch_snapshot();engine.add(k);cache.clear();groups.pop(k,None)
   else:batch_snapshot();ignored_batch.add(k)
   populate(next((x for x in successors if groups.get(x) and x not in ignored_batch),None));store()
  def batch_state():
   return (copy.deepcopy(docs),copy.deepcopy(groups),set(ignored_batch),engine.personal.copy(),dict(learned))
  def batch_snapshot():
   batch_history.append(batch_state());batch_redo.clear()
   if len(batch_history)>10:batch_history.pop(0)
  def batch_undo(redo=False):
   if busy:return
   source,target=(batch_redo,batch_history) if redo else (batch_history,batch_redo)
   if not source:return
   target.append(batch_state()); ds,gs,ig,personal,lr=source.pop();docs[:]=ds;groups.clear();groups.update(gs);ignored_batch.clear();ignored_batch.update(ig);engine.personal=personal;engine.persist();learned.clear();learned.update(lr);cache.clear();changed.update(range(len(docs)));populate(current_key);store()
  def save_batch(one=False,as_new=False):
   if busy:return
   ids=set(detail.curselection()) if one else set(changed)
   if one and len(ids)!=1:messagebox.showinfo(tr('Сохранение'),tr('Выберите одну книгу'),parent=win);return
   if not ids:return
   for i in sorted(ids):
    d=docs[i];dest=d.path
    if as_new:
     dest=filedialog.asksaveasfilename(parent=win,initialdir=str(d.path.parent),initialfile=d.path.name,defaultextension=d.path.suffix)
     if not dest:continue
     dest=pathlib.Path(dest)
    try:
     if dest==d.path:
      backup=USER.parent/'backups';backup.mkdir(parents=True,exist_ok=True);shutil.copy2(d.path,backup/(hashlib.sha256(str(d.path.resolve()).encode()).hexdigest()+'-'+d.path.name))
     d.save(dest)
     if dest==d.path:changed.discard(i)
    except Exception as e:messagebox.showerror(tr('Ошибка'),str(e),parent=win)
   msg.set(tr('Книг: {0} | Несохранённых: {1}',len(docs),len(changed)))
  batch_commands[win]=(save_batch,batch_undo,load)
  win.bind('<Destroy>',lambda e:batch_commands.pop(win,None) if e.widget==win else None,add='+')
  def remove():
   if busy:return
   ids=set(detail.curselection())
   if not ids:return
   if ids & changed and not messagebox.askyesno(tr('Удалить'),tr('Удалить книги с несохранёнными изменениями?'),parent=win):return
   batch_history.clear();batch_redo.clear();mapping={old:new for new,old in enumerate(i for i in range(len(docs)) if i not in ids)};docs[:]=[d for i,d in enumerate(docs) if i not in ids]
   for k in list(groups):groups[k]=[(mapping[i],a,b,w) for i,a,b,w in groups[k] if i in mapping]
   remaining={mapping[i] for i in changed if i in mapping};changed.clear();changed.update(remaining);detail.delete(0,'end');populate()
  for label,cmd in [(tr('Добавить книги'),load),(tr('Добавить папку'),lambda:load(True)),(tr('Удалить выбранные'),remove)]:ttk.Button(top,text=label,command=cmd).pack(side='right',padx=3)
  for label,mode in [(tr('Исправить в выбранных книгах'),'replace'),(tr('Пропустить слово'),'skip'),(tr('В словарь'),'add')]:ttk.Button(rf,text=label,command=lambda m=mode:action(m)).pack(fill='x',pady=3)
  foot=ttk.Frame(win,padding=8);foot.pack(fill='x');ttk.Button(foot,text=tr('Сохранить выбранную книгу'),command=lambda:save_batch(True)).pack(side='left');ttk.Button(foot,text=tr('Сохранить все книги'),command=save_batch).pack(side='right')
  ttk.Button(foot,text=tr('Сохранить как'),command=lambda:save_batch(True,True)).pack(side='left');ttk.Button(foot,text=tr('Отменить'),command=batch_undo).pack(side='left')
  install_keys(win)
  table.bind('<<TreeviewSelect>>',pick_batch);detail.bind('<<ListboxSelect>>',show_context);variants.bind('<<ListboxSelect>>',lambda e:value.set(variants.get(variants.curselection()[0])) if variants.curselection() else None)
  win.protocol('WM_DELETE_WINDOW',lambda:win.destroy() if not changed or messagebox.askyesno(tr('Закрыть'),tr('Несохранённые изменения будут потеряны. Закрыть?'),parent=win) else None);load()
 store_timer=None
 def schedule_store():
  nonlocal store_timer
  if store_timer is not None:root.after_cancel(store_timer)
  store_timer=root.after(250,store)
 def store(strict=False):
  nonlocal store_timer
  if store_timer is not None:root.after_cancel(store_timer);store_timer=None
  if doc and check_task is None and not dirty and not manual_changed and not view.edit_modified():
   sessions[str(doc.path.resolve())]={'hash':hashlib.sha256(doc.text().encode()).hexdigest(),'ignored':list(ignored),'skipped':list(skipped),'current':current,'scroll':view.yview()[0],'zoom':zoom.get(),'sort':sort_by_count,'report_source':str(report['source']) if report and report.get('source') else '','language':LANGUAGE}
  if report and doc and not dirty and not manual_changed and not view.edit_modified():report_persist()
  sessions['zoom_percent']=zoom.get()
  if pane.winfo_width()>100:sessions['layout']={'left':str(sidebar) in pane.panes(),'right':str(right) in pane.panes(),'sashes':[pane.sashpos(i) for i in range(len(pane.panes())-1)],'width':pane.winfo_width()}
  try:
   statefile.parent.mkdir(parents=True,exist_ok=True)
   pref=USER.with_name('ui-language.txt'); chosen=sessions.get('ui_language',UI_LANGUAGE)
   if chosen in LANG_NAMES:
    if not pref.exists() or pref.read_text(encoding='utf-8').strip()!=chosen:
     temp=pref.with_suffix('.tmp');temp.write_text(chosen,encoding='utf-8');temp.replace(pref)
   tmp=statefile.with_suffix('.tmp'); tmp.write_text(json.dumps(sessions,ensure_ascii=False)); tmp.replace(statefile)
  except OSError:
   if strict:raise
 def restore(refresh_now=True):
  nonlocal sort_by_count
  data=sessions.get(str(doc.path.resolve()),{})
  if data.get('hash')!=hashlib.sha256(doc.text().encode()).hexdigest():
   if refresh_now:refresh()
   return
  ignored.update(data.get('ignored',[])); skipped.update(tuple(x) for x in data.get('skipped',[])); sort_by_count=data.get('sort',False); apply_zoom(sessions.get('zoom_percent',round(data.get('zoom',14)*100/14)),False)
  if refresh_now:refresh()
  h=tuple(data.get('current') or ())
  if refresh_now and h in hits:select(h)
  view.yview_moveto(data.get('scroll',0))
 def recent():
  recentmenu.delete(0,'end')
  for path in reversed([k for k,v in sessions.items() if isinstance(v,dict) and 'hash' in v]):recentmenu.add_command(label=pathlib.Path(path).name,command=lambda p=path:openfile(p))
 def openfile(path=None):
  nonlocal doc,dirty,report
  if report_deciding:return
  stop_autoplay()
  if batch_commands:return messagebox.showinfo(tr('Язык'),tr('Закройте пакетную проверку перед открытием другой книги.'))
  sync()
  if not confirm_close():return
  store()
  p=path or filedialog.askopenfilename(filetypes=[(tr('Документы'),('*.docx','*.txt')),(tr('Все'),'*')]);
  if not p:return
  try:
   candidate=Document(p);pdf_close();doc=candidate; report=None; mode.set('spell');report_layout(); dirty=False; history.clear(); redo_history.clear(); ignored.clear(); skipped.clear(); root.title('SpellCheck with AI — '+doc.path.name); render()
   target=sessions.get(str(doc.path.resolve()),{}).get('language') or detect_language(doc.text()) or LANGUAGE
   lang_warning=''
   if target!=LANGUAGE:
    try:switch_language(target,False)
    except Exception as exc:lang_warning=str(exc)
   # A saved report is reopened only for the same book and existing Excel source.
   source=sessions.get(str(doc.path.resolve()),{}).get('report_source')
   restore(False)
   saved=sessions.get(str(doc.path.resolve()),{})
   resume=tuple(saved.get('current') or ()) if saved.get('hash')==hashlib.sha256(doc.text().encode()).hexdigest() else None
   warning=lang_warning+tr('; используется ')+LANG_NAMES[LANGUAGE] if lang_warning else ''
   if source and pathlib.Path(source).is_file():
    if not ai_report(source,quiet=True):start_check(resume,warning)
    elif warning:status.set(warning)
   else:start_check(resume,warning)
  except Exception as e:messagebox.showerror(tr('Ошибка'),localized_error(e))
 def save(as_new=False,strict=False):
  nonlocal dirty
  if sync() is False:return False
  if not doc:return False
  p=doc.path
  if as_new:
   p=filedialog.asksaveasfilename(initialfile=doc.path.name,initialdir=str(doc.path.parent),defaultextension=doc.path.suffix,filetypes=[(tr('Документ'),'*'+doc.path.suffix)])
   if not p:return False
  try:
   old_pdf=pdf_links.get(pdf_book_key());doc.save(p); doc.path=pathlib.Path(p); dirty=False
   if as_new and old_pdf:pdf_links[pdf_book_key()]=old_pdf
   if report and as_new:report['progress']=report_progress_path(doc.path,report['source'],report.get('source_hash'))
   root.title('SpellCheck with AI — '+doc.path.name); status.set(tr('Документ сохранён: ')+doc.path.name); store(strict=strict); return True
  except Exception as e:messagebox.showerror(tr('Ошибка сохранения'),localized_error(e)); return False
 def confirm_close():
  if sync() is False:return False
  if not dirty:return True
  answer=messagebox.askyesnocancel(tr('Сохранить изменения?'), tr('Сохранить изменения в ')+doc.path.name+'?')
  if answer is None:return False
  return save() if answer else True
 def shutdown(restart=False):
  nonlocal closing
  if closing:return
  cancel_check(False);closing=True;stop_autoplay(repaint=False)
  pdf_close();pdf_state['cancel'].set();pdf_cache.clear()
  for executor in (pool,update_pool,check_pool,pdf_render_pool,pdf_search_pool):
   executor.shutdown(wait=False,cancel_futures=True)
  # Stop timers, including pending UI callbacks, before destroying Tcl.
  try:
   for timer in root.tk.call('after','info'):root.after_cancel(timer)
  except tk.TclError:pass
  root.destroy()
  if restart:
   os.execv(sys.executable,[sys.executable,str(pathlib.Path(__file__).resolve())]+([str(doc.path)] if doc else []))
 def close_app(event=None):
  if report_deciding:return 'break'
  stop_autoplay()
  for win in list(batch_commands):
   if win.winfo_exists():
    win.tk.call('eval',win.protocol('WM_DELETE_WINDOW'))
    if win.winfo_exists():return 'break'
  if confirm_close():
   try:store(strict=True)
   except OSError as exc:
    messagebox.showerror(tr('Ошибка сохранения'),localized_error(exc));return 'break'
   shutdown()
  return 'break' 
 def close_doc(event=None):
  nonlocal doc,dirty,report,check_incomplete
  if report_deciding:return 'break'
  stop_autoplay()
  if confirm_close():
   store();pdf_close(); doc=None; report=None;check_incomplete=False;mode.set('spell');report_layout(); dirty=False; history.clear(); redo_history.clear(); ignored.clear(); skipped.clear(); render(); hits.clear(); tree.delete(*tree.get_children()); word.set(''); replacement.set(''); occurrence.set(''); suggestions.delete(0,'end'); status.set(tr('Откройте документ для проверки')); root.title('SpellCheck with AI 3.1.10')
  return 'break'
 def export():
  p=filedialog.asksaveasfilename(initialfile=engine.path.name);
  if p:shutil.copyfile(engine.path,p)
 def imp():
  p=filedialog.askopenfilename();
  if p:
   data=pathlib.Path(p).read_bytes(); s=data.decode('utf-16' if data.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-8-sig'); lines=s.splitlines(); engine.personal.update(x.strip() for x in (lines[4:] if lines and lines[0]=='OOoUserDict1' else lines) if x.strip()); engine.persist(); cache.clear(); refresh()
 def find(advance=True):
  nonlocal searchhits,searchindex,search_signature
  if sync() is False:return False
  view.tag_remove('found','1.0','end')
  if not doc or not query.get():
   searchhits=[];searchindex=-1;search_signature=None;return False
  q=query.get() if regex_mode.get() else re.escape(query.get()); q=r'(?<!\w)(?:'+q+r')(?!\w)' if whole.get() else q
  signature=(id(doc),q,case.get(),regex_mode.get(),doc.text())
  try:searchhits=list(re.finditer(q,signature[-1],0 if case.get() else re.I))
  except re.error as e:
   searchhits=[];searchindex=-1;search_signature=None;messagebox.showerror(tr('Регулярное выражение'),localized_error(e));return False
  if search_signature!=signature:searchindex=-1
  search_signature=signature
  if not searchhits:searchindex=-1
  elif advance or searchindex<0 or searchindex>=len(searchhits):searchindex=(searchindex+1)%len(searchhits)
  for m in searchhits:view.tag_add('found',ix(m.start()),ix(m.end()))
  if searchindex>=0:view.see(ix(searchhits[searchindex].start()))
  status.set(tr('Найдено: {0}',len(searchhits)));return bool(searchhits)
 def replace_search(all_=False):
  nonlocal dirty,searchindex
  if not find(False):return
  targets=searchhits if all_ else [searchhits[searchindex]]
  if any('\n' in m.group() for m in targets):messagebox.showerror(tr('Ошибка'),tr('Замена через границы абзацев не поддерживается'));return
  try:values=[m.expand(repl.get()) if regex_mode.get() else repl.get() for m in targets]
  except re.error as e:messagebox.showerror(tr('Замена'),localized_error(e));return
  if any('\n' in v for v in values):messagebox.showerror(tr('Замена'),tr('Переносы строк не поддерживаются'));return
  if all_ and not messagebox.askyesno(tr('Предпросмотр'),tr('Заменить {0} вхождений?\n',len(targets))+ '\n'.join(f'{m.group()} → {v}' for m,v in list(zip(targets,values))[:8])):return
  snapshot()
  for m,v in reversed(list(zip(targets,values))):
   doc.replace(m.start(),m.end(),v); shift_skips(m.start(),m.end(),m.group(),v)
  dirty=True; render(); refresh(); searchindex=-1
 menu=tk.Menu(root,tearoff=False); root.config(menu=menu)
 menus={}
 def section(name,items):
  if name not in menus:
   menus[name]=tk.Menu(menu,tearoff=False);menu.add_cascade(label=name,menu=menus[name])
  m=menus[name]
  for label,cmd in items:
   accel={tr('Открыть'):'Command+O',tr('Сохранить'):'Command+S',tr('Сохранить как'):'Command+Shift+S',tr('Закрыть'):'Command+W',tr('Отменить'):'Command+Z',tr('Повторить'):'Command+Shift+Z',tr('Копировать'):'Command+C',tr('Вырезать'):'Command+X',tr('Вставить'):'Command+V',tr('Выделить всё'):'Command+A',tr('Найти и заменить'):'Command+F'}.get(label,'')
   m.add_command(label=label,command=lambda f=cmd:None if report_deciding else (stop_autoplay(),f()),accelerator=accel)
 def show_search():
  if not search.winfo_ismapped():search.pack(fill='x',before=pane)
  search_entry.focus_set()
 def hide_search():
  search.pack_forget();view.tag_remove('found','1.0','end')
  if doc and (mode.get()=='report' or current):focus_review()
  else:view.focus_set()
 section(tr('Файл'),[(tr('Открыть'),openfile),(tr('Пакетная проверка'),batch),(tr('Сохранить'),lambda:menu_key('s')),(tr('Сохранить как'),lambda:menu_key('s',True)),(tr('Закрыть'),close_doc)])
 recentmenu=tk.Menu(menu,tearoff=False,postcommand=recent); menus[tr('Файл')].add_cascade(label=tr('Недавние'),menu=recentmenu)
 section(tr('Правка'),[(tr('Отменить'),lambda:menu_key('z')),(tr('Повторить'),lambda:menu_key('z',True)),(tr('Выделить всё'),lambda:menu_key('a')),(tr('Копировать'),lambda:clipboard_action('Copy')),(tr('Вырезать'),lambda:clipboard_action('Cut')),(tr('Вставить'),lambda:clipboard_action('Paste'))])
 section(tr('Правка'),[(tr('Найти и заменить'),show_search)])
 def reset_skips():
  ignored.clear(); skipped.clear(); refresh(); store()
 def manual_check():
  if sync() is not False:start_check()
 section(tr('Проверка'),[(tr('Проверить'),manual_check),(tr('Остановить проверку'),cancel_check),(tr('Сбросить пропущенные'),reset_skips)])
 menus[tr('Проверка')].add_checkbutton(label=tr('Автопроверка'),variable=auto)
 section(tr('Словари'),[(tr('Импорт CUSTOM.DIC'),imp),(tr('Экспорт CUSTOM.DIC'),export)])
 def apply_zoom(value,remember=True):
  percent=max(50,min(200,round(float(value)/5)*5))
  top=view.index('@0,0');zoom.set(percent);zoom_label.set(str(percent)+'%')
  view.configure(font=('Times New Roman',max(7,round(14*percent/100))));view.tag_config('chapter_heading',font=('Times New Roman',max(7,round(14*percent/100)),'bold'))
  view.yview(top);schedule_ai_highlight()
  if remember:schedule_store()
 def scale(delta):apply_zoom(zoom.get()+delta*10)
 def toggle_panel(panel):
  if str(panel) in pane.panes():pane.forget(panel)
  elif panel is sidebar:pane.insert(0,panel,weight=1)
  else:pane.add(panel,weight=2)
 def reading():
  visible=any(str(p) in pane.panes() for p in (sidebar,right))
  for p in (sidebar,right):
   if (str(p) in pane.panes())==visible:toggle_panel(p)
 section(tr('Вид'),[(tr('Прикрепить PDF…'),pdf_open),(tr('Показать / скрыть PDF'),pdf_toggle),(tr('Список слов'),lambda:toggle_panel(sidebar)),(tr('Панель исправления'),lambda:toggle_panel(right)),(tr('Режим чтения'),reading),(tr('Сбросить расположение панелей'),lambda:reset_layout()),(tr('Увеличить'),lambda:scale(1)),(tr('Уменьшить'),lambda:scale(-1))])
 for label,var in [(tr('Найти'),query),(tr('Заменить на'),repl)]:ttk.Label(search,text=label).pack(side='left'); entry=ttk.Entry(search,textvariable=var,width=16); entry.pack(side='left'); search_entry=entry if var is query else search_entry
 regex_mode=tk.BooleanVar(value=False)
 for label,var in [(tr('Регистр'),case),(tr('Целые слова'),whole),('Regex',regex_mode)]:ttk.Checkbutton(search,text=label,variable=var).pack(side='left')
 for label,cmd in [(tr('Далее'),find),(tr('Заменить'),replace_search),(tr('Все'),lambda:replace_search(True))]:ttk.Button(search,text=label,command=cmd).pack(side='left')
 ttk.Button(search,text='×',command=hide_search).pack(side='right')
 root.bind('<Command-f>',lambda e:show_search()); root.bind('<Escape>',lambda e:hide_search())
 nav=ttk.Frame(right); nav.pack(fill='x',before=suggestions,pady=6)
 ttk.Button(nav,text='‹',width=1,command=lambda:(navigate(-1),focus_review())).pack(side='left'); ttk.Button(nav,text='›',width=1,command=lambda:(navigate(1),focus_review())).pack(side='right'); ttk.Label(nav,textvariable=occurrence).pack()
 ttk.Checkbutton(buttons,text=tr('Все вхождения'),variable=scope).pack(anchor='w',pady=8)
 for label,cmd in [(tr('Исправить'),lambda:change(scope.get())),(tr('Пропустить'),lambda:change(scope.get(),True)),(tr('В словарь'),lambda:change(add=True))]:
  btn=ttk.Button(buttons,text=label,command=lambda f=cmd:(f(),focus_review()));btn.pack(fill='x',pady=4)
  if label==tr('В словарь'):dict_button=btn
 ttk.Label(buttons,text=tr('Переход между ошибками')).pack(anchor='w',pady=(8,0))
 wordnav=ttk.Frame(buttons);wordnav.pack(fill='x',pady=(2,0))
 ttk.Button(wordnav,text=tr('‹ Пред.'),width=7,command=lambda:(next_word(-1),focus_review())).pack(side='left',fill='x',expand=True)
 ttk.Button(wordnav,text=tr('След. ›'),width=7,command=lambda:(next_word(1),focus_review())).pack(side='right',fill='x',expand=True)
 bar.pack(fill='x',before=pane)
 toolbar={}
 for label,cmd in [(tr('Открыть'),openfile),(tr('Сохранить'),save),(tr('Проверить'),manual_check),(tr('Найти и заменить'),show_search),('PDF',pdf_toggle)]:
  btn=ttk.Button(bar,text=label,command=cmd);btn.pack(side='left',padx=3);toolbar[label]=btn
 layout_button=ttk.Menubutton(bar,text=tr('Вид'));layout_button.pack(side='right',padx=3)
 layout_menu=tk.Menu(layout_button,tearoff=False);layout_button.configure(menu=layout_menu)
 for label,cmd in [(tr('Список слов'),lambda:toggle_panel(sidebar)),(tr('Панель исправления'),lambda:toggle_panel(right)),(tr('Режим чтения'),reading),(tr('Сбросить расположение панелей'),lambda:reset_layout())]:layout_menu.add_command(label=label,command=cmd)
 def shortcut(fn):
  def run(e):fn(); return 'break'
  return run
 root.bind('<Alt-s>',shortcut(lambda:change(scope.get(),True))); root.bind('<Alt-d>',shortcut(lambda:change(add=True))); root.bind('<Alt-Down>',shortcut(next_hit)); root.bind('<Alt-Up>',shortcut(lambda:select(next((h for h in reversed(hits) if current and h[0]<current[0]),hits[-1])) if hits else None))
 for child in right.winfo_children():
  if isinstance(child,ttk.Entry):child.bind('<Return>',shortcut(lambda:change(scope.get())))
 for panel,key in [(sidebar,'left'),(right,'right')]:
  if not sessions.get('layout',{}).get(key,True):toggle_panel(panel)
 def restore_sashes(reset=False):
  width=pane.winfo_width(); n=len(pane.panes())
  if width<100:return
  visible=pane.panes(); defaults=[]
  if str(sidebar) in visible:defaults.append(int(width*.22))
  if str(right) in visible:defaults.append(int(width*.75))
  layout=sessions.get('layout',{}); old=layout.get('width',width)
  saved=[int(x*width/max(1,old)) for x in layout.get('sashes',[])]
  edges=[0]+saved+[width]
  valid=len(saved)==n-1 and all(b-a>=min(150,width//n) for a,b in zip(edges,edges[1:]))
  positions=saved if valid and not reset else defaults
  for i,pos in enumerate(positions):
   if i<n-1:pane.sashpos(i,pos)
 def reset_layout():
  for panel in (sidebar,right):
   if str(panel) not in pane.panes():toggle_panel(panel)
  root.update_idletasks();restore_sashes(True);store()
 def choose_suggestion():
  if not suggestions.curselection():return
  v=suggestions.get(suggestions.curselection()[0])
  if v in (tr('Нет рекомендаций'),tr('Загрузка…'),tr('Ошибка рекомендаций')):return
  replacement.set('' if v==tr('Удалить символ') else v)
 root.after(350,restore_sashes)
 suggestions.bind('<<ListboxSelect>>',lambda e:choose_suggestion()); tree.bind('<<TreeviewSelect>>',pick); view.bind('<ButtonRelease-1>',click); view.bind('<<Modified>>',manual)
 statusbar=ttk.Frame(root,padding=(8,4));statusbar.pack(side='bottom',fill='x',before=pane); ttk.Button(statusbar,textvariable=zoom_label,width=5,command=lambda:apply_zoom(100)).pack(side='right',padx=(3,0)); ttk.Button(statusbar,text='+',width=2,command=lambda:scale(1)).pack(side='right'); ttk.Scale(statusbar,from_=50,to=200,variable=zoom,length=90,command=apply_zoom).pack(side='right'); ttk.Button(statusbar,text='−',width=2,command=lambda:scale(-1)).pack(side='right'); ttk.Label(statusbar,text=tr('Масштаб')).pack(side='right',padx=(8,4)); ttk.Label(statusbar,textvariable=status).pack(side='left',fill='x',expand=True); root.bind('<Command-o>',lambda e:openfile()); root.bind('<Command-s>',shortcut(save)); root.bind('<Command-z>',lambda e:undo()); root.bind('<Command-Shift-s>',lambda e:save(True)); root.bind('<Command-Shift-S>',lambda e:save(True)); root.bind('<Command-w>',close_doc); root.bind('<Command-q>',close_app); root.protocol('WM_DELETE_WINDOW',close_app)
 check_panel=ttk.Frame(root,padding=(8,4));check_progress=tk.DoubleVar(value=0);check_caption=tk.StringVar()
 ttk.Label(check_panel,textvariable=check_caption).pack(side='left',padx=(0,8))
 ttk.Progressbar(check_panel,variable=check_progress,maximum=100,mode='determinate').pack(side='left',fill='x',expand=True,padx=4)
 ttk.Button(check_panel,text=tr('Остановить проверку'),command=cancel_check).pack(side='right',padx=(8,0))
 try:root.createcommand('tk::mac::Quit',close_app)
 except tk.TclError:pass
 import sys
 def mac_open(*paths):
  if paths:root.after_idle(lambda:openfile(paths[0]))
 try:root.createcommand('::tk::mac::OpenDocument',mac_open)
 except tk.TclError:pass
 if len(sys.argv)>1 and not sys.argv[1].startswith('-'):root.after_idle(lambda:openfile(sys.argv[1]))
 # One early binding tag for every widget, including batch windows.
 def run_key(w,key,shift=False):
  if report_deciding:return 'break'
  stop_autoplay()
  if w is None:w=root
  top=w.winfo_toplevel(); batch_cmd=batch_commands.get(top)
  if key in ('c','v','x','a'):
   clipboard_action({'c':'Copy','v':'Paste','x':'Cut','a':'SelectAll'}[key],w)
  elif key=='s':
   if batch_cmd:batch_cmd[0](shift,shift)
   else:save(shift)
  elif key=='z':
   if batch_cmd:batch_cmd[1](shift)
   elif isinstance(w,(tk.Entry,ttk.Entry)):
    if mode.get()=='report' and w is report_entry and report and report_val.get()==report.get('entry_default'):redo() if shift else undo()
    else:return None
   else:redo() if shift else undo()
  elif key=='o':batch_cmd[2]() if batch_cmd else openfile()
  elif key=='f' and not batch_cmd:show_search()
  elif key=='w':
   if batch_cmd:top.tk.call('eval',top.protocol('WM_DELETE_WINDOW'))
   else:close_doc()
  elif key=='q':close_app()
  else:return None
  return 'break'
 def menu_key(key,shift=False):return run_key(root.focus_get(),key,shift)
 aliases={'с':'c','м':'v','ч':'x','ф':'a','я':'z','ы':'s','щ':'o','а':'f','ц':'w','й':'q','cyrillic_es':'c','cyrillic_em':'v','cyrillic_che':'x','cyrillic_ef':'a','cyrillic_ya':'z','cyrillic_yeru':'s','cyrillic_shcha':'o','cyrillic_a':'f','cyrillic_tse':'w','cyrillic_shorti':'q'}
 def dispatch_key(e,forced=None):
  key=forced or e.keysym.lower();key=aliases.get(key,key)
  if key not in 'cvxaszofwq' or len(key)!=1:
   key=aliases.get(e.char.lower(),e.char.lower()) if e.char else ''
  return run_key(e.widget,key,bool(e.state & 1))
 def generic_key(e):
  aqua=root.tk.call('tk','windowingsystem')=='aqua'
  mask=8 if aqua else 4
  if e.state & mask:
   if review_symbol(e.keysym,e.char)=='return':return dispatch_review(e,'return')
   return dispatch_key(e)
  if e.state & (16 if aqua else 8):return dispatch_review(e)
 def install_keys(w):
  tags=w.bindtags()
  if 'AzeriCommand' not in tags:w.bindtags(('AzeriAutoGuard','AzeriCommand')+tags)
  for child in w.winfo_children():install_keys(child)
 root.bind_class('AzeriCommand','<KeyPress>',generic_key)
 for modifier in ('Command','Control'):
  try:
   root.bind_class('AzeriCommand','<'+modifier+'-KeyPress>',dispatch_key)
   for key in 'cvxaszofwq':
    for symbol in (key,key.upper()):
     root.bind_class('AzeriCommand','<'+modifier+'-KeyPress-'+symbol+'>',lambda e,k=key:dispatch_key(e,k))
  except tk.TclError:pass
 # Remove competing toplevel bindings; menu and early tag are the only routes.
 for sequence in ('<Command-f>','<Command-o>','<Command-s>','<Command-z>','<Command-Shift-s>','<Command-Shift-S>','<Command-w>','<Command-q>'):
  root.unbind(sequence)
 install_keys(root)
 view.bind('<Button-3>',context); view.bind('<Control-Button-1>',context)
 section(tr('Вид'),[(label,lambda m=mode:theme_apply(m)) for label,mode in [(tr('Светлая'),'light'),(tr('Тёмная'),'dark'),(tr('Системная'),'system')]])

 # Report workspace shares the live document, never saves on each correction.
 normal_right=[w for w in right.pack_slaves() if w is not tabs]
 normal_pack=[(w,w.pack_info()) for w in normal_right]
 report_panel=ttk.Frame(right); report_left=ttk.Frame(sidebar)
 report_filter=tk.StringVar(value=tr('Все')); report_info=tk.StringVar(); report_val=tk.StringVar(); report_count=tk.StringVar()
 ttk.Button(report_panel,text=tr('Импорт Excel…'),command=lambda:ai_report()).pack(fill='x')
 ttk.Label(report_panel,textvariable=report_count).pack(anchor='w')
 controls=ttk.Frame(report_panel);controls.pack(side='bottom',fill='x')
 info_frame=ttk.Frame(report_panel);info_frame.pack(fill='both',expand=True)
 info_scroll=ttk.Scrollbar(info_frame);info_scroll.pack(side='right',fill='y')
 info_label=tk.Text(info_frame,wrap='word',height=5,width=20,relief='flat',yscrollcommand=info_scroll.set,state='disabled');info_label.pack(fill='both',expand=True);info_scroll.configure(command=info_label.yview)
 def update_info(*_):
  info_label.configure(state='normal');info_label.delete('1.0','end');info_label.insert('1.0',report_info.get());info_label.configure(state='disabled')
 report_info.trace_add('write',update_info)
 ttk.Label(controls,text=tr('Свой вариант исправления')).pack(anchor='w')
 report_entry=ttk.Entry(controls,textvariable=report_val);report_entry.pack(fill='x')
 ttk.Combobox(report_left,textvariable=report_filter,values=(tr('Все'),tr('Необработанные'),tr('Исправленные'),tr('Отклонённые'),tr('Пропущенные')),state='readonly').pack(fill='x')
 report_tree=ttk.Treeview(report_left,columns=('fragment','state'),show='headings',selectmode='browse');report_tree.heading('fragment',text=tr('Фрагмент'));report_tree.heading('state',text=tr('Статус'));report_tree.column('fragment',width=130);report_tree.column('state',width=90,stretch=False)
 rs=ttk.Scrollbar(report_left,command=report_tree.yview);rs.pack(side='right',fill='y');report_tree.configure(yscrollcommand=rs.set);report_tree.pack(fill='both',expand=True)
 labels={'pending':tr('Ожидает'),'accepted':tr('Исправлено'),'rejected':tr('Отклонено'),'skipped':tr('Пропущено')}
 def report_layout():
  mode_choice.set(mode_labels.get(mode.get(),mode_labels['spell']))
  sidebar_title.set(tr('Замечания ИИ') if mode.get()=='report' else tr('Фрагменты OCR') if mode.get()=='ocr' else tr('Проблемные слова'))
  if mode.get()=='report':
   for w,_ in normal_pack:w.pack_forget()
   listframe.pack_forget();list_entry.pack_forget();report_left.pack(fill='both',expand=True);report_panel.pack(fill='both',expand=True)
  else:
   clear_ai_tags();report_left.pack_forget();report_panel.pack_forget();list_entry.pack(fill='x',pady=(0,5));listframe.pack(fill='both',expand=True)
   for w,opts in normal_pack:
    if not w.winfo_manager():w.pack(**{k:v for k,v in opts.items() if k!='in'})
 def report_persist():
  if not report or not doc:return
  path=report['progress'];path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps({'anchor_version':4,'decisions':report['decisions'],'rows':report['rows'],'hash':hashlib.sha256(doc.text().encode()).hexdigest(),'index':report['index'],'filter':report_filter_key()},ensure_ascii=False));tmp.replace(path)
 # Report highlighting: viewport by default; no whole-document redraw on navigation.
 from report_import import HighlightIndex, display_anchor, row_status, filter_status as raw_filter_status, next_pending, next_review, next_filtered_review, review_counts, next_auto_pending, auto_decision, BulkPatch
 def report_filter_key():return next((k for k in FILTER_NAMES if tr(k)==report_filter.get()),'Все')
 def filter_status(status,value):return raw_filter_status(status,next((k for k in FILTER_NAMES if tr(k)==value),value))
 def report_active_index():
  # index is also the saved cursor. A cursor is not an active selection if
  # the corresponding row is no longer part of the selected filter.
  if not report:return None
  i=report.get('index')
  if not isinstance(i,int) or not 0<=i<len(report['rows']):return None
  if not filter_status(row_status(report['rows'][i],report['decisions']),report_filter.get()):return None
  return i if report_tree.exists(str(i)) else None
 import time
 ai_settings=sessions.setdefault('ai_highlights',{})
 ai_mode=tk.StringVar(value=ai_settings.get('mode','viewport'))
 if ai_mode.get() not in ('viewport','full','current'):ai_mode.set('viewport')
 ai_visible={k:tk.BooleanVar(value=ai_settings.get(k,True)) for k in labels}
 ai_tags=['ai_'+k for k in labels]+['ai_current']
 def configure_ai_tags():
  palette=({'pending':('#633438','#ffe9e9'),'accepted':('#24513b','#e2f8e8'),'rejected':('#4a4a50','#eaeaea'),'skipped':('#675522','#fff4c1')} if ai_palette_dark else
           {'pending':('#ffdddd','#622025'),'accepted':('#d7f0dc','#154c2a'),'rejected':('#e5e5e8','#45454c'),'skipped':('#fff0ab','#644b00')})
  for k,(bg,fg) in palette.items():view.tag_config('ai_'+k,background=bg,foreground=fg)
  view.tag_config('ai_current',borderwidth=0,relief='flat')
  for k in ai_tags:view.tag_raise(k)
  view.tag_raise('sel')
 def invalidate_ai():
  nonlocal ai_highlight_index,ai_rendered
  ai_highlight_index=None;ai_rendered=None
 def invalidate_paint():
  nonlocal ai_rendered
  ai_rendered=None
 def clear_ai_tags():
  nonlocal ai_rendered
  for tag in ai_tags:view.tag_remove(tag,'1.0','end')
  ai_rendered=None
 def schedule_ai_highlight():
  nonlocal ai_timer
  if mode.get()!='report' or not report or ai_timer is not None:return
  ai_timer=root.after(45,paint_ai)
 def offset_at(index):
  # Logical paragraph indexes avoid counting the entire document on each scroll.
  line,col=map(int,view.index(index).split('.'))
  starts=doc.starts()
  if line>len(starts):return (starts[-1]+len(doc.parts[-1])) if starts else 0
  # Tk 8.6 may expose UTF-16 columns. Convert only for paragraphs with astral chars.
  part=doc.parts[line-1]
  if not part.isascii() and re.search(r'[\U00010000-\U0010ffff]',part):
   if root.tk.call('string','length',part)!=len(part):
    units=0;n=0
    for ch in part:
     if units>=col:break
     units+=2 if ord(ch)>65535 else 1;n+=1
    col=n
  return starts[line-1]+min(col,len(part))
 def ai_ix(n):
  starts=doc.starts();j=bisect.bisect_right(starts,n)-1
  if j<0:return '1.0'
  col=n-starts[j];part=doc.parts[j]
  if not part.isascii()  and re.search(r'[\U00010000-\U0010ffff]',part[:col]):
   col=int(root.tk.call('string','length',part[:col]))
  return f'{j+1}.{col}'
 def paint_ai(force=False):
  nonlocal ai_timer,ai_highlight_index,ai_rendered,ai_last_ms,ai_index_ms
  if ai_timer is not None:
   root.after_cancel(ai_timer);ai_timer=None
  if mode.get()!='report' or not report or not doc or manual_changed or view.edit_modified():return
  start=time.perf_counter()
  hm='viewport' if autoplay['running'] else ai_mode.get()
  if not autoplay['running'] and hm!='current' and ai_highlight_index is None:
   t=time.perf_counter();ai_highlight_index=HighlightIndex(doc,report['rows'],report['decisions']);ai_index_ms=(time.perf_counter()-t)*1000
  visible=tuple(k for k,v in ai_visible.items() if v.get())
  if hm=='viewport':
   lo=offset_at('@0,0');hi=max(lo+1,offset_at('@0,%d'%max(1,view.winfo_height()-1)))
   span=max(hi-lo,200); bounds=(max(0,lo-span),hi+span)
   if not force and ai_rendered and ai_rendered[:2]==(hm,visible) and ai_rendered[2]<=lo and hi<=ai_rendered[3]:return
  elif hm=='full':
   bounds=(0,float('inf'))
   if not force and ai_rendered and ai_rendered[:2]==(hm,visible):return
  else:
   bounds=(0,0)
   if not force and ai_rendered and ai_rendered[:2]==(hm,visible):return
  for k in labels:view.tag_remove('ai_'+k,'1.0','end')
  groups={k:[] for k in visible}
  entries=[]
  if hm!='current' and visible:
   if autoplay['running']:
    lo,hi=bounds
    for i,row in enumerate(report['rows']):
     anchor=row.get('anchor')
     if anchor and anchor[0]<hi and anchor[1]>lo:
      c=display_anchor(doc,row,report['decisions'])
      if c:entries.append((*c,i,row_status(row,report['decisions'])))
   elif ai_highlight_index is not None:entries=ai_highlight_index.between(*bounds)
  for a,b,i,k in entries:
   if k in groups:groups[k].extend((ai_ix(a),ai_ix(b)))
  for k,ranges in groups.items():
   for j in range(0,len(ranges),400):view.tag_add('ai_'+k,*ranges[j:j+400])
  ai_rendered=(hm,visible,*bounds);ai_last_ms=(time.perf_counter()-start)*1000
 def highlight_settings():
  ai_settings.update(mode=ai_mode.get(),**{k:v.get() for k,v in ai_visible.items()})
  if mode.get()=='report':
   paint_ai(True)
  schedule_store()
 def report_current_tag(r,reveal):
  view.tag_remove('ai_current','1.0','end')
  c=display_anchor(doc,r,report['decisions'])
  if c:
   a,b=c;st=row_status(r,report['decisions'])
   colors=({'pending':('#91474b','#fff5f5'),'accepted':('#326d50','#ecfff1'),'rejected':('#686871','#ffffff'),'skipped':('#8a7027','#fff9de')} if ai_palette_dark else
           {'pending':('#f5bfc1','#542125'),'accepted':('#b3dfbf','#15432a'),'rejected':('#c9c9ce','#333339'),'skipped':('#ffe18b','#513d00')})
   bg,fg=colors[st]
   view.tag_config('ai_current',background=bg,foreground=fg,borderwidth=0,relief='flat')
   view.tag_add('ai_current',ai_ix(a),ai_ix(b));view.tag_raise('ai_current');view.tag_raise('sel')
   if reveal:center_error(a,ai_ix(a));pdf_follow(a)
  paint_ai()
  return c
 def report_empty():
  # Keep the filter and saved cursor intact, but disable editing hidden rows.
  if report:report['candidates']=[];report['entry_default']=''
  if report_tree.selection():report_tree.selection_remove(*report_tree.selection())
  view.tag_remove('ai_current','1.0','end');view.tag_remove('active','1.0','end')
  report_val.set('')
  if report:
   counts=review_counts(report['rows'],report['decisions'])
   report_count.set(tr('{0}/{1} · Готово: {2} · Отложено: {3}',0,0,counts['accepted']+counts['rejected'],counts['skipped']))
   report_info.set(tr('В выбранном списке нет замечаний.'))
  else:report_count.set('');report_info.set(tr('Загрузите Excel-отчёт'))
  for btn in report_buttons.values():btn.configure(state='disabled')
  paint_ai()
 def report_refresh(target=None):
  invalidate_ai();clear_ai_tags()
  report_tree.delete(*report_tree.get_children())
  if not report:report_empty();return
  f=report_filter.get()
  for i,r in enumerate(report['rows']):
   st=row_status(r,report['decisions'])
   if filter_status(st,f):report_tree.insert('','end',iid=str(i),values=(r['original'],labels.get(st,st)))
  i=report['index'] if target is None else target;rows=report_tree.get_children()
  if not rows:report_empty();return
  if not report_tree.exists(str(i)):
   visible=[int(x) for x in rows];j=bisect.bisect_left(visible,i if isinstance(i,int) else 0)
   i=visible[j] if j<len(visible) else visible[0]
  report_show(i,False)
 def report_show(i,do_sync=True,reveal=True):
  nonlocal report_navigating
  outer=report_navigating;report_navigating=True
  try:return report_show_impl(i,do_sync,reveal)
  finally:report_navigating=outer
 def report_show_impl(i,do_sync=True,reveal=True):
  if not report or not doc or not report['rows']:return
  if do_sync and sync() is False:return
  from report_import import anchored_match,partial_context_range
  if not isinstance(i,int) or not 0<=i<len(report['rows']):return
  r=report['rows'][i];st=row_status(r,report['decisions'])
  if not report_tree.exists(str(i)) or not filter_status(st,report_filter.get()):
   if not report_tree.get_children():report_empty()
   return
  report['index']=i
  c=anchored_match(doc,r) if st in ('pending','skipped') else []
  report['candidates']=c
  if report_tree.exists(str(i)):
   if report_tree.selection()!=(str(i),):report_tree.selection_set(str(i))
   report_tree.focus(str(i))
   if reveal:report_tree.see(str(i))
  elif report_tree.selection():report_tree.selection_remove(*report_tree.selection())
  report_val.set(r.get('applied_text',r['replacement']) if st=='accepted' else r['replacement'] if r['action']!='review' else r['original']);report['entry_default']=report_val.get()
  view.tag_remove('active','1.0','end');view.tag_remove('found','1.0','end')
  found=report_current_tag(r,reveal)
  note=(tr('Фрагмент обрезан — проверьте вручную') if st in ('pending','skipped') and found and partial_context_range(doc,r.get('anchor'),r) else tr('Фрагмент найден') if found else tr('Текст удалён') if st=='accepted' and r.get('applied_text')=='' else tr('Фрагмент не найден или изменён'))
  report_info.set(tr('{0} · {1} | {2}\nИсходный текст: {3}\nРекомендация: {4}\n{5}\n',labels.get(st, st),category_name(r['category']),part_name(r['document_part']),r['original'],r['replacement'] or (tr('Удалить') if r['action'] == 'delete' else tr('Ручная проверка')),r['reason'])+note+('\n'+tr('Место в отчёте: {0}',r['location']) if r.get('location') else ''))
  counts=review_counts(report['rows'],report['decisions'])
  report_count.set(tr('{0}/{1} · Готово: {2} · Отложено: {3}',i + 1,len(report['rows']),counts['accepted'] + counts['rejected'],counts['skipped']))
  for action,btn in report_buttons.items():
   btn.configure(state='normal' if st in ('pending','skipped') else 'disabled')
 def report_next(delta=1):
  stop_autoplay()
  if not report or not report['rows']:return
  if sync() is False:return
  i=report['index'];visible=report_tree.get_children()
  if not visible:report_empty();return
  idx=[int(x) for x in visible]
  j=bisect.bisect_right(idx,i) if delta>0 else bisect.bisect_left(idx,i)-1
  if 0<=j<len(idx):report_show(idx[j],False)
 def report_capture(i,part=None):
  r=report['rows'][i]
  nodes=None
  if part is not None and doc.xml is not None:nodes=[(n.text,dict(n.attrib)) for n in doc.nodes[part]]
  return dict(anchors=tuple(r.get('anchor') for r in report['rows']),decision=report['decisions'].get(r['id']),
              applied=r.get('applied_text'),index=report['index'],top=view.index('@0,0'),cursor=view.index('insert'),
              list_scroll=report_tree.yview()[0],skipped=skipped.copy() if part is not None else None,
              part_text=doc.parts[part] if part is not None else None,nodes=nodes)
 def restore_report_capture(i,saved,part):
  nonlocal skipped
  for r,c in zip(report['rows'],saved['anchors']):r['anchor']=c
  r=report['rows'][i];rid=r['id']
  if saved['decision'] is None:report['decisions'].pop(rid,None)
  else:report['decisions'][rid]=saved['decision']
  if saved['applied'] is None:r.pop('applied_text',None)
  else:r['applied_text']=saved['applied']
  if part is not None:
   doc.parts[part]=saved['part_text'];doc._starts=None
   if saved['nodes'] is not None:
    for node,(v,attrs) in zip(doc.nodes[part],saved['nodes']):node.text=v;node.attrib.clear();node.attrib.update(attrs)
   skipped=saved['skipped'].copy()
  report['index']=saved['index'];invalidate_ai()
 def apply_report_undo(record,forward):
  nonlocal dirty,rendering,manual_changed
  if not report:return
  if 'bulk' in record:
   record['bulk'].apply(doc,report['rows'],report['decisions'],skipped,forward)
   dirty=True;restore_bulk_position(record['after' if forward else 'before']);schedule_store();return
  source=record['before'] if forward else record['after'];target=record['after'] if forward else record['before']
  part=record['part']
  rendering=True
  try:
   if part is not None:
    a=record['a'];old=record['old'] if forward else record['new'];new=record['new'] if forward else record['old']
    start,end=ai_ix(a),ai_ix(a+len(old));view.delete(start,end);view.insert(start,new);dirty=True
   restore_report_capture(record['i'],target,part)
   if part is not None and doc.heading_levels and doc.heading_levels[part] is not None:rebuild_chapters()
   view.edit_modified(False);manual_changed=False
  finally:rendering=False
  if mode.get()=='report':
   report_refresh();view.yview(target['top']);view.mark_set('insert',target['cursor']);report_tree.yview_moveto(target['list_scroll']);paint_ai(True)
  else:refresh();view.yview(target['top']);view.mark_set('insert',target['cursor'])
  schedule_store()
 def manual_warning(missing=False):
  nonlocal warning_open
  if warning_open:return None
  warning_open=True
  dialog=None;result=[None];finished=False
  try:
   # Configure entirely while withdrawn: macOS must not map at the default position.
   dialog=tk.Toplevel(root);dialog.withdraw();dialog.title(tr('Требуется ручная проверка'));dialog.transient(root);dialog.resizable(False,False)
   body=ttk.Frame(dialog,padding=20);body.pack(fill='both',expand=True)
   ttk.Label(body,text='⚠',font=('Arial',28),foreground='#b68121').pack(side='left',anchor='n',padx=(0,12))
   content=ttk.Frame(body);content.pack(side='left',fill='both',expand=True)
   ttk.Label(content,text=tr('Требуется ручная проверка'),font=('Arial',14,'bold')).pack(anchor='w')
   ttk.Label(content,text=tr('Фрагмент не найден или изменён') if missing else tr('ИИ не предложил конкретного исправления. Пропустите замечание или введите свой вариант.'),wraplength=320,justify='left').pack(anchor='w',pady=(8,12))
   def finish(value):
    nonlocal finished
    if finished:return 'break'
    finished=True;result[0]=value
    try:dialog.grab_release()
    except tk.TclError:pass
    dialog.destroy();return 'break'
   actions=ttk.Frame(content);actions.pack(fill='x')
   if missing:ttk.Button(actions,text=tr('Отмена'),command=lambda:finish(None)).pack(side='left',padx=(0,6))
   else:ttk.Button(actions,text=tr('Исправить вручную'),command=lambda:finish('manual')).pack(side='left',padx=(0,6))
   skip=ttk.Button(actions,text=tr('Пропустить'),command=lambda:finish('skipped'),default='active');skip.pack(side='right')
   if not missing:ttk.Button(content,text=tr('Посмотреть оригинал'),command=lambda:finish('pdf')).pack(anchor='w',pady=(6,0))
   for key in ('<Return>','<KP_Enter>'):dialog.bind(key,lambda e:finish('skipped'))
   dialog.bind('<Escape>',lambda e:finish(None));dialog.protocol('WM_DELETE_WINDOW',lambda:finish(None))
   dialog.update_idletasks()
   dialog.geometry('+%d+%d'%(root.winfo_rootx()+max(0,(root.winfo_width()-dialog.winfo_reqwidth())//2),root.winfo_rooty()+max(0,(root.winfo_height()-dialog.winfo_reqheight())//2)))
   dialog.deiconify()
   if not dialog.winfo_viewable():dialog.wait_visibility()
   if not finished:
    dialog.grab_set();skip.focus_force();root.wait_window(dialog)
  finally:
   warning_open=False
   if dialog is not None and dialog.winfo_exists():
    dialog.destroy()
  if result[0]=='pdf':pdf_show_current()
  focus_review()
  if result[0] in ('manual','pdf'):report_entry.selection_range(0,'end')
  return result[0]
 def report_decide(action,automatic=False):
  nonlocal report_deciding
  if not automatic:stop_autoplay()
  if report_deciding:return False
  report_deciding=True
  try:return report_decide_impl(action,automatic)
  finally:report_deciding=False
 def report_decide_impl(action,automatic=False):
  nonlocal dirty,rendering,manual_changed
  if not report or not doc or not report['rows'] or mode.get()!='report':return
  if sync() is False:return
  i=report_active_index()
  if i is None:return
  r=report['rows'][i];rid=r['id'];st=row_status(r,report['decisions'])
  if st not in ('pending','skipped'):return
  part=None;a=0;old='';v=''
  if action=='accepted':
   from report_import import anchored_match
   fresh=anchored_match(doc,r);v=report_val.get()
   if not fresh:
    if automatic:return False
    if manual_warning(missing=True)=='skipped':report_decide_impl('skipped')
    return
   if r['action']=='review' and v==r['original']:
    if automatic:return False
    if manual_warning()=='skipped':report_decide_impl('skipped')
    return
   if '\n' in v or '\r' in v or v==r['original'] or (not v and r['action']!='delete'):
    if automatic:return False
    return messagebox.showwarning(tr('Отчёт ИИ'),tr('Проверьте замену'))
   a,b,_=fresh[0];old=r['original'];part=bisect.bisect_right(doc.starts(),a)-1
  if st==action:
   nxt=next_filtered_review(report['rows'],report['decisions'],i,report_filter_key())
   report_select_next(nxt)
   return
  before=report_capture(i,part);old_dirty=dirty
  if action=='accepted':
   rendering=True
   try:
    # Compute Tk indices before changing the model. Only this range is edited.
    start,end=ai_ix(a),ai_ix(b)
    doc.replace(a,b,v);shift_skips(a,b,old,v)
    view.delete(start,end);view.insert(start,v);view.edit_modified(False);manual_changed=False
    r['anchor']=[a,a+len(v),part+1];r['applied_text']=v;dirty=True
    if doc.heading_levels and doc.heading_levels[part] is not None:rebuild_chapters()
   except Exception:
    restore_report_capture(i,before,part);dirty=old_dirty;render();report_show(i,False);raise
   finally:rendering=False
  report['decisions'][rid]=action
  if ai_highlight_index is not None and part is None:
   ai_highlight_index.set_status(i,action);invalidate_paint()
  else:invalidate_ai()
  if report_tree.exists(str(i)):
   if not filter_status(action,report_filter.get()):report_tree.delete(str(i))
   else:report_tree.set(str(i),'state',labels[action])
  elif filter_status(action,report_filter.get()):
   report_tree.insert('','end',iid=str(i),values=(r['original'],labels[action]))
  counts=review_counts(report['rows'],report['decisions'])
  completed=counts['pending']==0 and (st=='pending' or (st=='skipped' and counts['skipped']==0))
  nxt=next_auto_pending(report['rows'],report['decisions'],i,report_filter_key(),False) if automatic else next_filtered_review(report['rows'],report['decisions'],i,report_filter_key())
  report_select_next(nxt)
  after=report_capture(i,part)
  redo_history.clear();history.append(dict(i=i,part=part,a=a,old=old,new=v,before=before,after=after))
  if len(history)>max(3,min(15,120000//max(1,len(report['rows'])))):history.pop(0)
  if automatic:autoplay['processed']+=1
  if completed:
   finish_report(counts)
  else:
   schedule_store()
   status.set(tr('Изменения в книге — сохраните Command + S') if dirty else tr('Отчёт ИИ'))
  return True
 def report_select_next(i):
  # No implicit transition to "Все" — selection stays within visible rows.
  if i is not None and report_tree.exists(str(i)) and filter_status(row_status(report['rows'][i],report['decisions']),report_filter.get()):
   report_show(i,False);return
  if not report_tree.get_children():report_empty();return
  current=report_active_index()
  if current is not None:report_show(current,False,False);return
  report_refresh(target=report['index'])
 def finish_report(counts):
  stop_autoplay(tr('Автопроверка завершена.'))
  # Finalize on the last pending item, or when the final deferred item is resolved.
  if dirty:
   if not save(strict=True):return
  else:
   try:store(strict=True)
   except Exception as e:
    messagebox.showerror(tr('Ошибка сохранения'),localized_error(e));return
  summary=tr('Проверка завершена. Изменения и прогресс сохранены.')
  status.set(summary)
  messagebox.showinfo(tr('Проверка завершена'),summary+'\n\n'+tr('Исправлено: {0} · Отклонено: {1} · Пропущено: {2}',counts['accepted'],counts['rejected'],counts['skipped']))

 def report_progress_path(book,source,source_hash=None):
  source_hash=source_hash or hashlib.sha256(pathlib.Path(source).read_bytes()).hexdigest()
  key=hashlib.sha256((str(pathlib.Path(book).resolve())+source_hash).encode()).hexdigest()
  return USER.parent/('report-'+key+'.json')
 def ai_report(source=None,quiet=False):
  nonlocal report,report_navigating
  stop_autoplay()
  sync()
  if not doc:return messagebox.showinfo(tr('Отчёт ИИ'),tr('Сначала откройте книгу'))
  if dirty and not save():return
  if report:report_persist()
  from report_import import load_report,expand_rows,restore_rows
  p=source or filedialog.askopenfilename(filetypes=[('Excel','*.xlsx')])
  if not p:return
  try:rows=load_report(p)
  except Exception as e:
   if quiet:status.set(tr('Не удалось восстановить отчёт ИИ: ')+localized_error(e));return
   return messagebox.showerror(tr('Отчёт ИИ'),localized_error(e))
  if not rows:return messagebox.showinfo(tr('Отчёт ИИ'),tr('В REPORT нет замечаний'))
  source_hash=hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest();progress=report_progress_path(doc.path,p,source_hash)
  try:stored=json.loads(progress.read_text())
  except Exception:stored={}
  if not isinstance(stored,dict):stored={}
  has_rows=isinstance(stored.get('rows'),list) and bool(stored['rows'])
  same=has_rows and stored.get('hash')==hashlib.sha256(doc.text().encode()).hexdigest()
  if has_rows:
   # A one-time backup lets the user restore pre-migration progress.
   # Preserve every saved decision and ID, even from reports expanded
   # by earlier versions; don't re-import over corrections.
   if not same or stored.get('anchor_version',0)<4:
    backup=progress.with_name(progress.name+'.before-3.1.10')
    if not backup.exists():
     try:
      tmp_backup=backup.with_suffix(backup.suffix+'.tmp');tmp_backup.write_bytes(progress.read_bytes());tmp_backup.replace(backup)
     except OSError as e:
      if quiet:status.set(tr('Не удалось восстановить отчёт ИИ: ')+localized_error(e));return
      return messagebox.showerror(tr('Отчёт ИИ'),localized_error(e))
   rows,decisions,start=restore_rows(doc,stored,same)
  else:
   decisions=stored.get('decisions',stored);rows,decisions=expand_rows(doc,rows,decisions)
   start=next((i for i,r in enumerate(rows) if row_status(r,decisions)=='pending'),0)
  history.clear();redo_history.clear();report=dict(rows=rows,decisions=decisions,progress=progress,source=pathlib.Path(p).resolve(),source_hash=source_hash,index=start,candidates=[])
  saved_filter=stored.get('filter','Все') if has_rows else 'Все'
  report_navigating=True
  try:report_filter.set(tr(saved_filter if saved_filter in FILTER_NAMES else 'Все'))
  finally:report_navigating=False
  mode.set('report');report_layout();refresh();focus_review();schedule_store();return True
 report_buttons={}
 for label,action in [(tr('Исправить'),'accepted'),(tr('Отклонить'),'rejected'),(tr('Пропустить'),'skipped')]:
  btn=ttk.Button(controls,text=label,command=lambda a=action:(report_decide(a),focus_review()));btn.pack(fill='x',pady=2);report_buttons[action]=btn
 report_nav=ttk.Frame(controls);report_nav.pack(fill='x',pady=2)
 for label,cmd in [(tr('Назад'),lambda:report_next(-1)),(tr('Далее'),report_next)]:ttk.Button(report_nav,text=label,command=lambda f=cmd:(f(),focus_review())).pack(side='left',fill='x',expand=True)
 auto_toolbar=ttk.Frame(controls);auto_toolbar.pack(fill='x',pady=(6,2))
 auto_speed=tk.StringVar(value=str(sessions.get('ai_auto_delay','0.6')))
 if auto_speed.get() not in ('0.3','0.6','1','2','3'):auto_speed.set('0.6')
 auto_button=ttk.Button(auto_toolbar,text=tr('Автоисправление'),command=lambda:toggle_autoplay())
 auto_button.pack(side='left',fill='x',expand=True);autoplay['button']=auto_button
 ttk.Label(auto_toolbar,text=tr('Сек.')).pack(side='right',padx=(3,0))
 auto_combo=ttk.Combobox(auto_toolbar,textvariable=auto_speed,values=('0.3','0.6','1','2','3'),width=4,state='readonly');auto_combo.pack(side='right',padx=(4,0))
 bulk_button=ttk.Button(controls,text=tr('Исправить все надёжные'),command=lambda:bulk_correct())
 bulk_button.pack(fill='x',pady=(6,2),before=auto_toolbar)
 auto_caption=tk.StringVar(value='');autoplay['caption']=auto_caption
 ttk.Label(controls,textvariable=auto_caption,wraplength=230).pack(fill='x',anchor='w')
 def bulk_position():
  return dict(index=report['index'],filter=report_filter_key(),top=view.index('@0,0'),
              cursor=view.index('insert'),scroll=report_tree.yview()[0])
 def restore_bulk_position(saved):
  nonlocal report_navigating
  prev=report_navigating;report_navigating=True
  try:
   report['index']=saved['index'];report_filter.set(tr(saved['filter']))
   render();refresh()
   view.yview(saved['top']);view.mark_set('insert',saved['cursor']);report_tree.yview_moveto(saved['scroll'])
   if mode.get()=='report':paint_ai(True)
  finally:report_navigating=prev
 def bulk_correct():
  nonlocal dirty,report_deciding,report_navigating,searchhits,searchindex
  stop_autoplay()
  if not doc or not report or mode.get()!='report' or report_deciding or warning_open:return
  if sync() is False:return
  active=report_active_index()
  if active is not None and report_val.get()!=report.get('entry_default'):
   auto_caption.set(tr('Сначала завершите ручное исправление.'));return
  owner,source=doc,report
  # Prepare without modifying the document or Tk editor. Sparse changes
  # are committed at once, and the entire operation is one undo step.
  report_deciding=True;bulk_button.configure(state='disabled');root.config(cursor='watch')
  old_dirty=dirty;patch=None;committed=False;record=None
  try:
   auto_caption.set(tr('Подготовка массового исправления…'));root.update_idletasks()
   patch=BulkPatch(doc,report['rows'],report['decisions'],skipped)
   root.config(cursor='')
   n=len(patch.edits);counts=review_counts(report['rows'],report['decisions'])
   left=counts['pending']+counts['skipped']-n
   if not n:
    auto_caption.set(tr('Нет надёжных автоматических замен. Остальные замечания требуют проверки.'));return
   if not messagebox.askyesno(tr('Исправить все надёжные'),
       tr('Применить {0} надёжных замен? Для ручной проверки останется: {1}.\n\nИзменение можно отменить одной командой Command + Z.',n,left),parent=root):
    auto_caption.set('');return
   if doc is not owner or report is not source or mode.get()!='report' or manual_changed or view.edit_modified():
    auto_caption.set(tr('Документ изменился. Запустите исправление снова.'));return
   before=bulk_position()
   patch.apply(doc,report['rows'],report['decisions'],skipped);committed=True;dirty=True
   searchhits=[];searchindex=-1
   # Do not change the order or the status of unresolved recommendations.
   counts=review_counts(report['rows'],report['decisions'])
   if left:
    report_filter.set(tr('Необработанные'))
    report['index']=next(i for i,r in enumerate(report['rows']) if row_status(r,report['decisions']) in ('pending','skipped'))
   # Only one redraw and one list refresh, not 10,000.
   render();refresh()
   if not left:view.yview(before['top']);view.mark_set('insert',before['cursor'])
   record=dict(bulk=patch,before=before,after=bulk_position())
   redo_history.clear();history.append(record)
   if len(history)>5:del history[:-5]
   auto_caption.set(tr('Исправлено: {0} · Для ручной проверки: {1}',n,left))
   status.set(tr('Изменения в книге — сохраните Command + S'));schedule_store()
   if not left:finish_report(counts)
  except Exception as e:
   if committed and record is None:
    patch.apply(doc,report['rows'],report['decisions'],skipped,False);dirty=old_dirty;restore_bulk_position(before)
   auto_caption.set(tr('Пауза: ошибка исправления.'));messagebox.showerror(tr('Отчёт ИИ'),localized_error(e),parent=root)
  finally:
   report_deciding=False;root.config(cursor='');bulk_button.configure(state='normal');focus_review()
 def stop_autoplay(reason=None,repaint=True):
  if not autoplay['running']:return
  autoplay['running']=False
  if autoplay['timer'] is not None:
   try:root.after_cancel(autoplay['timer'])
   except tk.TclError:pass
   autoplay['timer']=None
  auto_button.configure(text=tr('Автоисправление'))
  auto_caption.set(reason or tr('Пауза · обработано: {0}',autoplay['processed']))
  invalidate_ai()
  if repaint and not closing:schedule_ai_highlight()
 def schedule_autoplay():
  delay=max(300,int(float(auto_speed.get())*1000))
  autoplay['deadline']=time.monotonic()+delay/1000
  autoplay['timer']=root.after(delay,autoplay_step)
 def autoplay_step():
  autoplay['timer']=None
  if not autoplay['running'] or closing:return
  if time.monotonic()-autoplay['deadline']>5:return stop_autoplay(tr('Пауза: компьютер был занят.'))
  if not report or not doc or mode.get()!='report' or report is not autoplay['report'] or doc is not autoplay['doc'] or report_filter_key()!=autoplay['filter']:
   return stop_autoplay()
  if warning_open or report_deciding or manual_changed or view.edit_modified():return stop_autoplay()
  t=time.monotonic()
  i=next_auto_pending(report['rows'],report['decisions'],report['index'],report_filter_key(),True)
  if i is None:return stop_autoplay(tr('Автопроверка завершена.'))
  if report_active_index()!=i:report_show(i,False)
  row=report['rows'][i]
  action,reason=auto_decision(doc,row,report['decisions'])
  if not action:return stop_autoplay(tr(reason))
  # Recommendations are taken only from the imported row, never stale UI text.
  if action=='accepted':
   report_val.set(row['replacement'])
  try:ok=report_decide(action,automatic=True)
  except Exception as exc:
   stop_autoplay(tr('Пауза: ошибка исправления.'));raise
  if not ok:
   if autoplay['running']:stop_autoplay(tr('Пауза: ошибка исправления.'))
   return
  if not autoplay['running']:return
  auto_caption.set(tr('Автоисправление · обработано: {0}',autoplay['processed']))
  if time.monotonic()-t>5:return stop_autoplay(tr('Пауза: компьютер был занят.'))
  if next_auto_pending(report['rows'],report['decisions'],report['index'],report_filter_key(),True) is None:
   return stop_autoplay(tr('Автопроверка завершена.'))
  schedule_autoplay()
 def toggle_autoplay():
  if autoplay['running']:stop_autoplay();return
  if not report or not doc or mode.get()!='report':return
  if report_filter_key() not in ('Все','Необработанные'):
   auto_caption.set(tr('Выберите «Все» или «Необработанные».'));return
  if sync() is False:return
  if next_auto_pending(report['rows'],report['decisions'],report['index'],report_filter_key(),True) is None:
   auto_caption.set(tr('Нет новых замечаний для автоисправления.'));return
  selected=report_active_index()
  if selected is not None and report_val.get()!=report.get('entry_default'):
   auto_caption.set(tr('Сначала завершите ручное исправление.'));return
  if not messagebox.askyesno(tr('Автоисправление'),tr('Применить рекомендации ИИ автоматически? Ручные замечания будут пропущены. При ошибке работа остановится.'),parent=root):return
  autoplay.update(running=True,processed=0,report=report,doc=doc,filter=report_filter_key())
  auto_button.configure(text=tr('Пауза'))
  auto_caption.set(tr('Автоисправление · обработано: {0}',0))
  invalidate_ai();schedule_autoplay()
 def auto_speed_changed(event=None):
  sessions['ai_auto_delay']=auto_speed.get();schedule_store()
 auto_combo.bind('<<ComboboxSelected>>',auto_speed_changed)
 def autoplay_interaction(event):
  if autoplay['running'] and event.widget not in (auto_button,auto_combo):stop_autoplay()
 root.bind_class('AzeriCommand','<ButtonPress-1>',autoplay_interaction,add='+')
 def auto_key_guard(event):
  if autoplay['running']:
   stop_autoplay()
   if event.keysym in ('Escape','space','Return','KP_Enter'):return 'break'
 root.bind_class('AzeriAutoGuard','<KeyPress>',auto_key_guard)
 report_tree.bind('<<TreeviewSelect>>',pick)
 def report_filter_changed(*_):
  stop_autoplay()
  if report_deciding or report_navigating or mode.get()!='report' or not report:return
  report_refresh();schedule_store()
 report_filter.trace_add('write',report_filter_changed)
 def review_key(key):
  nonlocal review_busy
  stop_autoplay()
  if review_busy or warning_open or report_deciding:return 'break'
  if not doc:return None
  review_busy=True
  try:
   result=review_key_impl(key)
   if result=='break':focus_review()
   return result
  finally:review_busy=False
 def review_key_impl(key):
  if mode.get()=='report':
   if key=='return':report_decide('accepted')
   elif key=='r':report_decide('rejected')
   elif key=='s':report_decide('skipped')
   elif key=='down':report_next()
   elif key=='up':report_next(-1)
   else:return None
  else:
   if key=='return':change(scope.get())
   elif key=='s':change(scope.get(),True)
   elif key=='d' and mode.get()=='spell':change(add=True)
   elif key=='down':next_word(1)
   elif key=='up':next_word(-1)
   else:return None
  return 'break'
 def dispatch_review(e,forced=None):
  if e.widget.winfo_toplevel()!=root or warning_open:return None
  key=forced or review_symbol(e.keysym,e.char)
  if not forced and is_aqua and isinstance(e.keycode,int) and key not in ('r','s','d','up','down','return'):
   key={15:'r',1:'s',2:'d',125:'down',126:'up'}.get((e.keycode>>24)&255,key)
  if key=='return':
   command=bool(e.state & (8 if is_aqua else 4))
   # In the editor, Return is a newline. Use Command+Return for review anywhere.
   if not command:
    if e.widget in (view,info_label,list_entry,pdf_page_entry) or str(e.widget).startswith(str(search)+'.'):return None
    if isinstance(e.widget,(tk.Entry,ttk.Entry,ttk.Combobox)) and e.widget not in (report_entry,spell_entry):return None
  return review_key(key)
 is_aqua=root.tk.call('tk','windowingsystem')=='aqua'
 for seq in ('<Alt-s>','<Alt-d>','<Alt-Down>','<Alt-Up>'):root.unbind(seq)
 for child in right.winfo_children():
  if isinstance(child,ttk.Entry):child.unbind('<Return>')
 for seq in ('<Return>','<KP_Enter>'):
  root.bind_class('AzeriCommand',seq,lambda e:dispatch_review(e,'return'))
  root.bind(seq,lambda e:dispatch_review(e,'return'),add='+')
 for mod in (('Option','Mod2') if is_aqua else ('Alt','Mod1')):
  try:
   root.bind_class('AzeriCommand','<'+mod+'-KeyPress>',dispatch_review)
   for key in ('r','s','d','Up','Down'):
    seq='<'+mod+'-KeyPress-'+key+'>'
    fn=lambda e,k=key.lower():dispatch_review(e,k)
    root.bind_class('AzeriCommand',seq,fn);root.bind(seq,fn,add='+')
  except tk.TclError:pass
 for mod in (('Command',) if is_aqua else ('Control',)):
  for key in ('Return','KP_Enter'):
   try:
    seq='<'+mod+'-'+key+'>'
    root.bind_class('AzeriCommand',seq,lambda e:dispatch_review(e,'return'))
    root.bind(seq,lambda e:dispatch_review(e,'return'),add='+')
   except tk.TclError:pass
 # Restore bindings on widgets that gain focus after a dialog/menu or panel switch.
 def restore_key_tag(e):
  try:
   if hasattr(e.widget,'winfo_toplevel') and e.widget.winfo_toplevel()==root:install_keys(e.widget)
  except tk.TclError:pass
 root.bind('<FocusIn>',restore_key_tag,add='+')
 root.bind('<Map>',restore_key_tag,add='+')
 def focus_review():
  w=report_entry if mode.get()=='report' else spell_entry
  if not w.winfo_ismapped():
   w=report_tree if mode.get()=='report' else tree
  if not w.winfo_ismapped():return
  install_keys(w)
  def apply():
   if not w.winfo_exists() or not w.winfo_ismapped() or warning_open:return
   focused=root.focus_get()
   if focused is not None and focused.winfo_toplevel()!=root:return
   w.focus_set()
  apply()
  root.after_idle(apply)
 def focus_review_key(e=None):
  focus_review();return 'break'
 root.bind('<F6>',focus_review_key,add='+')
 root.bind_class('AzeriCommand','<F6>',focus_review_key)
 # Right/left panels keep their native text and clipboard behavior.
 def click_report(e):
  if mode.get()!='report':return click(e)
  if not report or not doc or view.tag_ranges('sel'):return
  sync();n=offset_at('@%d,%d'%(e.x,e.y))
  if ai_highlight_index:
   entries=[e for e in ai_highlight_index.between(n,n+1) if report_tree.exists(str(e[2])) and (e[2]==report['index'] or (ai_mode.get()!='current' and ai_visible[e[3]].get()))]
   if entries:
    current=next((i for a,b,i,k in entries if i==report['index']),None)
    report_show(entries[0][2] if current is None else current,False);focus_review()
 view.bind('<ButtonRelease-1>',click_report)
 view.bind('<Configure>',lambda e:schedule_ai_highlight(),add='+')
 highlightmenu=tk.Menu(menu,tearoff=False);menus[tr('Вид')].add_cascade(label=tr('Подсветка ИИ'),menu=highlightmenu)
 for label,value in [(tr('Быстрая · видимая область'),'viewport'),(tr('Весь документ'),'full'),(tr('Только текущее замечание'),'current')]:
  highlightmenu.add_radiobutton(label=label,variable=ai_mode,value=value,command=highlight_settings)
 highlightmenu.add_separator()
 for k,label in [('pending',tr('Ожидающие (красный)')),('accepted',tr('Исправленные (зелёный)')),('rejected',tr('Отклонённые (серый)')),('skipped',tr('Пропущенные (жёлтый)'))]:
  highlightmenu.add_checkbutton(label=label,variable=ai_visible[k],command=highlight_settings)
 def diagnostics():
  count=len(ai_highlight_index.entries) if ai_highlight_index else 0
  painted=sum(len(view.tag_ranges('ai_'+k))//2 for k in labels)
  messagebox.showinfo(tr('Подсветка ИИ — диагностика'),tr('Найденные фрагменты: {0}\nВидимые диапазоны: {1}\nИндекс: {2} мс\nПоследнее обновление подсветки: {3} мс',count,painted,format(ai_index_ms,'.1f'),format(ai_last_ms,'.1f')))
 section(tr('Справка'),[(tr('Диагностика скорости'),diagnostics)])
 def shortcuts_help():
  messagebox.showinfo(tr('Горячие клавиши и цвета'),tr('Return / Enter (↵) — исправить в панели проверки или списке\n⌘ Return — исправить также при фокусе в тексте (обычный Return в тексте создаёт абзац)\n⌥ R — отклонить замечание ИИ\n⌥ S — пропустить\n⌥ D — добавить слово в словарь (орфография)\n⌥ ↓ / ⌥ ↑ — следующее / предыдущее\n⌘ S — сохранить; ⌘ ⇧ S — сохранить как\n⌘ Z / ⌘ ⇧ Z — отменить / повторить\n⌘ C / V / X / A — копировать / вставить / вырезать / выделить\n⌘ O — открыть; ⌘ F — найти\n\nКрасный — ожидает; зелёный — исправлено; серый — отклонено; жёлтый — пропущено. Текущий фрагмент выделен более насыщенным фоном без рамки. Если нужна ручная проверка, повторный Enter пропускает замечание.\n\nМеню «Вид → Подсветка ИИ»: быстрая, весь документ, только текущая; фильтры цветов.')+'\n\n'+tr('Оглавление: выберите заголовок над текстом. После последнего необработанного замечания отчёта ИИ книга и прогресс сохраняются автоматически.')+'\n\n'+tr('F6 — вернуть фокус на панель исправлений. PDF: прикрепите оригинал и выберите замечание.'))
 section(tr('Справка'),[(tr('Горячие клавиши и цвета'),shortcuts_help)])
 for label,key,accel in [(tr('Исправить'),'return','Return'),(tr('Отклонить (ИИ)'),'r','Option+R'),(tr('Пропустить'),'s','Option+S'),(tr('В словарь'),'d','Option+D'),(tr('Предыдущее замечание'),'up','Option+Up'),(tr('Следующее замечание'),'down','Option+Down')]:
  menus[tr('Проверка')].add_command(label=label,command=lambda k=key:review_key(k),accelerator=accel)
 configure_ai_tags()
 theme_apply(sessions.get('theme','system'))
 def report_rows(rows, name):
  p=filedialog.asksaveasfilename(initialfile=name,defaultextension='.csv',filetypes=[('CSV','*.csv')])
  if p:
   with open(p,'w',encoding='utf-8-sig',newline='') as f:csv.writer(f).writerows(rows)
 def error_report():
  if check_incomplete:return messagebox.showinfo(tr('Проверка'),tr('Сначала завершите проверку текста.'))
  sync()
  if doc:report_rows([[tr('Слово'),tr('Повторы')]]+list(collections.Counter(lower(h[2]) for h in hits).most_common()),'errors.csv')
 def stats():
  if check_incomplete:return messagebox.showinfo(tr('Проверка'),tr('Сначала завершите проверку текста.'))
  sync()
  if doc:
   t=doc.text(); n=len(TOKEN.findall(t)); messagebox.showinfo(tr('Статистика'),tr('Слов: {0}\nАбзацев: {1}\nСимволов: {2}\nПодозрительных слов: {3}\nВхождений: {4}',n,len(doc.parts),len(t),len(set((lower(h[2]) for h in hits))),len(hits)))
 def dictionary_editor():
  w=tk.Toplevel(root);w.title('CUSTOM.DIC');w.geometry('600x500');q=tk.StringVar();e=ttk.Entry(w,textvariable=q);e.pack(fill='x');l=tk.Listbox(w,selectmode='extended',exportselection=False);l.pack(fill='both',expand=True);v=tk.StringVar();ttk.Entry(w,textvariable=v).pack(fill='x')
  def update(*_):
   l.delete(0,'end');needle=lower(q.get());matches=sorted((x for x in engine.personal if needle in lower(x)),key=az_key);l.insert('end',*matches[:3000]);w.title(tr('CUSTOM.DIC — {0} найдено (до 3000 показано)',len(matches)))
  def modify(remove=False):
   if remove:engine.personal.difference_update(l.get(i) for i in l.curselection())
   elif v.get().strip():engine.personal.add(v.get().strip())
   engine.persist();cache.clear();update();refresh()
  ttk.Button(w,text=tr('Добавить слово'),command=modify).pack(side='left');ttk.Button(w,text=tr('Удалить выбранные'),command=lambda:modify(True)).pack(side='left');q.trace_add('write',update);update();install_keys(w)
 def ocr_review():
  sync()
  if not doc:return
  w=tk.Toplevel(root);w.title(tr('Проверка OCR'));w.geometry('850x550');t=doc.text(); rows=[]
  patterns=[(tr('Лишние пробелы'),r' {2,}'),(tr('Повтор слова'),r'(?i)\b([^\W\d_]+)[ \t]+\1\b'),(tr('Перенос через дефис'),r'[^\W\d_]+-\n[^\W\d_]+'),(tr('Пробел перед пунктуацией'),r' +[,.;:!?]'),(tr('Невидимый символ'),r'[\u200b\u200c\u200d\ufeff\u00ad]'),(tr('Смешение латиницы и кириллицы'),r'(?<!\w)(?=[A-Za-zƏəİıÖöÜüĞğÇçŞşА-Яа-яЁё]*[А-Яа-яЁё])(?=[A-Za-zƏəİıÖöÜüĞğÇçŞşА-Яа-яЁё]*[A-Za-zƏəİıÖöÜüĞğÇçŞş])[A-Za-zƏəİıÖöÜüĞğÇçŞşА-Яа-яЁё]+')]
  for label,pat in patterns:
   for m in re.finditer(pat,t):rows.append((m.start(),m.end(),label,m.group()))
  rows.extend((a,b,label,x) for a,b,x,label in ocr_candidates(t));rows=sorted({(a,b,x):(a,b,k,x) for a,b,k,x in rows}.values());table=ttk.Treeview(w,columns=('kind','text','pos'),show='headings');sb=ttk.Scrollbar(w,command=table.yview);sb.pack(side='right',fill='y');table.configure(yscrollcommand=sb.set);table.pack(fill='both',expand=True)
  for c,label in [('kind',tr('Тип')),('text',tr('Фрагмент')),('pos',tr('Позиция'))]:table.heading(c,text=label)
  for i,(a,b,k,x) in enumerate(rows):table.insert('','end',iid=str(i),values=(k,repr(x),a))
  def jump(e=None):
   if not table.selection():return
   if not doc or doc.text()!=t:messagebox.showinfo('OCR',tr('Текст изменился. Запустите проверку заново.'),parent=w);return
   a,b,_,_=rows[int(table.selection()[0])];view.tag_remove('found','1.0','end');view.tag_add('found',ix(a),ix(b));view.see(ix(a));root.lift()
  table.bind('<Double-1>',jump);ttk.Button(w,text=tr('Перейти к фрагменту'),command=jump).pack();ttk.Button(w,text=tr('Экспорт CSV'),command=lambda:report_rows([[tr('Тип'),tr('Фрагмент'),tr('Позиция')]]+[(k,x,a) for a,b,k,x in rows],'ocr.csv')).pack();install_keys(w)
 def filter_list(*_):
  if mode.get()=='report' or check_task is not None:return
  needle=lower(list_query.get());counts=collections.Counter(lower(h[2]) for h in hits);tree.delete(*tree.get_children())
  for k,n in counts.items():
   if needle in k:tree.insert('','end',iid=k,values=(k,n))
  reorder()
 list_query=tk.StringVar();list_entry=ttk.Entry(sidebar,textvariable=list_query);list_entry.pack(fill='x',before=listframe,pady=(0,5));list_query.trace_add('write',filter_list)
 review_modes=tk.Menu(menus[tr('Проверка')],tearoff=False);menus[tr('Проверка')].add_cascade(label=tr('Режим проверки'),menu=review_modes)
 for key,label in mode_labels.items():review_modes.add_command(label=label,command=lambda k=key:choose_mode(k))
 menus[tr('Проверка')].add_separator()
 section(tr('Проверка'),[(tr('Импорт отчёта ИИ'),ai_report),(tr('Отчёт OCR / CSV'),ocr_review),(tr('Статистика'),stats),(tr('Экспорт ошибок CSV'),error_report)])
 section(tr('Словари'),[(tr('Редактор CUSTOM.DIC'),dictionary_editor)])
 def install_update(path):
  stop_autoplay()
  import updater,sys,subprocess
  if batch_commands:return messagebox.showinfo(tr('Обновление'),tr('Сначала сохраните и закройте пакетную проверку.'))
  if not messagebox.askyesno(tr('Обновление'),tr('Установить доверенное обновление и перезапустить программу?')):return
  if sync() is False:return
  if dirty and not save():return
  try:store(strict=True)
  except OSError as exc:return messagebox.showerror(tr('Обновление'),localized_error(exc))
  try:v,backup=updater.install(path,pathlib.Path(__file__).resolve().parent,USER.parent/'update-backups')
  except Exception as e:return messagebox.showerror(tr('Обновление'),localized_error(e))
  messagebox.showinfo(tr('Обновление'),tr('Установлена версия {0}. Резервная копия: {1}',v,backup))
  shutdown(restart=True)
 def local_update():
  p=filedialog.askopenfilename(filetypes=[('ZIP','*.zip')])
  if p:install_update(p)
 update_inflight=False
 def check_updates(manual=False):
  nonlocal update_inflight
  if closing:return
  if update_inflight:
   if manual:status.set(tr('Обновление уже проверяется'))
   return
  if manual:stop_autoplay()
  import updater,tempfile
  config=USER.parent/'update-url.txt'
  url=config.read_text().strip() if config.exists() else updater.DEFAULT_URL
  if not url:url=updater.DEFAULT_URL
  update_inflight=True;status.set(tr('Проверка обновлений…'))
  future=update_pool.submit(updater.check,url)
  def poll():
   nonlocal update_inflight
   if closing:return
   if report_deciding or warning_open or not future.done():root.after(200,poll);return
   try:m=future.result()
   except Exception as e:
    update_inflight=False;status.set(tr('Не удалось проверить обновления'))
    if manual:messagebox.showerror(tr('Обновление'),localized_error(e))
    return
   if not m:
    update_inflight=False;status.set(tr('Установлена актуальная версия'))
    if manual:messagebox.showinfo(tr('Обновление'),tr('Установлена актуальная версия'))
    return
   stop_autoplay()
   if not messagebox.askyesno(tr('Обновление'),tr('Доступна версия {0}\n{1}\nСкачать?',m['version'],m.get('notes', ''))):
    update_inflight=False;status.set(tr('Обновление'));return
   folder=pathlib.Path(tempfile.mkdtemp());path=folder/'update.zip'
   def download():
    try:updater.download(m,path)
    finally:
     if closing:shutil.rmtree(folder,ignore_errors=True)
   job=update_pool.submit(download);status.set(tr('Скачивание обновления…'))
   def wait_download():
    nonlocal update_inflight
    if closing:return
    if report_deciding or warning_open or not job.done():root.after(200,wait_download);return
    try:job.result();install_update(path)
    except Exception as e:messagebox.showerror(tr('Обновление'),localized_error(e));status.set(tr('Не удалось проверить обновления'))
    finally:update_inflight=False;shutil.rmtree(folder,ignore_errors=True)
   root.after(200,wait_download)
  root.after(200,poll)
 def configure_github():
  from tkinter import simpledialog
  repo=simpledialog.askstring('GitHub',tr('Введите владельца и репозиторий (например owner/spellcheck-with-ai):'),parent=root)
  if not repo:return
  repo=re.sub(r'^https://github\.com/','',repo.strip()).strip('/')
  if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',repo):return messagebox.showerror('GitHub',tr('Нужен адрес owner/repository'))
  USER.parent.mkdir(parents=True,exist_ok=True);(USER.parent/'update-url.txt').write_text('https://github.com/'+repo+'/releases/latest/download/update.json')
  check_updates(True)
 def switch_language(lang,refresh_now=True):
  global LANGUAGE
  nonlocal engine,learned
  stop_autoplay()
  if lang==LANGUAGE:return
  if batch_commands:raise ValueError(tr('Закройте пакетную проверку перед сменой языка'))
  candidate=Engine(lang=lang);engine=candidate;LANGUAGE=lang;language_var.set(lang);learned=sessions.setdefault('learned',{}) if lang=='az' else sessions.setdefault('learned_languages',{}).setdefault(lang,{})
  cache.clear();suggestcache.clear();ignored.clear();skipped.clear();history.clear();redo_history.clear()
  if refresh_now:
   start_check();schedule_store()
   if not check_task:status.set(tr('Язык документа: ')+LANG_NAMES[lang])
 def select_language(lang):
  sync()
  try:switch_language(lang)
  except Exception as exc:language_var.set(LANGUAGE);messagebox.showinfo(tr('Язык'),localized_error(exc))
 def auto_language():
  if not doc:return
  lang=detect_language(doc.text())
  if lang:select_language(lang)
  else:messagebox.showinfo(tr('Язык'),tr('Не удалось уверенно определить язык. Выберите вручную.'))
 def install_dictionary():
  from tkinter import simpledialog
  lang=simpledialog.askstring(tr('Словарь'),tr('Код языка: ru, tr, en или az'),parent=root)
  if not lang or lang not in LANG_NAMES:return
  if batch_commands:return messagebox.showinfo(tr('Словарь'),tr('Закройте пакетную проверку.'))
  aff=filedialog.askopenfilename(title=tr('Файл .aff'),filetypes=[('Hunspell aff','*.aff')]);dic=filedialog.askopenfilename(title=tr('Файл .dic'),filetypes=[('Hunspell dic','*.dic')]) if aff else ''
  if not dic:return
  folder=USER.parent/'dictionaries';folder.mkdir(parents=True,exist_ok=True);name=DICT_NAMES[lang][0]
  if lang=='az':return messagebox.showinfo(tr('Словарь'),tr('Встроенный азербайджанский словарь не заменяется этой командой.'))
  if pathlib.Path(aff).stem!=pathlib.Path(dic).stem:return messagebox.showerror(tr('Словарь'),tr('Имена .aff и .dic должны совпадать'))
  shutil.copy2(aff,folder/(name+'.aff'));shutil.copy2(dic,folder/(name+'.dic'))
  if lang==LANGUAGE:messagebox.showinfo(tr('Словарь'),tr('Словарь сохранён. Перезапустите программу для применения.'))
  else:select_language(lang)
 language_var=tk.StringVar(value=LANGUAGE);lm=tk.Menu(menus[tr('Проверка')],tearoff=False);menus[tr('Проверка')].add_cascade(label=tr('Язык документа'),menu=lm)
 for code,name in LANG_NAMES.items():lm.add_radiobutton(label=name,value=code,variable=language_var,command=lambda c=code:select_language(c))
 lm.add_command(label=tr('Определить автоматически'),command=auto_language)
 menus[tr('Словари')].add_command(label=tr('Установить словарь языка…'),command=install_dictionary)
 def download_dictionary(lang):
  import updater,tempfile
  if batch_commands:return messagebox.showinfo(tr('Словарь'),tr('Сначала закройте пакетную проверку.'))
  if not messagebox.askyesno(tr('Словарь'),tr('Скачать словарь ')+LANG_NAMES[lang]+tr(' из открытого репозитория LibreOffice?')):return
  name=DICT_NAMES[lang][0];url='https://raw.githubusercontent.com/LibreOffice/dictionaries/master/'+name+'/'
  def job():
   return [updater.read_https(url+name+ext,25*1024*1024) for ext in ('.aff','.dic')]
  future=pool.submit(job);status.set(tr('Скачивание словаря ')+LANG_NAMES[lang]+'…')
  def poll():
   if not future.done():root.after(200,poll);return
   try:
    aff,dic=future.result()
    if not re.search(rb'(?m)^SET[ \t]+',aff) or not dic.splitlines()[0].strip().isdigit():raise ValueError(tr('Неподходящий формат словаря'))
    folder=USER.parent/'dictionaries';folder.mkdir(parents=True,exist_ok=True)
    for data,ext in [(aff,'.aff'),(dic,'.dic')]:
     dst=folder/(name+ext);tmp=dst.with_suffix(ext+'.tmp');tmp.write_bytes(data);tmp.replace(dst)
    (folder/(name+'-source.txt')).write_text('Source: https://github.com/LibreOffice/dictionaries/tree/master/'+name+'\nCheck the source folder for the dictionary license and attribution.\n')
    if lang==LANGUAGE:messagebox.showinfo(tr('Словарь'),tr('Скачан. Перезапустите программу для применения.'))
    else:select_language(lang)
   except Exception as exc:messagebox.showerror(tr('Словарь'),localized_error(exc));status.set(tr('Словарь не скачан'))
  root.after(200,poll)
 menus[tr('Словари')].add_command(label=tr('Скачать русский словарь'),command=lambda:download_dictionary('ru'))
 menus[tr('Словари')].add_command(label=tr('Скачать турецкий словарь'),command=lambda:download_dictionary('tr'))
 def open_documentation(name=''):
  import subprocess,sys
  path=pathlib.Path(__file__).resolve().parent/'Documentation'/name
  if not path.exists():return messagebox.showinfo(tr('Справка'),tr('Документация находится в полной сборке программы.'))
  if sys.platform=='darwin':subprocess.Popen(['open',str(path)])
  else:subprocess.Popen(['xdg-open',str(path)])
 def copy_prompt(code):
  path=pathlib.Path(__file__).resolve().parent/'Documentation'/'AI Prompts'/(code+'.txt')
  if not path.exists():return messagebox.showinfo(tr('Справка'),tr('Промпт находится в полной сборке программы.'))
  root.clipboard_clear();root.clipboard_append(path.read_text(encoding='utf-8'));status.set(tr('Промпт скопирован'))
 menus[tr('Справка')].add_command(label=tr('Руководство пользователя'),command=lambda:open_documentation('README.txt' if UI_LANGUAGE=='ru' else 'README-'+UI_LANGUAGE+'.txt'))
 menus[tr('Справка')].add_command(label=tr('Шаблон Excel'),command=lambda:open_documentation('Templates/AI_Report_Template.xlsx'))
 prompts=tk.Menu(menus[tr('Справка')],tearoff=False);menus[tr('Справка')].add_cascade(label=tr('Скопировать промпт ИИ'),menu=prompts)
 for code,name in LANG_NAMES.items():prompts.add_command(label=name,command=lambda c=code:copy_prompt(c))
 prompts.add_command(label=tr('Универсальный'),command=lambda:copy_prompt('universal'))
 menus[tr('Справка')].add_command(label=tr('Вся документация'),command=open_documentation)
 menus[tr('Справка')].add_command(label=tr('Лицензии и конфиденциальность'),command=lambda:open_documentation('Legal'))
 section(tr('Справка'),[(tr('Настроить GitHub…'),configure_github),(tr('Проверить обновления'),lambda:check_updates(True)),(tr('Установить из ZIP…'),local_update)])
 def change_ui_language(code):
  stop_autoplay()
  if code==UI_LANGUAGE:return
  if batch_commands:
   messagebox.showinfo(tr('Язык интерфейса'),tr('Сначала закройте пакетную проверку.'));return
  if not messagebox.askyesno(tr('Язык интерфейса'),tr('Применить язык после перезапуска программы?')):return
  if not confirm_close():return
  sessions['ui_language']=code
  try:store(strict=True)
  except OSError as exc:
   sessions['ui_language']=UI_LANGUAGE;messagebox.showerror(tr('Ошибка сохранения'),localized_error(exc));return
  import subprocess,sys
  args=[sys.executable,str(pathlib.Path(__file__).resolve())]+([str(doc.path)] if doc else [])
  shutdown(restart=True)
 ui_menu=tk.Menu(menus[tr('Вид')],tearoff=False);menus[tr('Вид')].add_cascade(label=tr('Язык интерфейса'),menu=ui_menu)
 ui_choice=tk.StringVar(value=UI_LANGUAGE)
 for code,name in LANG_NAMES.items():ui_menu.add_radiobutton(label=name,variable=ui_choice,value=code,command=lambda c=code:(ui_choice.set(UI_LANGUAGE),change_ui_language(c)))
 # Rebuild only the top-level order, retaining every submenu.
 menu.delete(0,'end')
 for name in (tr('Файл'),tr('Правка'),tr('Проверка'),tr('Словари'),tr('Вид'),tr('Справка')):menu.add_cascade(label=name,menu=menus[name])
 install_keys(root)
 status.set(tr('Откройте документ для проверки'))
 auto_updates=tk.BooleanVar(value=bool(sessions.get('auto_updates',(USER.parent/'update-url.txt').exists())))
 def remember_updates():
  sessions['auto_updates']=auto_updates.get();schedule_store()
 menus[tr('Справка')].add_checkbutton(label=tr('Проверять обновления при запуске'),variable=auto_updates,command=remember_updates)
 if auto_updates.get():root.after(1500,check_updates)
 def update_controls():
  if closing:return
  for label in (tr('Сохранить'),tr('Проверить'),tr('Найти и заменить'),'PDF'):
   toolbar[label].state(['!disabled'] if doc and not report_deciding else ['disabled'])
  if not report_deciding:
   for widget in (auto_button,bulk_button):widget.state(['!disabled'] if doc and report and mode.get()=='report' else ['disabled'])
  root.after(250,update_controls)
 update_controls()
 def poll_instance():
  if closing:return
  if instance is not None and not report_deciding:
   for path in instance.requests():
    stop_autoplay();root.deiconify();root.lift()
    if path and pathlib.Path(path).is_file():openfile(path)
  if not closing:root.after(500,poll_instance)
 if instance is not None:root.after(500,poll_instance)
 try:root.mainloop()
 finally:
  if not closing:
   for executor in (pool,update_pool,check_pool,pdf_render_pool,pdf_search_pool):executor.shutdown(wait=False,cancel_futures=True)

def launch():
 instance=None
 try:
  instance=InstanceGuard(USER.parent)
  if not instance.owner:
   path=next((a for a in sys.argv[1:] if not a.startswith('-')),None)
   instance.forward(path);return
  main(instance)
 except Exception as exc:
  import traceback
  try:
   USER.parent.mkdir(parents=True,exist_ok=True)
   with USER.with_name('errors.log').open('a',encoding='utf-8') as log:traceback.print_exc(file=log)
  except OSError:pass
  traceback.print_exc()
  try:
   messagebox.showerror(tr('Ошибка запуска'),localized_error(exc)+'\n\n'+str(USER.with_name('errors.log')))
  except Exception:pass
  raise SystemExit(1)
 finally:
  if instance is not None:instance.close()
if __name__=='__main__':launch()
