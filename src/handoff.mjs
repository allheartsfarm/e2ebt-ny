// Versioned, minimized E2 EBT -> Life Dashboard handoff. No network or identifiers.
export function validateHandoff(input){
 const fail=m=>{throw new Error(m)};
 const object=(v,keys)=>{if(!v||typeof v!=="object"||Array.isArray(v)||Object.keys(v).some(k=>!keys.includes(k)))fail("Unexpected handoff fields")};
 const date=v=>{if(typeof v!=="string"||!/^\d{4}-\d{2}-\d{2}$/.test(v)||!Number.isFinite(Date.parse(v))||new Date(v).toISOString().slice(0,10)!==v)fail("Invalid date");return v};
 const time=v=>{if(typeof v!=="string"||!TSTAMP.test(v)||!Number.isFinite(Date.parse(v)))fail("Offset timestamp required");return v};
 const TSTAMP=/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$/;
 const id=v=>{if(typeof v!=="string"||!/^[a-z][a-z0-9-]{0,63}$/.test(v)||/\d{5,}/.test(v))fail("Use a local pseudonymous ID, not account identifiers");return v};
 object(input,["schemaVersion","source","observedAt","reviewed","events"]);
 if(input.schemaVersion!==1||input.source!=="e2ebt"||input.reviewed!==true||!Array.isArray(input.events)||input.events.length>100)fail("Explicit reviewed v1 handoff required");
 const observedAt=time(input.observedAt),seen=new Set();
 const programs=["cash","snap","one-shot","storage","medicaid","msp","cityfheps","fair-fares","heap","restaurant","fheps","other"];
 const kinds={case:["pending","active","denied","closed","unknown"],document:["required","collected","submitted","receipt-saved","accepted","unknown"],deadline:["upcoming","passed","unknown"],appointment:["scheduled","cancelled","unknown"],application:["draft","filed","unknown"]};
 const events=input.events.map(e=>{object(e,["id","program","kind","status","date","deadline","evidenceType"]);id(e.id);if(seen.has(e.id))fail("Duplicate event ID");seen.add(e.id);
 if(!programs.includes(e.program)||!Object.hasOwn(kinds,e.kind)||!kinds[e.kind].includes(e.status))fail("Unknown event category/status");
 if(!["portal-observation","official-notice","submission-receipt","user-report"].includes(e.evidenceType))fail("Unknown evidence category");
 if(e.evidenceType==="user-report"&&["accepted","active","filed","receipt-saved"].includes(e.status))fail("Agency status requires observed agency evidence");
 return {id:e.id,program:e.program,kind:e.kind,status:e.status,date:date(e.date),deadline:e.deadline==null?null:date(e.deadline),evidenceType:e.evidenceType};
 });return {schemaVersion:1,source:"e2ebt",observedAt,reviewed:true,events};
}

export function reconcileHandoffs(existing,incoming){const next=validateHandoff(incoming);const records=[...existing.map(validateHandoff)];for(const r of records){if(r.observedAt===next.observedAt){if(JSON.stringify(r)!==JSON.stringify(next))throw Error("Conflicting handoff; review separately");return records}}records.push(next);return records.sort((a,b)=>Date.parse(a.observedAt)-Date.parse(b.observedAt))}
