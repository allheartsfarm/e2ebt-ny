"""Local case files. No network, signatures, submission or automatic chat ingestion."""
from pathlib import Path
import os,re,json,hashlib,sys,datetime,uuid,zipfile
import fitz
from collections import Counter
ROOT=Path(os.getenv('CASE_HOME',str(Path.home()/'.e2ebt-documents')))
def check(value):
    if not re.fullmatch('[a-zA-Z0-9_-]{1,70}',value): raise ValueError('Use an opaque local ID')
    return value
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,obj):
    tmp=p.with_suffix('.'+uuid.uuid4().hex)
    tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2));os.replace(tmp,p)
def read(p,default):return json.loads(p.read_text()) if p.exists() else default
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def case(person):
    os.umask(0o077);p=ROOT/check(person);p.mkdir(parents=True,exist_ok=True);(p/'input').mkdir(exist_ok=True);return p
def profile(p):
    values={}
    for event in read(p/'history.json',[]):
        if event['status']=='confirmed':values[event['key']]=event['value']
        if event['status'] in ('withdrawn','conflict','skip'):values.pop(event['key'],None)
    return values
def answer(p,item):
    k=check(item['key']);source=item.get('source','').strip()
    if k=='mailing' and '@' in str(item.get('value','')):raise ValueError('Need separate postal address')
    if not source:raise ValueError('Source required')
    log=read(p/'history.json',[]);old=profile(p).get(k);v=item.get('value')
    status=item.get('status','proposed')
    if status not in ('confirmed','proposed','withdrawn','skip'):raise ValueError('Bad status')
    if status in ('confirmed','proposed') and (not isinstance(v,str) or not v.strip() or len(v)>1000):raise ValueError('Expected nonempty text')
    latest=next((x for x in reversed(log) if x['key']==k),{})
    if (old and old!=v or latest.get('status')=='conflict') and status in ('confirmed','proposed') and item.get('replace') is not True:status='conflict'
    if status=='withdrawn':
        for record in log:
            if record['key']==k:record['value']=None
        v=None
    log.append(dict(key=k,source=source,at=now(),value=v,status=status))
    dump(p/'history.json',log)
    dump(p/'current.json',profile(p))
    (p/'latest.json').unlink(missing_ok=True)
    return status
def scan(p):
    result=[];seen=set()
    for f in sorted((p/'input').glob('*.pdf')):
        if f.is_symlink():raise ValueError('Use a local original')
        sha=digest(f)
        if sha in seen:continue
        seen.add(sha)
        try:
            with fitz.open(f) as d:
                if d.needs_pass:raise ValueError('Locked')
                widgets=[dict(page=i+1,name=w.field_name,kind=w.field_type_string,occupied=bool(w.field_value and w.field_value!='Off'),rect=list(w.rect)) for i,page in enumerate(d) for w in page.widgets()]
                result.append(dict(file=f.name,sha=sha,pages=len(d),fields=widgets))
        except Exception as ex:result.append(dict(file=f.name,sha=sha,error=str(ex)))
    dump(p/'inventory.json',result);return result
def discover_inputs(p):
    from discover import discover, preview
    known = {s["sha"]: s for s in read(Path(__file__).with_name("maps.example.json"), [])}
    candidates, errors = [], []
    out = p/("review-"+uuid.uuid4().hex[:10])
    out.mkdir(mode=0o700)
    for entry in scan(p):
        try:
            if "error" in entry:
                raise ValueError(entry["error"])
            path = p/"input"/entry["file"]
            if path.is_symlink() or path.resolve().parent != (p/"input").resolve():
                raise ValueError("Unexpected source path")
            spec = known.get(entry["sha"])
            if spec:
                spec = dict(spec, file=path.name, reviewedBlank=False)
            else:
                spec = discover(path, entry["sha"])
            preview(path,spec,out/(check(spec["id"])+".pdf"))
            candidates.append(spec)
        except Exception as exc:
            errors.append({"file":entry["file"],"error":str(exc)})
    dump(out/"candidates.json",candidates)
    dump(out/"errors.json",errors)
    return out


def approve(p, directory, ids):
    if not ids:
        raise ValueError("Select reviewed forms by ID")
    source = p/check(directory)
    if source.is_symlink() or not source.name.startswith("review-"):
        raise ValueError("Expected a review directory")
    candidates = {s["id"]:s for s in read(source/"candidates.json",[])}
    maps = {s["id"]:s for s in read(p/"maps.json",[])}
    for key in ids:
        spec = candidates[check(key)]
        path = p/"input"/spec["file"]
        if path.resolve().parent!=(p/"input").resolve() or path.is_symlink() or digest(path)!=spec["sha"]:
            raise ValueError("Blank changed")
        if not spec["fields"]:
            raise ValueError("No mapped fields")
        maps[key] = dict(spec,reviewedBlank=True)
    dump(p/"maps.json",list(maps.values()))


def selected(p,names):
    specs=read(p/'maps.json',[])
    if names:
        unknown=set(names)-{s['id'] for s in specs}
        if unknown:raise ValueError('Unmapped form '+str(unknown))
    return [s for s in specs if not names or s['id'] in names]
def next_question(p,names):
    v=profile(p);last={i['key']:i for i in read(p/'history.json',[])}
    for s in selected(p,names):
        for k,q in s.get('questions',{}).items():
            if k in v or last.get(k,{}).get('status')=='skip':continue
            return dict(form=s['id'],key=k,question=q,choices=['Answer privately','Skip'],sourceRequired=True)
    return dict(question=None,review='Inspect remaining unticked boxes and unmapped sections with the appropriate person.')
def fill(p,s,values,dest):
    f=p/'input'/s['file']
    if f.is_symlink() or f.resolve().parent!=(p/'input').resolve() or digest(f)!=s['sha'] or s.get('reviewedBlank') is not True:raise ValueError('Source needs review')
    d=fitz.open(f)
    if d.needs_pass or not d.is_pdf or d.get_sigflags()>0 and any(w.field_type==6 and w.field_value for pg in d for w in pg.widgets()):raise ValueError('Locked or signed')
    if any((w.field_value or '').strip() not in ('','Off') for pg in d for w in pg.widgets()):raise ValueError('Existing answers require a separate review')
    report=[]
    for field in s['fields']:
        key=field['key'];v=values.get(key)
        if not v:continue
        if field.get('owner')!='applicant' or field.get('kind')!='text' or re.search(r'signature|witness|attest|authorize|certify|provider|worker|diagnos|consent',field.get('widget','')+' '+key,re.I):raise ValueError('Protected field')
        if not 1<=field['page']<=len(d):raise ValueError('Invalid page')
        pg=d[field['page']-1]
        if 'widget' in field:
            hits=[w for w in pg.widgets() if w.field_name==field['widget']]
            if len(hits)!=1 or hits[0].field_type!=7 or hits[0].field_flags&1:raise ValueError('Field mismatch')
            w=hits[0];rect=w.rect
            from discover import PROTECTED
            # This edition includes the agency name and page warning in the name tooltip.
            label=w.field_label or ''
            if (s['sha']=='b583ad50d4cd1da06cb4b409949641da050ebcc913a9a8197b3df8eedd85753f'
                and field['page']==3 and key=='name'
                and w.field_name=='form1[0].BodyPage3[0].Name_FLD[0]'):
                label=label.split('GENERAL INFORMATION')[-1]
            if PROTECTED.search(label):raise ValueError('Protected field label')
            if w.text_maxlen and len(v)>w.text_maxlen:raise ValueError('Too long')
        else:rect=fitz.Rect(field['rect'])
        if not pg.rect.contains(rect) or rect.is_empty:raise ValueError('Bad rectangle')
        size=min(10,rect.height*.69,(rect.width-5)/max(fitz.get_text_length(v,fontsize=1),.1))
        if size<6.5 or '\n' in v or any(ord(c)>255 for c in v):raise ValueError('Review typography for '+key)
        if 'widget' in field:
            w.text_font='Helv';w.text_fontsize=size;w.field_value=v;w.update()
        else:pg.insert_text((rect.x0+1,rect.y1-2),v,fontsize=size,color=(.05,.19,.39))
        report.append([field['page'],key])
    if not report:raise ValueError('No confirmed values')
    d.save(dest,garbage=0,deflate=True);d.close()
    with fitz.open(dest) as test:
        for page,key in report:
            if values[key] not in test[page-1].get_text():raise ValueError('Readback failed '+key)
    return report
def build(p,names=()):
    specs=selected(p,names);v=profile(p);out=p/('drafts-'+uuid.uuid4().hex[:10]);out.mkdir()
    log=[];bundle=fitz.open()
    for s in specs:
        target=out/(check(s['id'])+'.pdf')
        record=dict(form=s['id'],review=s.get('review',''),unanswered=[k for k in s.get('questions',{}) if k not in v])
        try:
            record['filled']=fill(p,s,v,target)
            with fitz.open(target) as pdf:
                pdf.bake(annots=True,widgets=True)
                record['pages']=len(pdf);record['start']=len(bundle)+2;bundle.insert_pdf(pdf)
        except Exception as ex:
            record['error']=str(ex);target.unlink(missing_ok=True)
        log.append(record)
    if len(bundle):
        cover=bundle.new_page(pno=0,width=612,height=792)
        cover.insert_text((34,53),'Private review packet',fontsize=23)
        cover.insert_text((34,78),'Drafts only. Separate recipients. Do not send the whole packet to any organization.',fontsize=10)
        cover.insert_text((34,96),'Confirm names, contact details and eligibility. Leave signatures and professional sections for review.',fontsize=9)
        y=129
        for e in log:
            if 'error' in e:continue
            if y>730:break
            cover.insert_text((34,y),str(e['start'])+'    '+e['form'],fontsize=11)
            cover.insert_text((50,y+14),e['review'][:100],fontsize=8)
            cover.insert_link(dict(kind=fitz.LINK_GOTO,from_=fitz.Rect(30,y-12,570,y+16),**{'from':fitz.Rect(30,y-12,570,y+16),'page':e['start']-1,'to':fitz.Point(0,0)}))
            y+=38
        bundle.save(out/'Review-packet.pdf',deflate=True,garbage=3)
    dump(out/'review.json',log)
    with zipfile.ZipFile(out/'Individual-drafts.zip','w',zipfile.ZIP_DEFLATED) as z:
        for f in out.glob('*.pdf'):
            if f.name!='Review-packet.pdf':z.write(f,f.name)
        z.write(out/'review.json','review.json')
    dump(p/'latest.json',dict(directory=out.name,updated=now()));return out
if __name__=='__main__':
    op,person,*ids=sys.argv[1:];p=case(person)
    if op=='discover':print(discover_inputs(p))
    elif op=='approve':approve(p,ids[0],ids[1:])
    elif op=='documents':
        from documents import generate
        print(generate(p,profile(p),ids))
    elif op=='ask-document':
        from documents import DOCUMENTS
        answered=profile(p)
        last={item['key']:item['status'] for item in read(p/'history.json',[])}
        print(json.dumps(next((dict(key=k,question=q) for k,q in DOCUMENTS[ids[0]][1]
                               if k not in answered and last.get(k)!='skip'),None)))
    elif op=='scan':print(len(scan(p)))
    elif op=='match':
        inventory={r['sha']:r['file'] for r in scan(p) if 'error' not in r}
        matches=[dict(s,file=inventory[s['sha']],reviewedBlank=False) for s in read(Path(__file__).with_name('maps.example.json'),[]) if s['sha'] in inventory]
        dump(p/'candidates.json',matches);print(len(matches))
    elif op=='answer':print(answer(p,json.load(sys.stdin)))
    elif op=='ask':print(json.dumps(next_question(p,ids)))
    elif op=='build':print(build(p,ids))
    else:raise SystemExit('scan | ask | answer | build')
