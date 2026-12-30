"""Build a portable, offline benchmark viewer: explore.py INPUT.json OUTPUT.html."""
import argparse
import json
from pathlib import Path


def generate(data):
    if not isinstance(data, dict) or not isinstance(data.get("rows"), list):
        raise ValueError("input must be an object with a rows array")
    fields = ("run", "model", "variant", "case", "category", "criteria", "reason")
    for index, row in enumerate(data["rows"]):
        if not isinstance(row, dict) or any(not isinstance(row.get(k), str) for k in fields):
            raise ValueError(f"row {index}: required text fields are missing or invalid")
        if not isinstance(row.get("passed"), bool) or not isinstance(row.get("flags"), list) or any(not isinstance(f, str) for f in row["flags"]):
            raise ValueError(f"row {index}: passed must be boolean and flags must be strings")
        if not isinstance(row.get("turns"), list) or any(not isinstance(t, dict) or t.get("role") not in ("user", "assistant") or not isinstance(t.get("content"), str) for t in row["turns"]):
            raise ValueError(f"row {index}: invalid turns")
    # Escaping '<' also neutralizes closing script tags in untrusted input.
    payload = json.dumps(data, ensure_ascii=True).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return TEMPLATE.replace("__PAYLOAD__", payload)


TEMPLATE = r'''<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Benchmark results explorer</title>
<style>
:root{color-scheme:light;--ink:#182722;--muted:#53655c;--line:#cbd4cc;--paper:#f4f4ed;--green:#17543a;--red:#952e26}*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:15px/1.5 system-ui,sans-serif}header,main{max-width:1600px;margin:auto;padding:26px 32px}header{border-bottom:1px solid var(--line)}.eyebrow{text-transform:uppercase;letter-spacing:.16em;font-size:11px;font-weight:750;color:var(--green)}h1{font:clamp(30px,4vw,48px)/1.1 Georgia,serif;margin:10px 0}h2{font:26px/1.2 Georgia,serif;margin:0 0 14px}h3{font-size:17px;margin:0}p{margin:6px 0 14px}.muted,small{color:var(--muted)}.notes{white-space:pre-wrap;max-width:1000px}.summary{display:flex;gap:30px;flex-wrap:wrap;margin:22px 0 0}.metric strong{font-size:26px;display:block;font-variant-numeric:tabular-nums}.metric span{font-size:12px;color:var(--muted)}.controls{display:grid;grid-template-columns:repeat(5,minmax(110px,1fr)) minmax(180px,2fr);gap:12px;margin-bottom:18px}label{display:block;font-size:12px;font-weight:650}select,input,button{font:inherit;color:inherit}select,input{width:100%;background:white;border:1px solid #8d9e91;border-radius:4px;padding:9px;margin-top:4px}button{cursor:pointer}button:focus-visible,select:focus-visible,input:focus-visible,summary:focus-visible{outline:3px solid #c56b14;outline-offset:3px}.performance{overflow:auto;margin:20px 0 28px}.ref{background:#e1ece1;font-weight:650}.bar{height:3px;background:var(--green);margin-top:3px}table{border-collapse:collapse;min-width:480px;width:100%;font-size:13px}th,td{text-align:left;padding:9px 12px;border-bottom:1px solid var(--line)}th{background:#e5e9df;font-weight:650}.workspace{display:grid;grid-template-columns:290px minmax(0,1fr);border-top:2px solid var(--ink)}nav{padding:20px 18px 20px 0;border-right:1px solid var(--line);max-height:80vh;overflow:auto}.case{display:block;width:100%;text-align:left;border:1px solid transparent;border-bottom-color:var(--line);background:transparent;padding:12px 10px}.case[aria-current=true]{background:#dfe9da;border-color:#53795d;border-radius:4px}.case strong{display:block;overflow-wrap:anywhere}.case small{display:block}.detail{padding:22px 0 30px 24px;min-width:0}.answers{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr));gap:16px}.answer{background:#fff;border:1px solid var(--line);border-radius:5px;padding:18px;min-width:0}.answer.current{border-top:4px solid var(--green)}.badge{display:inline-block;border-radius:3px;padding:2px 7px;font-size:11px;font-weight:750;margin:5px 4px 8px 0}.pass{background:#dcefe1;color:#13482a}.fail{background:#fae4df;color:#7d211c}.neutral{background:#eceee8;color:#394b40}.text{white-space:pre-wrap;overflow-wrap:anywhere}.response{font:16px/1.65 Georgia,serif;margin:14px 0}.label{font-size:10px;font-weight:750;letter-spacing:.12em;text-transform:uppercase;color:var(--muted);margin:16px 0 6px}details{border-top:1px solid var(--line);margin-top:18px;padding-top:10px}summary{cursor:pointer;font-size:13px;font-weight:650}.turn{border-left:2px solid var(--line);padding:0 0 0 12px;margin:15px 0}.empty{padding:30px 0;color:var(--muted)}.context{margin-bottom:20px;padding:14px 16px;background:#e9ecdf;border-left:3px solid #698063}.help{font-size:12px;margin-bottom:14px}#match{font-size:13px;margin-bottom:10px}a{color:var(--green)}@media(max-width:900px){header,main{padding:22px 18px}.controls{grid-template-columns:repeat(3,1fr)}.workspace{grid-template-columns:220px minmax(0,1fr)}.detail{padding-left:16px}}@media(max-width:620px){.controls{grid-template-columns:repeat(2,minmax(0,1fr))}.workspace{display:block}nav{max-height:260px;border-right:0;border-bottom:1px solid var(--line);padding-right:0}.detail{padding-left:0}.summary{gap:18px}.metric strong{font-size:22px}}
</style>
<header><div class="eyebrow">Independent judgment · Answer review</div><h1 id="title"></h1><p id="notes" class="notes muted"></p><div id="summary" class="summary"></div></header>
<main><section aria-label="Filter results" class="controls"><label>Model<select id="model"></select></label><label>Run<select id="run"></select></label><label>Category<select id="category"></select></label><label>Outcome<select id="outcome"><option value="">All outcomes</option><option value="pass">Passes</option><option value="fail">Failures</option></select></label><label>Comparison<select id="comparison"><option value="">All rows</option><option value="changed">Changed vs current</option><option value="same">Same outcome as current</option><option value="missing">No unique current match</option></select></label><label>Search<input id="search" type="search" placeholder="Case, answer, flags, reason…"></label></section>
<p class="help">Comparisons use the exact same model, run and case. Select a case to see all its answers side by side.</p><section aria-label="Variant performance"><h2>Performance by variant</h2><p class="muted help">Both directions counts pairs where the broad and narrow replies both passed. Gains and losses use matched questions. Filters change the denominators.</p><div id="performance" class="performance"></div></section>
<div id="match" role="status" aria-live="polite"></div><div class="workspace"><nav aria-label="Cases"><p class="help">Use ↑ / ↓ to move between cases.</p><div id="cases"></div></nav><section class="detail" id="detail" aria-label="Selected case"></section></div></main>
<script type="application/json" id="data">__PAYLOAD__</script>
<script>
'use strict';
const data=JSON.parse(document.getElementById('data').textContent),rows=data.rows;
const $=id=>document.getElementById(id),el=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n};
const key=r=>JSON.stringify([r.model,r.run,r.case]);
const baseline=new Map();rows.filter(r=>r.variant==='current').forEach(r=>{const k=key(r);baseline.set(k,[...(baseline.get(k)||[]),r])});
function comparison(r){const b=baseline.get(key(r))||[];return b.length===1?(r.passed===b[0].passed?'same':'changed'):'missing'}
$('title').textContent=typeof data.title==='string'?data.title:'Benchmark results';document.title=$('title').textContent;$('notes').textContent=typeof data.notes==='string'?data.notes:'';
function metric(label,value){const n=el('div',undefined,'metric');n.append(el('strong',value),el('span',label));$('summary').append(n)}
metric('graded conversations',String(rows.length));metric('distinct questions',String(new Set(rows.map(r=>r.case)).size));metric('models',String(new Set(rows.map(r=>r.model)).size));metric('instruction variants',String(new Set(rows.map(r=>r.variant)).size));
for(const field of ['model','run','category']){const s=$(field);s.append(new Option(`All ${field==='category'?'categories':field+'s'}`,''));[...new Set(rows.map(r=>r[field]))].sort().forEach(v=>s.append(new Option(v,v)))}
if (data.defaultRun && [...$('run').options].some(o=>o.value===data.defaultRun)) $('run').value=data.defaultRun;
if(data.defaultModel && [...$('model').options].some(o=>o.value===data.defaultModel)) $('model').value=data.defaultModel;
let selected=null,groups=[];
function paired(rr){
 const pairs=new Map();
 for(const row of rr){
  if(!['broad','narrow'].includes(row.category))continue;
  const id=JSON.stringify([row.run,row.model,row.case.split('-').pop()]);
  if(!pairs.has(id))pairs.set(id,{});
  pairs.get(id)[row.category]=row.passed;
 }
 const complete=[...pairs.values()].filter(p=>'broad' in p && 'narrow' in p);
 return complete.length ? complete.filter(p=>p.broad && p.narrow).length+' / '+complete.length : '—';
}
function render(){const q=$('search').value.trim().toLocaleLowerCase();const filtered=rows.filter(r=>['model','run','category'].every(f=>!$(f).value||r[f]===$(f).value)&&(!$('outcome').value||r.passed===($('outcome').value==='pass'))&&(!$('comparison').value||comparison(r)===$('comparison').value)&&(!q||JSON.stringify(r).toLocaleLowerCase().includes(q)));
 const variants=[...new Set(filtered.map(r=>r.variant))].sort((a,b)=>Number(b==="current")-Number(a==="current")||a.localeCompare(b));const table=el('table'),head=el('thead'),hr=el('tr');['Variant','Passed / evaluated','Pass rate','Both directions','Gains vs current','Losses vs current','Matched'].forEach(t=>hr.append(el('th',t)));head.append(hr);table.append(head);const body=el('tbody');variants.forEach(v=>{const rr=filtered.filter(r=>r.variant===v),p=rr.filter(r=>r.passed).length,tr=el('tr');const matched=rr.filter(r=>comparison(r)!=='missing'),changed=matched.filter(r=>comparison(r)==='changed'),gains=changed.filter(r=>r.passed).length;[v,p+' / '+rr.length,(100*p/rr.length).toFixed(1)+'%',paired(rr),v==='current'?'—':gains,v==='current'?'—':changed.length-gains,v==='current'?'—':matched.length].forEach(t=>tr.append(el('td',t)));if(v==='current')tr.className='ref';const bar=el('div',undefined,'bar');bar.style.width=(100*p/rr.length)+'%';tr.cells[2].append(bar);body.append(tr)});table.append(body);$('performance').replaceChildren(variants.length?table:el('p','No rows match these filters.','empty'));
 const map=new Map();filtered.forEach(r=>{const k=key(r);if(!map.has(k))map.set(k,[]);map.get(k).push(r)});groups=[...map.entries()];if(!map.has(selected))selected=groups[0]?.[0]??null;
 $('match').textContent=`${filtered.length} / ${rows.length} rows shown · ${groups.length} case groups`;$('cases').replaceChildren();groups.forEach(([k,rr],i)=>{const b=el('button',undefined,'case');b.type='button';b.setAttribute('aria-current',String(k===selected));b.append(el('strong',rr[0].case),el('small',`${rr[0].model} · ${rr[0].run}`),el('small',`${rr.length} matching row${rr.length===1?'':'s'}`));b.onclick=()=>{selected=k;render()};b.onkeydown=e=>{if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();selected=groups[Math.max(0,Math.min(groups.length-1,i+(e.key==='ArrowDown'?1:-1)))][0];render();Array.from($('cases').children).find(n=>n.getAttribute('aria-current')==='true')?.focus()}};$('cases').append(b)});show(map.get(selected)||[]);
}
function show(matched){const root=$('detail');root.replaceChildren();if(!matched.length){root.append(el('p','No cases to display. Try clearing a filter.','empty'));return}const r=matched[0];root.append(el('h2',r.case),el('p',`${r.model} · ${r.run} · ${r.category}`,'muted'));
 const context=el('div',undefined,'context');context.append(el('div','User request','label'));const users=r.turns.filter(t=>t.role==='user');context.append(el('div',users.map(t=>t.content).join('\n\n')||'No user turns supplied.','text'));root.append(context);
 const all=rows.filter(x=>key(x)===key(r));const cards=el('div',undefined,'answers');all.forEach(x=>{const card=el('article',undefined,'answer'+(x.variant==='current'?' current':''));card.append(el('h3',x.variant),el('span',x.passed?'PASS':'FAIL','badge '+(x.passed?'pass':'fail')));if(!matched.includes(x))card.append(el('span','Outside active filters','badge neutral'));if(x.variant!=='current')card.append(el('span',({same:'Same outcome as current',changed:'Changed vs current',missing:'No unique current match'})[comparison(x)],'badge neutral'));
 const brief=x.receipts?.[0]?.metadata?.brief;if(brief)card.append(el('div','First call · task brief','label'),el('div',brief,'text'));if(x.seeded_messages)card.append(el('p','The first exchange was supplied as context. Only the new answer was graded.','muted'));
 const assistants=x.turns.filter(t=>t.role==='assistant');card.append(el('div','Final assistant answer','label'),el('div',assistants.length?assistants[assistants.length-1].content:'No assistant answer supplied.','text response'),el('div','Evaluation criteria','label'),el('div',x.criteria,'text'),el('div','Reason','label'),el('div',x.reason||'No reason supplied.','text'));if(x.flags.length)card.append(el('div','Flags','label'),el('div',x.flags.join(' · '),'text'));const details=el('details'),summary=el('summary',`Full exchange · ${x.turns.length} turns`);details.append(summary);x.turns.forEach((t,i)=>{const turn=el('div',undefined,'turn');turn.append(el('div',`${i+1} · ${t.role}`,'label'),el('div',t.content,'text'));details.append(turn)});card.append(details);
if(x.reviews?.length){
 const grades=el('details');
 grades.append(el('summary',x.reviews.every(g=>g.passed===x.passed)?'Both reviews agree':x.reviews[0].passed===x.reviews[1].passed?'Final grade changed after review':'Reviewers disagreed'));
 x.reviews.forEach(g=>grades.append(el('div',g.judge+' · '+(g.passed?'Pass':'Fail'),'label'),el('div',g.reason,'text')));
 card.append(grades);
}
const prompt=data.instructions?.[x.variant];
if(typeof prompt==='string'){
 const more=el('details');more.append(el('summary','View instructions'),el('div',prompt||'No added instructions','text'));card.append(more);
}
cards.append(card)});root.append(cards);}
document.querySelectorAll('select,input').forEach(n=>n.addEventListener(n.tagName==='INPUT'?'input':'change',render));render();
</script></html>'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        html = generate(json.loads(args.input.read_text(encoding="utf-8-sig")))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    args.output.write_text(html, encoding="utf-8")
    print(f"Wrote {args.output}")


if __name__ == "__main__":
    main()
