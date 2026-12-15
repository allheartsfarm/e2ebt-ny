<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>ACCESS HRA • Workflow finder</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f4f5f0;color:#163d40;font:16px/1.5 system-ui}header{background:#073e43;color:white;padding:28px max(5vw,16px)}h1{font-size:clamp(26px,4vw,46px);margin:5px 0;letter-spacing:-1px}small{letter-spacing:1px;font-size:12px;font-weight:700}header a{color:#b7f4d3}main{max-width:1150px;margin:auto;padding:18px}nav{display:flex;gap:8px;flex-wrap:wrap;position:sticky;top:0;background:#f4f5f0;padding:10px 0}input,select,button{background:white;border:1px solid #b4c8c4;border-radius:9px;font:inherit;padding:10px;max-width:100%;color:inherit}input{flex:1;min-width:180px}button{cursor:pointer}button:hover{background:#d8f1e8}article{border:1px solid #d4dfd8;padding:17px;border-radius:13px;background:white}section{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(325px,100%),1fr));gap:12px}h2{margin:5px 0;font-size:21px}a{color:#00695f}aside{font-size:14px;color:#466a70}ol{padding-left:20px}summary{cursor:pointer;margin:10px 0;font-weight:600}p{margin:10px 0}#count{font-weight:700}footer{margin-top:25px} @media print{nav,button{display:none}article{break-inside:avoid}}
</style><header><small>NYC  /  FIELD GUIDE  ·  DEC 2026</small><h1>Find an HRA workflow</h1>Independent guide based on <a href="@@GUIDE@@">NYC’s user guide</a> and program pages. Menu options depend on your case. No sign-in or personal information needed here.</header>
<main><div id=short></div><nav><input id=q placeholder="Search storage, proof, OMNY…" aria-label="Search workflows"><select id=area aria-label="Service"><option value="">All services</option></select><select id=kind aria-label="Action"><option value="">All actions</option></select><button id=clear>Reset</button></nav><p id=count aria-live=polite></p><section id=grid></section><footer>Use the program notice to confirm deadlines. A receipt and an approval are different. The diagrams are planning aids and cannot file a claim.</footer></main>
<script>
const rows=@@ROWS@@,checks=@@CHECKS@@,$=id=>document.getElementById(id)
const add=(parent,tag,text)=>{let el=document.createElement(tag);el.textContent=text;parent.append(el);return el}
for(let field of ['area','kind'])for(let v of [...new Set(rows.map(r=>r[field]))].sort())$(field).add(new Option(v,v))
function draw(){
let list=rows.filter(r=>(!$('area').value||r.area===$('area').value)&&(!$('kind').value||r.kind===$('kind').value)&&$('q').value.toLowerCase().trim().split(/\s+/).every(w=>Object.values(r).join(' ').toLowerCase().includes(w)))
$('count').textContent=list.length+' of '+rows.length+' routes';$('grid').replaceChildren()
for(let r of list){
let card=add($('grid'),'article','')
add(card,'small',r.area.toUpperCase()+'  /  '+r.kind.toUpperCase())
add(card,'h2',r.area==='Directory'?r.detail.split(' · ')[0]:r.id.replaceAll('-',' ').replace(/^./,v=>v.toUpperCase()))
add(card,'aside',r.path);add(card,'p',r.detail)
let fold=add(card,'details','');add(fold,'summary','Steps and verification')
let ol=add(fold,'ol','');for(let v of checks[r.id]||['Check current status and deadlines',r.path,r.detail,'Verify the result. Keep a receipt for any submission.'])add(ol,'li',v)
add(fold,'aside',r.coverage+' · processes/'+r.id+'.bpmn')
let a=add(card,'a',r.ref+' ↗');a.href=r.url;a.target='_blank';a.rel='noopener'
}}
for(let s of ['Storage','Restaurant','Notices','Documents','Fax','Renew'])add($('short'),'button',s).onclick=()=>{reset();$('q').value=s;draw()}
function reset(){for(let x of ['q','area','kind'])$(x).value='';draw()}
$('clear').onclick=reset;for(let x of ['q','area','kind'])$(x).oninput=draw;draw()
</script></html>
