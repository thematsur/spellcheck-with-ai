import zipfile, xml.etree.ElementTree as ET, re, posixpath, bisect, unicodedata
HEAD='id original replacement context category reason document_part location action'.split()
S='{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
R='{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
def load_report(path):
 with zipfile.ZipFile(path) as z:
  wb=ET.fromstring(z.read('xl/workbook.xml')); sheet=next((x for x in wb.iter(S+'sheet') if x.get('name')=='REPORT'),None)
  if sheet is None:raise ValueError('Нет листа REPORT')
  rel=next(x for x in ET.fromstring(z.read('xl/_rels/workbook.xml.rels')) if x.get('Id')==sheet.get(R+'id'))
  target=rel.get('Target'); target=target.lstrip('/') if target.startswith('/') else posixpath.normpath('xl/'+target)
  shared=[]
  if 'xl/sharedStrings.xml' in z.namelist():shared=[''.join(t.text or '' for t in x.iter(S+'t')) for x in ET.fromstring(z.read('xl/sharedStrings.xml'))]
  rows=[]; seen=set(); header=False
  for row in ET.fromstring(z.read(target)).iter(S+'row'):
   vals={}
   for c in row.findall(S+'c'):
    col=re.match('[A-Z]+',c.get('r','')).group(); v=c.findtext(S+'v') or ''; typ=c.get('t')
    if c.find(S+'f') is not None:raise ValueError('Формулы не разрешены')
    if typ=='s':v=shared[int(v)]
    elif typ=='inlineStr':v=''.join(t.text or '' for t in c.iter(S+'t'))
    if v:vals[col]=v
   if not vals:continue
   fields=[vals.get(c,'') for c in 'ABCDEFGHI']; n=row.get('r')
   if not header:
    if n!='1' or fields!=HEAD or len(vals)!=9:raise ValueError('Неверные заголовки REPORT')
    header=True;continue
   d=dict(zip(HEAD,fields)); o=d['original']; ctx=d['context']; act=d['action']
   if any(k not in 'ABCDEFGHI' or len(k)!=1 for k in vals) or not d['id'] or d['id'] in seen or not o or ctx.count(o)!=1 or not d['reason'] or d['category'] not in 'spelling grammar punctuation ocr typography consistency fact other'.split() or d['document_part'] not in 'body heading footnote endnote table header footer unknown'.split() or act not in ('replace','delete','review') or bool(d['replacement'])!=(act=='replace'):raise ValueError('Некорректная строка REPORT: '+str(n))
   seen.add(d['id']);rows.append(d)
  if not header:raise ValueError('Пустой REPORT без заголовков')
  return rows

def word_char(c):
 return bool(c) and (c.isalnum() or c=='_' or unicodedata.category(c).startswith('M'))

def find_ranges(doc, needle, kind, text=None, whole=False, inner=0, length=None):
 """Exact ranges, optionally reject word substrings during fallback search."""
 if not needle:return []
 if text is None:text=doc.text()
 starts=doc.starts(); kinds=getattr(doc,'part_kinds',None); result=[]; p=0
 while True:
  a=text.find(needle,p)
  if a<0:break
  p=a+1
  j=bisect.bisect_right(starts,a)-1
  b=a+len(needle)
  if j<0 or b>starts[j]+len(doc.parts[j]):continue
  if kind not in ('unknown',kinds[j] if kinds is not None else 'body'):continue
  if whole:
   if word_char(needle[0]) and a>starts[j] and word_char(text[a-1]):continue
   if word_char(needle[-1]) and b<starts[j]+len(doc.parts[j]) and word_char(text[b]):continue
  start=a+inner
  result.append((start,start+(len(needle) if length is None else length),j+1))
 return result

def whole_range(doc,c,original):
 """Check the actual range, not the boundaries of the Excel excerpt."""
 if not c or len(c)!=3 or not original:return False
 a,b,_=c
 if not isinstance(a,int) or not isinstance(b,int) or not 0<=a<b or b-a!=len(original):return False
 starts=doc.starts();j=bisect.bisect_right(starts,a)-1
 if j<0:return False
 part=doc.parts[j];x=a-starts[j];y=b-starts[j]
 if y>len(part) or part[x:y]!=original:return False
 return not ((x and word_char(original[0]) and word_char(part[x-1])) or
             (y<len(part) and word_char(original[-1]) and word_char(part[y])))

def partial_context_range(doc,c,row):
 """A clipped excerpt may be reviewed manually, but only at its exact,
 independently verified surrounding context. Never use it for bulk edits."""
 if not isinstance(c,(list,tuple)) or len(c)!=3 or not all(isinstance(v,int) for v in c):return False
 a,b,k=c;old=row.get('original','');ctx=row.get('context','')
 if not old or ctx.count(old)!=1 or b-a!=len(old) or whole_range(doc,c,old):return False
 j=k-1;starts=doc.starts();kinds=getattr(doc,'part_kinds',None)
 if not 0<=j<len(starts) or row.get('document_part') not in ('unknown',kinds[j] if kinds is not None else 'body'):return False
 p=doc.parts[j];x,y=a-starts[j],b-starts[j];inner=ctx.index(old)
 pos=x-inner
 if not 0<=x<y<=len(p) or pos<0 or p[pos:pos+len(ctx)]!=ctx:return False
 # The context must actually include the omitted letters at each clipped
 # word boundary, plus enough neighboring text to distinguish an excerpt.
 if x and word_char(p[x-1]) and word_char(old[0]) and not inner:return False
 if y<len(p) and word_char(old[-1]) and word_char(p[y]) and inner+len(old)==len(ctx):return False
 return sum(ch.isalnum() for ch in ctx[:inner]+ctx[inner+len(old):])>=8

def paragraph_number(row):
 """Only explicit, one-based paragraph identifiers, never page/verse or
 footnote numbers. The numbering still has to be calibrated to the DOCX."""
 m=re.fullmatch(r'(?:абз\.?|абзац|paragraph|para\.?|abzas|paragraf)\s*[:№#]?\s*([1-9][0-9]*)',str(row.get('location','')).strip(),re.IGNORECASE)
 return int(m[1]) if m and len(m[1])<=9 else None

def _assign_groups(rows,proposals,occupied):
 """Assign one row to one occurrence. A tied group is assignable only
 when its rows prescribe the same edit and cover the available positions.
 Do not expand a single ambiguous input row into every hit in a book.
 """
 groups={}; cache={}
 for i,candidates in proposals:
  # The caller caches repeated candidate tuples; avoid hashing a large
  # repeated tuple once per input row.
  k0=id(candidates)
  if k0 not in cache:cache[k0]=tuple(c for c in candidates if c[:2] not in occupied)
  c=cache[k0]
  if not c:continue
  r=rows[i];key=(k0,r['original'],r['replacement'],r['action'])
  if key not in groups:groups[key]=[c,[]]
  groups[key][1].append(i)
 claims={}
 for c,ids in groups.values():
  for hit in c:claims[hit[:2]]=claims.get(hit[:2],0)+1
 for c,ids in groups.values():
  if len(ids)!=len(c) or any(claims[h[:2]]!=1 for h in c):continue
  for i,hit in zip(ids,c):
   rows[i]['anchor']=list(hit);occupied.add(hit[:2])

def locate_rows(doc,rows,decisions,keep_positions=False):
 """Resolve report entries before review, never while pressing Enter.
 The original row IDs and decisions are preserved, including old #occ
 entries. Exact whole fragments reserve their positions before fallback.
 Local fallback is limited to a proven paragraph and unclaimed positions;
 a broader fallback must be unambiguous across the document part.
 """
 text=doc.text();starts=doc.starts();kinds=getattr(doc,'part_kinds',None)
 occupied=set();unbound=[];hints={};contexts={};whole={};local={};location_parts={}
 def part_of(a):
  j=bisect.bisect_right(starts,a)-1
  return j+1 if j>=0 and a<=starts[j]+len(doc.parts[j]) else None
 def correct_part(c,r):
  j=c[2]-1
  return 0<=j<len(doc.parts) and (r['document_part']=='unknown' or r['document_part']==(kinds[j] if kinds is not None else 'body'))
 def add_location(r,c):
  # Never use legacy expanded/fallback clones as location evidence.
  if '#occ' in r['id'] or not r.get('location'):return
  key=(r['document_part'],r['location'])
  loc=location_parts.setdefault(key,[set(),0]);loc[0].add(c[2]);loc[1]+=1
 def get_context(r):
  key=(r['original'],r['context'],r['document_part'])
  if key not in contexts:
   raw=tuple(find_ranges(doc,r['context'],r['document_part'],text,
                        inner=r['context'].index(r['original']),length=len(r['original'])))
   exact=tuple(c for c in raw if whole_range(doc,c,r['original']))
   contexts[key]=(raw,exact)
  return contexts[key]
 def get_whole(r):
  k=(r['original'],r['document_part'])
  if k not in whole:whole[k]=tuple(find_ranges(doc,*k,text=text,whole=True))
  return k,whole[k]
 # Keep decisions and valid persisted anchors first. Never relocate a
 # completed row to a different occurrence following an external edit.
 for i in sorted(range(len(rows)),key=lambda i:row_status(rows[i],decisions) in ('pending','skipped')):
  r=rows[i];st=row_status(r,decisions);c=r.get('anchor')
  if st not in ('pending','skipped'):
   if not keep_positions:r['anchor']=None
   elif display_anchor(doc,r,decisions):
    occupied.add(tuple(c[:2]));add_location(r,c)
   continue
  if keep_positions and c:
   part=part_of(c[0])
   if part and correct_part((c[0],c[1],part),r):
    hints[i]=part
    candidate=(c[0],c[1],part)
    if whole_range(doc,candidate,r['original']) and candidate[:2] not in occupied:
     r['anchor']=list(candidate);occupied.add(candidate[:2]);add_location(r,candidate);continue
  r['anchor']=None;unbound.append(i)
 # All exact contextual evidence is considered before fallback, including
 # exact contexts of later rows in an out-of-order Excel file.
 # Numeric location is meaningful only when independent, unique exact
 # excerpts prove that this report uses our paragraph numbering. A stale
 # page number or an externally restructured book must not choose a repeat.
 evidence=set();wrong=False
 for r in rows:
  n=paragraph_number(r)
  if n is None or '#occ' in r['id']:continue
  if sum(ch.isalnum() for ch in r['context'])-sum(ch.isalnum() for ch in r['original'])<8:continue
  raw,_=get_context(r)
  if len(raw)!=1:continue
  if raw[0][2]!=n:wrong=True;break
  evidence.add(n)
 use_numbers=not wrong and len(evidence)>=3
 numbered=[];numbered_cache={};exact_proposals=[];partial_proposals=[];fallback=[]
 for i in unbound:
  r=rows[i]
  if '#occ' in r['id']:
   if i in hints:fallback.append(i)
   continue
  raw,exact=get_context(r)
  n=paragraph_number(r) if use_numbers else None
  if n is not None:
   key=(r['context'],r['original'],r['document_part'],n)
   if key not in numbered_cache:
    numbered_cache[key]=tuple(c for c in raw if c[2]==n and (whole_range(doc,c,r['original']) or partial_context_range(doc,c,r)))
   here=numbered_cache[key]
   if len(here)==1 and (i not in hints or hints[i]==n):
    numbered.append((i,here));continue
   # Once numbering is verified, an exact excerpt only in a different
   # paragraph, or several excerpts in the target, is not proof of the
   # intended occurrence. Do not fall back to an arbitrary repeat.
   if raw:continue
   if not 1<=n<=len(starts) or not correct_part((0,0,n),r):continue
   if i in hints and hints[i]!=n:continue
   hints[i]=n
   fallback.append(i);continue
  if exact:exact_proposals.append((i,exact))
  elif len(raw)==1 and partial_context_range(doc,raw[0],r):
   partial_proposals.append((i,raw))
  else:
   parts={c[2] for c in raw}
   if len(parts)==1:hints.setdefault(i,next(iter(parts)))
   fallback.append(i)
 _assign_groups(rows,numbered,occupied)
 _assign_groups(rows,exact_proposals,occupied)
 _assign_groups(rows,partial_proposals,occupied)
 for i,_ in numbered+exact_proposals+partial_proposals:
  c=rows[i].get('anchor')
  if c:add_location(rows[i],c)
 # A row that already has an exact context but could not be assigned
 # remains unresolved; do not substitute an unrelated occurrence.
 scoped=[];global_=[]
 for i in fallback:
  r=rows[i];key=(r['document_part'],r.get('location'))
  if i not in hints:
   p,n=location_parts.get(key,(set(),0))
   if len(p)==1 and n>=2:hints[i]=next(iter(p))
  k,candidates=get_whole(r)
  if i in hints:
   h=(k,hints[i])
   if h not in local:local[h]=tuple(c for c in candidates if c[2]==hints[i])
   scoped.append((i,local[h]))
  elif '#occ' not in r['id']:global_.append((i,candidates))
 _assign_groups(rows,scoped,occupied)
 _assign_groups(rows,global_,occupied)
 return rows

def order_rows(doc,rows,decisions):
 """Keep a stable book order during review; unresolved rows go last.
 Deliberate deletion decisions keep their zero-width position.
 """
 def key(item):
  i,r=item;c=r.get('anchor');st=row_status(r,decisions)
  if display_anchor(doc,r,decisions) or (c and c[0]==c[1] and st=='accepted' and r.get('applied_text')==''):
   return (0,c[0],c[1],i)
  return (1,0,0,i)
 return [r for _,r in sorted(enumerate(rows),key=key)]

def matches(doc,row):
 text=doc.text()
 raw=find_ranges(doc,row['context'],row['document_part'],text,
                 inner=row['context'].index(row['original']),length=len(row['original']))
 exact=[c for c in raw if whole_range(doc,c,row['original'])]
 return exact or find_ranges(doc,row['original'],row['document_part'],text,whole=True)

def expand_rows(doc,rows,old_decisions):
 out=[dict(r,anchor=None) for r in rows]
 decisions={r['id']:old_decisions[r['id']] for r in out if r['id'] in old_decisions}
 locate_rows(doc,out,decisions)
 return order_rows(doc,out,decisions),decisions

def restore_rows(doc,stored,same):
 """Migrate progress without dropping or combining any saved row/decision."""
 rows=[dict(r) for r in stored['rows']]
 decisions=dict(stored.get('decisions',{}))
 cursor=stored.get('index',0)
 selected=rows[cursor]['id'] if isinstance(cursor,int) and 0<=cursor<len(rows) else None
 if same and stored.get('anchor_version',0)>=4:
  # A current session is already in stable book order.
  return rows,decisions,cursor if selected is not None else 0
 locate_rows(doc,rows,decisions,keep_positions=same)
 rows=order_rows(doc,rows,decisions)
 start=next((i for i,r in enumerate(rows) if r['id']==selected),None)
 if start is None:start=next((i for i,r in enumerate(rows) if row_status(r,decisions)=='pending'),0)
 return rows,decisions,start

def anchored_match(doc,row):
 c=row.get('anchor')
 if whole_range(doc,c,row['original']) or partial_context_range(doc,c,row):return [tuple(c)]
 return []

def shift_rows(rows,a,b,old,new,doc,decisions):
 """Move existing positions, never reassign an occurrence to another word.
 Reduce a replacement to its actual changed interval so unchanged portions
 of overlapping review ranges survive (including same-length edits).
 Keep a mapped, non-matching range for genuinely changed rows: it must
 not be guessed from another occurrence and can be restored by undo.
 """
 delta=len(new)-len(old)
 if old==new:return
 raw_a,raw_b=a,b
 prefix=0
 while prefix<min(len(old),len(new)) and old[prefix]==new[prefix]:prefix+=1
 suffix=0
 while suffix<min(len(old)-prefix,len(new)-prefix) and old[-1-suffix]==new[-1-suffix]:suffix+=1
 a+=prefix;b-=suffix
 # True changed range [a,b) maps to [a,b+delta).
 end=b+delta
 structural='\n' in old or '\n' in new
 starts=doc.starts() if structural else None
 for r in rows:
  c=r.get('anchor')
  if not c:continue
  x,y,part=c
  if x>=b:
   if delta==0 and not structural:continue
   x,y=x+delta,y+delta
  elif y<=a:continue
  else:
   old_x,old_y=x,y
   expected=anchor_text(r,decisions)
   x=x if x<a else a
   y=max(x,y+delta if y>=b else end)
   # Preserve an intact fragment inside this very edit, never search
   # outside the original replacement. Multiple possible occurrences
   # are not relocated. Positions unaffected by the actual edit use
   # the fast paths above.
   if expected and raw_a<=old_x<old_y<=raw_b and len(old)+len(new)<=8192:
    k=old.find(expected);n=new.find(expected)
    if k==old_x-raw_a and old.find(expected,k+1)<0 and n>=0 and new.find(expected,n+1)<0:
     x=raw_a+n;y=x+len(expected)
    else:y=x
   elif not expected or old_x>=a and old_y<=b or doc.slice_text(x,y)!=expected:
    y=x
  if structural:part=bisect.bisect_right(starts,x)
  r['anchor']=[x,y,part]

def recover_legacy_rows(doc,rows,decisions):
 before=sum(bool(anchored_match(doc,r)) for r in rows if row_status(r,decisions) in ('pending','skipped'))
 locate_rows(doc,rows,decisions,keep_positions=True)
 after=sum(bool(anchored_match(doc,r)) for r in rows if row_status(r,decisions) in ('pending','skipped'))
 return max(0,after-before)

# A report anchor uses Python character offsets, independent of visual wrapping.
def row_status(row, decisions):
 return decisions.get(row['id'], 'pending')

def anchor_text(row, decisions):
 return row.get('applied_text') if row_status(row,decisions)=='accepted' else row['original']

def display_anchor(doc,row,decisions):
 c=row.get('anchor'); expected=anchor_text(row,decisions)
 if c and expected and 0<=c[0]<c[1] and c[1]-c[0]==len(expected) and doc.slice_text(c[0],c[1])==expected and (row_status(row,decisions) not in ('pending','skipped') or anchored_match(doc,row)):
  return (c[0],c[1])
 return None

class HighlightIndex:
 """Sorted interval index. Prefix max end includes overlapping/long fragments."""
 def __init__(self, doc, rows, decisions):
  import bisect
  self.entries=sorted((a,b,i,row_status(row,decisions)) for i,row in enumerate(rows)
                      for a,b in [display_anchor(doc,row,decisions) or (0,0)] if a<b)
  self.starts=[e[0] for e in self.entries]; self.positions={e[2]:i for i,e in enumerate(self.entries)}; self.ends=[]; end=0
  for _,b,_,_ in self.entries:
   end=max(end,b);self.ends.append(end)
 def set_status(self,index,status):
  pos=self.positions.get(index)
  if pos is not None:
   a,b,i,_=self.entries[pos];self.entries[pos]=(a,b,i,status)
 def between(self,lo,hi):
  import bisect
  left=bisect.bisect_right(self.ends,lo)
  right=bisect.bisect_left(self.starts,hi)
  return [e for e in self.entries[left:right] if e[1]>lo]

def next_pending(rows,decisions,index):
 # Skip is a real, saved decision. Skipped rows remain manually navigable.
 n=len(rows)
 for j in range(1,n+1):
  i=(index+j)%n
  if row_status(rows[i],decisions)=='pending':return i
 return index

def filter_status(status,filter_value):
 return filter_value=='Все' or status in {
  'Необработанные':('pending','skipped'),'Исправленные':('accepted',),
  'Отклонённые':('rejected',),'Пропущенные':('skipped',)
 }.get(filter_value,())

def review_counts(rows,decisions):
 """Count current report rows only, not stale IDs from older imports."""
 from collections import Counter
 return Counter(row_status(r,decisions) for r in rows)

def next_review(rows,decisions,index,include_skipped=False):
 """Move forward past decided rows; wrap only to an item still needing review."""
 n=len(rows)
 if not n:return None
 statuses=('skipped','pending') if include_skipped else ('pending',)
 for status in statuses:
  for j in range(1,n):
   i=(index+j)%n
   if row_status(rows[i],decisions)==status:return i
 return None

def next_filtered_review(rows,decisions,index,filter_value):
 """Next eligible row in the selected set; never navigate outside that set.

 'Все' preserves the normal pending-first workflow. In unresolved filters,
 deferred (skipped) rows are reviewable in their original list order.
 The just-processed item is excluded even if Skip leaves it visible.
 """
 n=len(rows)
 if not n:return None
 for step in range(1,n):
  i=(index+step)%n
  status=row_status(rows[i],decisions)
  if filter_value=='Все':
   if status=='pending':return i
  elif status in ('pending','skipped') and filter_status(status,filter_value):
   return i
 return None

def next_auto_pending(rows,decisions,index,filter_value,include_current=True):
 """Automatic playback never revisits deferred rows or crosses a filter."""
 if filter_value not in ('Все','Необработанные') or not rows:return None
 n=len(rows);index=index if isinstance(index,int) and 0<=index<n else 0
 for step in range(0 if include_current else 1,n):
  i=(index+step)%n
  if row_status(rows[i],decisions)=='pending':return i
 return None

def auto_decision(doc,row,decisions):
 if row_status(row,decisions)!='pending':return None,'Пауза: ошибка исправления.'
 if row.get('action')=='review':return 'skipped',None
 if not anchored_match(doc,row):return None,'Пауза: фрагмент не найден или изменён.'
 if not whole_range(doc,row.get('anchor'),row['original']):return None,'Пауза: проверьте замену.'
 action=row.get('action');v=row.get('replacement')
 if action not in ('replace','delete') or not isinstance(v,str) or '\n' in v or '\r' in v or v==row.get('original') or (action=='delete' and v) or (action=='replace' and not v):
  return None,'Пауза: проверьте замену.'
 return 'accepted',None

# A concrete replacement may be grammatical or stylistic as well as OCR.
# Fact checks are explicitly reserved for human review in our report prompts.
# The report has no calibrated confidence score.
BULK_CATEGORIES=frozenset(('spelling','ocr','punctuation','typography','grammar','consistency','other'))
_XML_SPACE='{http://www.w3.org/XML/1998/namespace}space'
_W='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'

def _bulk_protected(para):
 """Zero-width Word content cannot be crossed by a bulk edit."""
 positions=[];offset=0;unsafe=False
 sensitive={'footnoteReference','endnoteReference','bookmarkStart','bookmarkEnd',
            'commentRangeStart','commentRangeEnd','commentReference','drawing',
            'object','tab','br','cr','sym','noBreakHyphen','softHyphen'}
 complex_tags={'fldChar','fldSimple','instrText','ins','del','moveFrom','moveTo','sdt','customXml'}
 def walk(el):
  nonlocal offset,unsafe
  for child in el:
   tag=child.tag
   if tag==_W+'p':positions.append(offset);continue
   if tag==_W+'t':offset+=len(child.text or '')
   elif tag.startswith(_W):
    local=tag[len(_W):]
    if local in complex_tags:unsafe=True
    if local in sensitive:positions.append(offset)
    walk(child)
   else:walk(child)
 walk(para)
 return unsafe,positions

def _bulk_original_contexts(doc,rows,decisions):
 """Reconstruct context before accepted report edits, using only verified
 current anchors. Never relocate a row or infer an unrecorded edit."""
 groups={};starts=doc.starts()
 for r in rows:
  if row_status(r,decisions)!='accepted':continue
  c=r.get('anchor');v=r.get('applied_text');old=r.get('original')
  if not c or len(c)!=3 or not v or not old or not display_anchor(doc,r,decisions):continue
  a,b,k=c;j=k-1
  if not 0<=j<len(starts) or not starts[j]<=a<b<=starts[j]+len(doc.parts[j]):continue
  if any(ch in old+v for ch in ('\n','\r','\t','\x00')):continue
  groups.setdefault(j,[]).append((a-starts[j],b-starts[j],old))
 result={}
 for j,spans in groups.items():
  source=doc.parts[j];chunks=[];ends=[];shifts=[0];last=0
  for a,b,old in sorted(spans):
   if a<last:break # conflicting historical anchors: do not reconstruct
   chunks.extend((source[last:a],old));last=b;ends.append(b)
   shifts.append(shifts[-1]+len(old)-(b-a))
  else:result[j]=(''.join(chunks)+source[last:],ends,shifts)
 return result

def _bulk_partial_context(text,x,y,ctx,old):
 """Return a still-verbatim context window around the precise anchored word.
 Require corroborating neighboring text (not just a space or punctuation).
 An outer word may have been edited; do not use a truncated word as evidence."""
 k=ctx.index(old);left=ctx[:k];right=ctx[k+len(old):]
 l=0
 while l<min(len(left),x) and left[-1-l]==text[x-1-l]:l+=1
 r=0
 while r<min(len(right),len(text)-y) and right[r]==text[y+r]:r+=1
 while l and l<len(left) and word_char(left[-l-1]) and word_char(left[-l]):l-=1
 while r and r<len(right) and word_char(right[r-1]) and word_char(right[r]):r-=1
 ltext=left[-l:] if l else '';rtext=right[:r]
 if sum(ch.isalnum() for ch in ltext+rtext)<4:return None
 # Whole neighboring token evidence rather than a suffix inside a word.
 if l and x>l and word_char(text[x-l-1]) and word_char(text[x-l]):return None
 if r and y+r<len(text) and word_char(text[y+r-1]) and word_char(text[y+r]):return None
 return ltext+old+rtext,l

def plan_bulk_edits(doc,rows,decisions):
 """Only pending, concrete replacements with independently verified context
 and one verified, non-overlapping anchor. Never expand to other occurrences.
 Decisions made by the user (including skips) are never touched."""
 starts=doc.starts();kinds=getattr(doc,'part_kinds',None)
 occupied=[];candidates={};protected={};originals=None;full_text=None;partial_hits={}
 for i,r in enumerate(rows):
  c=r.get('anchor')
  if not isinstance(c,(list,tuple)) or len(c)!=3 or not all(isinstance(x,int) for x in c):continue
  a,b,part=c
  if 0<=a<b:occupied.append((a,b,i))
  if row_status(r,decisions)!='pending' or r.get('category') not in BULK_CATEGORIES or r.get('action')!='replace' or '#occ' in r['id']:continue
  old=r.get('original');v=r.get('replacement');ctx=r.get('context')
  if not isinstance(old,str) or not old or not isinstance(v,str) or not v.strip() or old==v or not isinstance(ctx,str) or ctx.count(old)!=1:continue
  if any(ch in old+v for ch in ('\n','\r','\t','\x00')):continue
  if not whole_range(doc,c,old):continue
  j=bisect.bisect_right(starts,a)-1
  if j<0 or part!=j+1:continue
  if r.get('document_part')!='unknown' and r.get('document_part')!=(kinds[j] if kinds is not None else 'body'):continue
  text=doc.parts[j];x,y=a-starts[j],b-starts[j]
  # First accept exact original context at the existing anchor. If prior
  # corrections changed the surrounding words, reconstruct only verified
  # accepted edits; alternatively a unique remaining contextual excerpt
  # may independently confirm this same range. Do not guess new anchors.
  pos=x-ctx.index(old)
  if pos<0 or text[pos:pos+len(ctx)]!=ctx:
   if originals is None:originals=_bulk_original_contexts(doc,rows,decisions)
   confirmed=False
   if j in originals:
    source,ends,shifts=originals[j]
    sx=x+shifts[bisect.bisect_right(ends,x)]
    p=sx-ctx.index(old)
    confirmed=p>=0 and source[p:p+len(ctx)]==ctx
   if not confirmed:
    partial=_bulk_partial_context(text,x,y,ctx,old)
    if partial is None:continue
    needle,inner=partial;key=(needle,inner,old,r['document_part'])
    if key not in partial_hits:
     if full_text is None:full_text=doc.text()
     hits=find_ranges(doc,needle,r['document_part'],full_text,inner=inner,length=len(old))
     valid=[q for q in hits if whole_range(doc,q,old)]
     partial_hits[key]=valid[0] if len(valid)==1 else None
    if partial_hits[key]!=(a,b,part):continue
  if (x and word_char(text[x-1]) and word_char(v[0])) or (y<len(text) and word_char(text[y]) and word_char(v[-1])):continue
  if getattr(doc,'xml',None) is not None:
   if j not in protected:protected[j]=_bulk_protected(doc.paras[j])
   unsafe,marks=protected[j]
   k=bisect.bisect_right(marks,x)
   if unsafe or (k<len(marks) and marks[k]<y):continue
  candidates[i]=(a,b,j,i,v)
 # Include manual/decided rows in the conflict checks; do not destroy
 # an overlapping human-review fragment or choose among conflicting edits.
 conflicts=set();max_end=-1;owner=None
 for a,b,i in sorted(occupied):
  if a<max_end:conflicts.update((i,owner))
  if b>max_end:max_end=b;owner=i
 return sorted(e for i,e in candidates.items() if i not in conflicts)

class BulkPatch:
 """Sparse before/after transaction; not a copy of the entire DOCX.
 Planning is read-only. Applying uses one pass over affected paragraphs,
 one anchor remap, and no per-correction UI work or save."""
 def __init__(self,doc,rows,decisions,skipped):
  self.edits=plan_bulk_edits(doc,rows,decisions)
  self.parts=[];self.nodes=[];self.before=[];self.after=[]
  self.decisions_before=dict(decisions);self.decisions_after=dict(decisions)
  self.skipped_before=set(skipped);self.skipped_after=set(skipped)
  if not self.edits:return
  starts=doc.starts();groups={}
  for e in self.edits:groups.setdefault(e[2],[]).append(e)
  for j,edits in groups.items():
   original=doc.parts[j];base=starts[j];pieces=[];last=0
   for a,b,_,_,v in edits:
    pieces.extend((original[last:a-base],v));last=b-base
   new=''.join(pieces)+original[last:]
   self.parts.append((j,original,new))
   if getattr(doc,'xml',None) is None:continue
   # Match Document.replace's allocation of replacement text across
   # existing runs without adding/removing XML nodes or copying the tree.
   ns=doc.nodes[j];old=[n.text or '' for n in ns];ends=[];off=0
   for t in old:off+=len(t);ends.append(off)
   if off!=len(original):raise ValueError('Bulk text projection mismatch')
   values={}
   for a,b,_,_,v in reversed(edits):
    x,y=a-base,b-base;consumed=0
    first=bisect.bisect_right(ends,x)
    for k in range(first,len(old)):
     off=0 if k==0 else ends[k-1];end=ends[k]
     if off>=y:break
     if end<=x or not old[k]:continue
     start=max(0,x-off);stop=min(len(old[k]),y-off)
     take=len(v)-consumed if end>=y else min(len(v)-consumed,max(0,stop-start))
     t=values.get(k,old[k]);values[k]=t[:start]+v[consumed:consumed+take]+t[stop:];consumed+=take
    if consumed!=len(v):raise ValueError('Bulk run replacement mismatch')
   if ''.join(values.get(k,t) for k,t in enumerate(old))!=new:raise ValueError('Bulk text verification failed')
   for k,t in values.items():
    n=ns[k]
    if n.text!=t or n.get(_XML_SPACE)!='preserve':
     self.nodes.append((j,k,n.text,n.get(_XML_SPACE),t,'preserve'))
  ends=[e[1] for e in self.edits];lefts=[e[0] for e in self.edits];sums=[0]
  for a,b,_,_,v in self.edits:sums.append(sums[-1]+len(v)-(b-a))
  def shift(x):return x+sums[bisect.bisect_right(ends,x)]
  def mapped(a,b):
   k=bisect.bisect_right(ends,a)
   if k<len(lefts) and lefts[k]<b:return None
   return shift(a),shift(b)
  chosen={i:(shift(a),len(v),j,v) for a,b,j,i,v in self.edits}
  for i,r in enumerate(rows):
   c=r.get('anchor');applied=r.get('applied_text');has='applied_text' in r
   self.before.append((tuple(c) if c is not None else None,has,applied))
   if i in chosen:
    a,l,j,v=chosen[i];self.after.append(((a,a+l,j+1),True,v));self.decisions_after[r['id']]='accepted'
   elif c and len(c)==3 and all(isinstance(x,int) for x in c):
    m=mapped(c[0],c[1]);self.after.append(((m[0],m[1],c[2]) if m else None,has,applied))
   else:self.after.append((tuple(c) if c is not None else None,has,applied))
  self.skipped_after={(m[0],w) for a,w in skipped
                     for m in [mapped(a,a+len(w[4:] if w.startswith('ocr:') else w))] if m}

 def apply(self,doc,rows,decisions,skipped,forward=True):
  if not self.edits:return
  before,after=(self.before,self.after) if forward else (self.after,self.before)
  expected,target=(self.decisions_before,self.decisions_after) if forward else (self.decisions_after,self.decisions_before)
  if len(rows)!=len(before) or decisions!=expected:raise ValueError('Bulk report changed')
  for r,(c,has,v) in zip(rows,before):
   if (tuple(r['anchor']) if r.get('anchor') is not None else None)!=c or ('applied_text' in r)!=has or r.get('applied_text')!=v:raise ValueError('Bulk anchors changed')
  for j,old,new in self.parts:
   if doc.parts[j]!=(old if forward else new):raise ValueError('Bulk document changed')
  for j,k,old,ospace,new,nspace in self.nodes:
   n=doc.nodes[j][k]
   expected_text,expected_space=(old,ospace) if forward else (new,nspace)
   # XML serialization round-trips an empty w:t as None.
   if (n.text or '',n.get(_XML_SPACE))!=(expected_text or '',expected_space):raise ValueError('Bulk Word runs changed')
  for j,old,new in self.parts:doc.parts[j]=new if forward else old
  for j,k,old,ospace,new,nspace in self.nodes:
   n=doc.nodes[j][k];n.text,space=(new,nspace) if forward else (old,ospace)
   if space is None:n.attrib.pop(_XML_SPACE,None)
   else:n.set(_XML_SPACE,space)
  doc._starts=None
  for r,(c,has,v) in zip(rows,after):
   r['anchor']=list(c) if c is not None else None
   if has:r['applied_text']=v
   else:r.pop('applied_text',None)
  decisions.clear();decisions.update(target)
  skipped.clear();skipped.update(self.skipped_after if forward else self.skipped_before)
