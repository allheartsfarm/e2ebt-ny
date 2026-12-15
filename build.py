from pathlib import Path
import json, html, xml.etree.ElementTree as E
from collections import Counter
def load(n):return json.loads(Path(n+'.json').read_text())
def save(n,d):Path(n+'.json').write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
src=load('sources')
m=load('src/hra-blank')
routes=m['routes']
rows=[]
def add(id,ref,kind,section,summary):
    u=src['res25']+'#page='+ref if ref.isdigit() else src[ref]
    entry=routes.setdefault(id,dict(groups=[],screens=[],coverage='Documentation only'))
    paths={'Home':['Home'],'Account':['ACCESS HRA','Account'],'Fair Fares':['Fair Fares NYC','Home'],'Mobile':['ACCESS HRA mobile app'],'Document upload app':['NYC HRA Document Upload'],'Child Support':['Child Support app'],'Emergency':['Home','Cash Assistance','Available actions','Case change or emergency grant if offered'],'Decision':['E-Notices','Notice instructions'],'Inside a form':['Current application']}
    path=paths.get(section,['Benefits',section])
    if kind=='referral' and not ref.isdigit():path=['HRA service directory',section]
    if section=='Directory':path=['I Need Help',{'hra':'SNAP & CA','dir7':'Housing & Prevention','dir8':'Health','dir9':'Other services'}[ref[:-2]],summary.split(' · ')[0]]
    if kind in ('change','renew') and section in ['SNAP','Cash Assistance','Health','Housing']:path=['Home','My Cases',section,'Available actions']
    if id=='one-shot':entry.pop('path',None)
    if id=='one-shot':path=['Benefits','Cash Assistance','Apply','Emergency only if appropriate']
    if id=='supportive':path=['Housing','Approved provider','2010e']
    if id=='hearing':path=['E-Notices','Decision','Hearing instructions']
    if id in ('inventory','storage-limit'):path=['Special Grant Document Guide','Storage']
    entry.setdefault('path',path)
    entry.update(kind=kind,section=section,source=u,guide=summary)
    entry.setdefault('next',summary)
    if id=='storage':entry['next']='Pending application? Check with HRA before duplicating. For active CA, inspect available grants. Otherwise check the standalone emergency route.'
    if id=='msp':
        m['groups']['mspBudget']=['income','expenses']
        entry['groups']=['medicare','common','mspBudget']
    if id=='heap':entry['groups']=['heat','common','mspBudget']
    if not entry['groups'] and kind in ['grant','apply','change','renew','referral']:
        key='ask_'+id.replace('-','_')
        m['fields'][key]=dict(title=prompts.get(id,'What do you need help with for '+(summary.split(' · ')[0] if section=='Directory' else id.replace('-',' '))+' and is there a deadline?'),current=True)
        m['groups'][key]=[key]
        entry['groups']=[key]
    rows.append(dict(id=id,area=section,kind=kind,path=' → '.join(entry['path']),detail=summary,url=u,ref='Guide p. '+ref if ref.isdigit() else 'Agency guidance',coverage=entry['coverage']))
prompts={'restaurant':'Do you have somewhere you can regularly prepare meals? If not, since when and why?','arrears':'Which housing expense is overdue, for what period, and is there a court deadline?','utilities':'Which utility has arrears and what date is on the shutoff notice?','moving':'Which moving costs are needed and by when?','people':'Who joined or left the household and when?','childcare':'What care schedule and start date are needed?','income':'Which income changed, from what date, and how often is it paid?','supportive':'Has an approved provider started or submitted a 2010e, and when?','hearing':'Which notice are you disputing, and what dates does it list?','periodic':'Which reporting period is on the notice and what changed?','good-cause':'Which renewal reason shown on the form fits, if any?','ma-renew':'Which agency sent the renewal and what is its deadline?','ff-renew':'What end date and renewal window does your enrollment show?'}
for line in Path('paths.tsv').read_text().splitlines():add(*line.split('|'))
for id,name in load('directory'):add('service-'+id,id,'referral','Directory',name+' · Review the agency page for the applicable referral, office or form. Confirm access and obtain a contact or receipt. This is a directory link, not a verified online application.')
assert len({r['id'] for r in rows})==len(rows) and {r['id'] for r in rows} <= routes.keys()
assert not set(range(10,93))-{16,33,53,69,81}-{int(r['ref'].split()[-1]) for r in rows if r['ref'].startswith('Guide')}
print(len(rows),Counter(r['kind'] for r in rows))
B='http://www.omg.org/spec/BPMN/20100524/MODEL'
D='http://www.omg.org/spec/BPMN/20100524/DI'
C='http://www.omg.org/spec/DD/20100524/DC'
I='http://www.omg.org/spec/DD/20100524/DI'
for prefix,uri in [('bpmn',B),('bpmndi',D),('dc',C),('di',I)]:E.register_namespace(prefix,uri)
def sub(parent,k,ns=B,**args):return E.SubElement(parent,'{'+ns+'}'+k,{a:str(b) for a,b in args.items()})
checks=load('checkpoints')
def diagram(row=None):
    code=row['id'] if row else 'overview'
    doc=E.Element('{'+B+'}definitions',id='Defs_'+code,targetNamespace='urn:life:hra')
    p=sub(doc,'process',id='Process_'+code,name='ACCESS HRA '+code,isExecutable='false')
    sub(p,'documentation').text=(' | '.join(row[k] for k in ('path','detail','url')) if row else 'Human-guided workflow. Choose one route in the accompanying index. No automatic filings.')
    plane=sub(sub(doc,'BPMNDiagram',D,id='Diagram'),'BPMNPlane',D,id='Plane',bpmnElement=p.get('id'))
    items={};edges=[]
    def node(key,label,col,line=0,t='userTask',note=''):
        x=110+col*198;y=110+line*145
        w,h=(38,38) if t.endswith('Event') else (52,52) if t=='exclusiveGateway' else (152,88)
        el=sub(p,t,id=key,name=label)
        if note:sub(el,'documentation').text=note
        shape=sub(plane,'BPMNShape',D,id=key+'_di',bpmnElement=key)
        sub(shape,'Bounds',C,x=x-w//2,y=y-h//2,width=w,height=h)
        if w<100:sub(sub(shape,'BPMNLabel',D),'Bounds',C,x=x-78,y=y+h//2+4,width=156,height=40)
        items[key]=(x,y,w//2,h//2,el)
    def edge(a,b,label='',bend=0):edges.append((a,b,label,bend))
    G='exclusiveGateway';end='endEvent'
    node('Start','Start',0,0,'startEvent')
    node('Triage','Check urgency, notices and access needs',1)
    node('Route',code.replace('-',' ').title() if row else 'Select route and check program status',2,0,'userTask',row['path'] if row else 'Use the guide and current menu.')
    edge('Start','Triage');edge('Triage','Route')
    kind=row['kind'] if row else 'apply'
    if code in checks and code!='storage':
        prev='Route'
        for j,title in enumerate(checks[code]):
            key='Review'+str(j)
            node(key,title,3+j,0,'userTask',row['detail'])
            edge(prev,key,'Yes' if prev.startswith('Gate') else '');prev=key
            if j in (2,4):
                gate='Gate'+str(j)
                node(gate,'Verified?',3+j,1,G)
                edge(key,gate)
                node('Block'+str(j),'Hold and ask',3+j,2,end)
                edge(gate,'Block'+str(j),'No')
                prev=gate
        node('Done','Status recorded',9,0,end)
        edge(prev,'Done')
    elif kind in ('view','private','referral'):
        node('Read',{'view':'Inspect status and date','private':'Pause for owner action','referral':'Verify accepting provider or agency'}[kind],3,0,'userTask',row['detail'])
        node('Check','Result verified?',4,0,G)
        node('Log','Record outcome and next deadline',5)
        node('Done','Reviewed',6,0,end)
        node('Stop','Record blocker and ask for help',4,-0+1)
        node('Wait','Pending',5,1,end)
        edge('Route','Read');edge('Read','Check');edge('Check','Log','Yes');edge('Log','Done');edge('Check','Stop','No');edge('Stop','Wait')
    else:
        node('Status','Existing request?',3,0,G)
        node('Resume','Resume matching draft',4,0)
        node('New','Check window and start correct form',4,1)
        node('Fields','Review current step and scope',5,0,'userTask',row['detail'] if row else 'Confirm which fields are visible and required.')
        node('Missing','Ready?',6,0,G)
        node('Ask','Ask one missing question privately',6,1)
        node('Pause','Save if offered and verify draft',7,1)
        node('Wait','Resume later',8,1,end)
        node('More','More screens?',7,0,G)
        node('Owner','Owner reviews, signs and submits',8)
        node('Receipt','Check receipt before retrying',9)
        node('Follow','Track interview, proof and notices',10)
        node('Decision','Outcome?',11,0,G)
        node('Approved','Check award, access and renewal',12)
        node('Adverse','Review reasons and hearing deadlines',12,1)
        node('Outstanding','Address missing items and recheck',10,1)
        node('Finish','Tracked',13,0,end)
        node('Review','Review pending',13,1,end)
        edge('Route','Status');edge('Status','Resume','Draft');edge('Status','New','None');edge('Status','Follow','Filed',-1)
        edge('Resume','Fields')
        if code=='storage':
            prev='New'
            for j,label in enumerate(checks[code][:4]):
                node('Step'+str(j),label,4+j,2)
                edge(prev,'Step'+str(j));prev='Step'+str(j)
            edge(prev,'Fields','',-3)
        else:edge('New','Fields')
        edge('Fields','Missing');edge('Missing','Ask','Unknown');edge('Ask','Fields','Answered');edge('Ask','Pause','Blocked');edge('Pause','Wait')
        edge('Missing','More','Yes');edge('More','Fields','Next',-2);edge('More','Owner','No');edge('Owner','Receipt');edge('Receipt','Follow');edge('Follow','Decision');edge('Decision','Approved','Award');edge('Decision','Adverse','Adverse');edge('Decision','Outstanding','Pending');edge('Outstanding','Follow');edge('Approved','Finish');edge('Adverse','Review')
    for i,(a,b,label,bend) in enumerate(edges):
        fid='Flow_'+str(i)
        x,y,w,h,ea=items[a];X,Y,W,H,eb=items[b]
        sub(ea,'outgoing').text=fid
        inc=sub(eb,'incoming');inc.text=fid
        eb.remove(inc);eb.insert(len(eb.findall('{'+B+'}documentation')),inc)
        sub(p,'sequenceFlow',id=fid,sourceRef=a,targetRef=b,name=label)
        e=sub(plane,'BPMNEdge',D,id=fid+'_di',bpmnElement=fid)
        if bend==-3:pts=[(x+w,y),(x+105,y),(x+105,330),(X-93,330),(X-93,Y+50),(X-40,Y+50),(X-40,Y+H)]
        elif bend:
            z=12 if bend==-1 else 44
            pts=[(x,y-h),(x,z),(X,z),(X,Y-H)]
        elif x==X:
            s=1 if Y>y else -1
            pts=[(x,y+h*s),(X,Y-H*s)]
        elif y==Y:
            pts=[(x+w,y),(X-W,Y)]
        elif x<X and y<Y:pts=[(x,y+h),(x,Y),(X-W,Y)]
        elif x<X:pts=[(x+w,y),(X,Y),(X,Y+H)]
        elif y>Y:pts=[(x-w,y),(X,y),(X,Y+H)]
        else:pts=[(x,y+h),(x,Y),(X+W,Y)]
        if a.startswith('Gate') and b.startswith('Review'):pts=[(x+w,y),(X,y),(X,Y+H)]
        if a=='Ask' and b=='Fields':pts=[(x-w,y),(x-95,y),(x-95,Y+60),(X+30,Y+60),(X+30,Y+H)]
        if a=='Decision' and b=='Outstanding':pts=[(x-15,y+h-15),(x-90,y+70),(x-90,Y),(X+W,Y)]
        if a=='Decision' and b=='Adverse':pts=[(x+15,y+h-15),(x+90,y+70),(x+90,Y),(X-W,Y)]
        for px,py in pts:sub(e,'waypoint',I,x=px,y=py)
        if label:
            u,v=pts[0];r,s=pts[1]
            lx=(u+r)//2-28 if v==s else u+8
            ly=(v+s)//2-18 if v==s else (v+s)//2-5
            if bend: lx=(x+X)//2-28;ly=z+2
            sub(sub(e,'BPMNLabel',D),'Bounds',C,x=lx,y=ly,width=58,height=16)
    ids=[e.get('id') for e in doc.iter() if e.get('id')]
    assert len(ids)==len(set(ids))
    for rev in (False,True):
        found={'Start'} if not rev else {k for k,v in items.items() if v[-1].tag.endswith('endEvent')}
        for _ in items:
            for a,b,*_ in edges:
                if rev:a,b=b,a
                if a in found:found.add(b)
        assert set(items)==found
    E.indent(doc)
    xml=E.tostring(doc,encoding='utf-8',xml_declaration=True)
    E.fromstring(xml)
    return xml
import zipfile
Path('hra.bpmn').write_bytes(diagram())
with zipfile.ZipFile('HRA-workflows.zip','w',zipfile.ZIP_DEFLATED) as z:
    z.write('hra.bpmn')
    for r in rows:z.writestr('processes/'+r['id']+'.bpmn',diagram(r))
template=Path('index.tpl').read_text()
def js(d):return json.dumps(d,ensure_ascii=False).replace('<','\\u003c')
page=template.replace('@@GUIDE@@',src['res25']).replace('@@ROWS@@',js(rows)).replace('@@CHECKS@@',js(checks))
assert not m['answers'] and not m['history'] and not any(token in page for token in ['@'+'gmail.com','mail.google.com'])
Path('HRA-guide.html').write_text(page)
with zipfile.ZipFile('HRA-workflows.zip','a',zipfile.ZIP_DEFLATED) as z:
    z.write('HRA-guide.html')
    z.write('sources.json')
    z.write('paths.tsv')
    z.writestr('index.json',json.dumps(rows,indent=2))
