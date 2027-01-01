// Predict explicitly saved collection/link ordering under a pinned ordinary importer.
import {readFileSync,statSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
const LIMIT=16*1024*1024, MAX=100000;
const id=n=>Number.isSafeInteger(n)&&n>0;
const same=(a,b)=>a.length===b.length&&a.every((v,i)=>v===b[i]);
export function orderPreflight(data){
 if(!data||!Array.isArray(data.collections)||data.collections.length>MAX||!Array.isArray(data.collectionOrder)||data.collectionOrder.length>MAX)throw Error('explicit order roster required');
 const collections=new Set(),links=new Set(),rows=[];
 for(const c of data.collections){
  if(!c||!id(c.id)||collections.has(c.id)||!Array.isArray(c.links))throw Error('collection occurrence unavailable');
  collections.add(c.id);
  const items=c.links.map((l,index)=>{
   if(!l||!id(l.id)||links.has(l.id)||links.size>=MAX||typeof l.collectionOrder!=='number'||!Number.isFinite(l.collectionOrder)||typeof l.url!=='string'||!l.url)throw Error('explicit valid link rank required');
   new URL(l.url.trim());
   const date=l.importDate||l.createdAt;
   if(typeof date!=='string'||!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/.test(date))throw Error('canonical UTC timestamp required');
   const time=Date.parse(date);
   if(!Number.isFinite(time)||new Date(time).toISOString()!==date)throw Error('valid stored date required');
   links.add(l.id);return {id:l.id,rank:l.collectionOrder,index,time};
  });
  const approved=[...items].sort((a,b)=>b.rank-a.rank||b.id-a.id).map(l=>l.id);
  const predicted=[...items].sort((a,b)=>b.time-a.time||b.index-a.index).map(l=>l.id);
  rows.push({collection_id:c.id,approved,predicted,matched:same(approved,predicted)});
 }
 const declared=data.collectionOrder;
 if(new Set(declared).size!==declared.length||declared.some(x=>!id(x)||!collections.has(x)))throw Error('complete references required');
 return {declared_collection_order:[...declared],collection_order_replayed:false,
         collection_order_requires_review:declared.length>0,link_orders:rows,
         preserves_covered_fields:declared.length===0&&rows.every(r=>r.matched),
         scope:'pinned importer only; saved collection order not replayed, actual sidebar and database not assessed'};
}
if(import.meta.url===pathToFileURL(process.argv[1]||'').href){
 try{if(process.argv.length!==3)throw Error('one backup required');const f=process.argv[2],s=statSync(f);if(!s.isFile()||s.size>LIMIT)throw Error('bounded file required');const raw=readFileSync(f);if(raw.length>LIMIT)throw Error('bounded file required');const r=orderPreflight(JSON.parse(raw.toString('utf8')));console.log(JSON.stringify(r,null,2));process.exitCode=r.preserves_covered_fields?0:1}
 catch{console.log(JSON.stringify({status:'unavailable'}));process.exitCode=2}
}
