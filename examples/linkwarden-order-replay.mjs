import { readFileSync,writeFileSync,mkdtempSync,rmSync } from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import { stripTypeScriptTypes } from 'node:module';
import vm from 'node:vm';
import {createHash} from 'node:crypto';
import {orderPreflight} from './linkwarden_order_preflight.mjs';
import {auditBackup} from './linkwarden_backup_receipt.mjs';
const root=process.argv[2]||'pinned';
const files=['importFromLinkwarden.ts','oldestFirst.ts','shortenText.ts','linkOrder.ts'];
const texts=Object.fromEntries(files.map(f=>[f,readFileSync(root+'/'+f,'utf8')]));
const pins=Object.fromEntries(files.map(f=>[f,createHash('sha256').update(texts[f]).digest('hex')]));
const expectedPins={'importFromLinkwarden.ts':'f8bd55098848649504cdd56c7a78738bb0f805ba74104fa58b7ff443652aaff3','linkOrder.ts':'7e22d87124d446e0974ec6bd1a8dcd45ef6e624585c1af410463b3d7323c49c0','oldestFirst.ts':'383ac6123249f3d86bbdd668ac1666635c960a32b6e85db25e96baa18e37804c','shortenText.ts':'3296a8977b9af5599ac28b314cd43a26fb2c4a890f8505bed07879d0ae39171a'};
for(const f of files)if(pins[f]!==expectedPins[f])throw Error('pinned source mismatch');
async function execute(data){
 const collections=[],links=[],pins=[],userUpdates=[];
 const prisma={user:{update:async(args)=>{userUpdates.push(structuredClone(args));return {}}},collection:{create:async({data})=>{let o={id:100+collections.length,...structuredClone(data)};collections.push(o);return o;}},
   link:{create:async({data})=>{let o={id:200+links.length,...structuredClone(data)};links.push(o);return o;},update:async({where})=>{pins.push(where.id);return {};}}};
 const context=vm.createContext({structuredClone,console:{error:()=>{}},URL});
 const source=n=>new vm.SourceTextModule(stripTypeScriptTypes(texts[n]),{context,identifier:n});
 const synth=(values)=>new vm.SyntheticModule(Object.keys(values),function(){for(const [k,v] of Object.entries(values))this.setExport(k,v)},{context});
 const modules={'@linkwarden/prisma':synth({prisma}),'@linkwarden/types/global':synth({Backup:undefined,LinksIncludingTags:undefined}),
 '@linkwarden/filesystem':synth({createFolder(){}}),'@linkwarden/lib/verifyCapacity':synth({hasPassedLimit:async()=>false}),
 '@linkwarden/lib/linkOrder':source('linkOrder.ts'),'@linkwarden/lib/shortenText':source('shortenText.ts'),
 '@/lib/api/oldestFirst':source('oldestFirst.ts')};
 const main=source('importFromLinkwarden.ts');
 await main.link(async spec=>{if(!modules[spec])throw new Error('unexpected import '+spec);return modules[spec]});
 await main.evaluate();
 const r=await main.namespace.default(1,JSON.stringify(data));
 return {status:r.status,collections:collections.map(c=>({name:c.name,id:c.id})),links:links.map(l=>({name:l.name,id:l.id,rank:l.collectionOrder,collection:collections.find(c=>c.id===l.collection.connect.id)?.name})),userUpdates:userUpdates.length};
}

const permutations=[[1,2,3],[1,3,2],[2,1,3],[2,3,1],[3,1,2],[3,2,1]];
const date=i=>`2024-01-0${i}T00:00:00.000Z`;
const observations=[];const temp=mkdtempSync(join(tmpdir(),'linkwarden-order-'));
try{
 for(const p of permutations)for(const tied of [false,true])for(const saved of [false,true]){
  const data={collectionOrder:saved?[20,10]:[],pinnedLinks:[],collections:[
   {id:10,name:'C10',description:'',color:'#123456',links:[1,2,3].map((i,index)=>({id:100+i,name:'L'+(100+i),url:'https://example.invalid/'+i,description:'',tags:[],collectionOrder:p[index],createdAt:date(tied?1:i)}))},
   {id:20,name:'C20',description:'',color:'#123456',links:[4,5].map(i=>({id:100+i,name:'L'+(100+i),url:'https://example.invalid/'+i,description:'',tags:[],collectionOrder:i,createdAt:date(i)}))}
  ]};
  const r=orderPreflight(data),actual=await execute(data);
  if(actual.status!==200||actual.userUpdates!==0||actual.collections.length!==2)throw Error('unexpected storage boundary');
  const observed=actual.collections.map(c=>({collection_id:Number(c.name.slice(1)),ids:actual.links.filter(l=>l.collection===c.name).sort((a,b)=>b.rank-a.rank||b.id-a.id).map(l=>Number(l.name.slice(1)))}));
  if(JSON.stringify(observed)!==JSON.stringify(r.link_orders.map(x=>({collection_id:x.collection_id,ids:x.predicted}))))throw Error('order prediction differs');
  const raw=Buffer.from(JSON.stringify(data)),combined=auditBackup(raw,createHash('sha256').update(raw).digest('hex'));
  if(combined.identity.status!=='pass'||JSON.stringify(combined.order.result)!==JSON.stringify(r)||combined.status!==(r.preserves_covered_fields?'pass':'review'))throw Error('combined receipt disagrees');
  const filename=join(temp,'backup.json');writeFileSync(filename,JSON.stringify(data));
  const cli=spawnSync(process.execPath,[fileURLToPath(new URL('./linkwarden_order_preflight.mjs',import.meta.url)),filename],{encoding:'utf8'});
  if(cli.status!==Number(!r.preserves_covered_fields)||JSON.stringify(JSON.parse(cli.stdout))!==JSON.stringify(r))throw Error('CLI disagrees');
  observations.push({permutation:p,tied,saved,approved:r.link_orders.map(x=>x.approved),actual:observed.map(x=>x.ids),user_order_updates:actual.userUpdates,cli_exit:cli.status});
 }
}finally{rmSync(temp,{recursive:true,force:true})}
console.log(JSON.stringify({pins,observations},null,2));
