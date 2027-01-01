// Read-only prediction for a trusted Linkwarden backup under a pinned importer contract.
import { readFileSync, statSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

const LIMIT=16*1024*1024, MAX=100000;
function obj(v){return v!==null&&typeof v==='object'&&!Array.isArray(v)}
function id(v){return Number.isSafeInteger(v)&&v>0}
function limitText(v,n) {
 if (v===null||v===undefined) return null;
 if(typeof v!=='string')throw Error('field type unavailable');
 let used=0,out='';
 for(const ch of v.trim()){if(used+ch.length>n)break;out+=ch;used+=ch.length}
 return out;
}
export function preflight(data){
 if(!obj(data)||!Array.isArray(data.collections)||!Array.isArray(data.pinnedLinks)||data.collections.length>MAX||data.pinnedLinks.length>MAX)throw Error('bounded ordinary backup required');
 const links=new Map(),collections=new Set(),nested=[],invalidUrl=[],unknownUrl=[],pinGain=[],pinLoss=[],changedUrl=[],unresolvedPins=[];
 for(const c of data.collections){
  if(!obj(c)||!id(c.id)||collections.has(c.id)||!Array.isArray(c.links))throw Error('collection roster unavailable');
  collections.add(c.id);
  if(c.parentId!==null&&c.parentId!==undefined){if(!id(c.parentId))throw Error('parent ID unavailable');nested.push(c.id)}
  for(const l of c.links){
   if(!obj(l)||!id(l.id)||links.has(l.id)||links.size>=MAX)throw Error('link occurrence IDs unavailable');
   if(l.url!==null&&l.url!==undefined&&typeof l.url!=='string')throw Error('URL type unavailable');
   links.set(l.id,l);
  }
 }
 const pinIds=new Set(),pinUrls=new Set();
 for(const p of data.pinnedLinks){
  if(!obj(p)||!id(p.id)||pinIds.has(p.id))throw Error('pinned occurrence IDs unavailable');
  if(p.url!==null&&p.url!==undefined&&typeof p.url!=='string')throw Error('pinned URL type unavailable');
  if(links.has(p.id)&&links.get(p.id).url!==p.url)throw Error('pinned occurrence URL contradicts source');
  pinIds.add(p.id);pinUrls.add(p.url);
  if(!links.has(p.id))unresolvedPins.push(p.id);
 }
 for(const [n,l] of links){
  if(!l.url){unknownUrl.push(n);continue}
  try{new URL(l.url.trim())}catch{invalidUrl.push(n);continue}
  const normalized=limitText(l.url,2047);
  if(normalized!==l.url)changedUrl.push(n);
  const before=pinIds.has(n),after=pinUrls.has(normalized);
  if(!before&&after)pinGain.push(n);
  if(before&&!after)pinLoss.push(n);
 }
 const sorted=x=>x.sort((a,b)=>a-b);
 return {collections:collections.size,links:links.size,pinned_occurrences:pinIds.size,
  hierarchy_flattened:sorted(nested),invalid_url_skipped:sorted(invalidUrl),url_absent_unknown:sorted(unknownUrl),
  url_text_changed:sorted(changedUrl),pin_gain:sorted(pinGain),pin_loss:sorted(pinLoss),unresolved_pinned_occurrence:sorted(unresolvedPins),
  preserves_covered_fields:![nested,invalidUrl,unknownUrl,changedUrl,pinGain,pinLoss,unresolvedPins].some(x=>x.length),
  scope:'source prediction for pinned importer, not database migration or archive-file preservation'};
}
if(import.meta.url===pathToFileURL(process.argv[1]||'').href){
 try{
  if(process.argv.length!==3)throw Error('one trusted backup.json file required');
  const f=process.argv[2],s=statSync(f);if(!s.isFile()||s.size>LIMIT)throw Error('bounded backup required');
  const raw=readFileSync(f);if(raw.length>LIMIT)throw Error('bounded backup required');
  const result=preflight(JSON.parse(raw.toString('utf8')));
  console.log(JSON.stringify(result,null,2));process.exitCode=result.preserves_covered_fields?0:1;
 }catch{console.log(JSON.stringify({status:'unavailable'}));process.exitCode=2}
}
