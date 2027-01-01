import { readFileSync,writeFileSync,mkdtempSync,rmSync } from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import { stripTypeScriptTypes } from 'node:module';
import vm from 'node:vm';
import {createHash} from 'node:crypto';
import {preflight} from './linkwarden_migration_preflight.mjs';
import {auditBackup} from './linkwarden_backup_receipt.mjs';
const root=process.argv[2]||'pinned';
const files=['importFromLinkwarden.ts','oldestFirst.ts','shortenText.ts','linkOrder.ts'];
const texts=Object.fromEntries(files.map(f=>[f,readFileSync(root+'/'+f,'utf8')]));
const pins=Object.fromEntries(files.map(f=>[f,createHash('sha256').update(texts[f]).digest('hex')]));
const expectedPins={'importFromLinkwarden.ts':'f8bd55098848649504cdd56c7a78738bb0f805ba74104fa58b7ff443652aaff3','linkOrder.ts':'7e22d87124d446e0974ec6bd1a8dcd45ef6e624585c1af410463b3d7323c49c0','oldestFirst.ts':'383ac6123249f3d86bbdd668ac1666635c960a32b6e85db25e96baa18e37804c','shortenText.ts':'3296a8977b9af5599ac28b314cd43a26fb2c4a890f8505bed07879d0ae39171a'};
for(const f of files)if(pins[f]!==expectedPins[f])throw Error('pinned source mismatch');
async function execute(data){
 const collections=[],links=[],pins=[];
 const prisma={collection:{create:async({data})=>{let o={id:100+collections.length,...structuredClone(data)};collections.push(o);return o;}},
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
 return {status:r.status,collections:collections.map(c=>({name:c.name,parentId:c.parent?.connect?.id??null})),links:links.map(l=>({name:l.name,url:l.url,collection:collections.find(c=>c.id===l.collection.connect.id)?.name,pinned:pins.includes(l.id)}))};
}
const link=(id,url,name)=>({id,url,name,description:'',createdAt:'2024-01-01T00:00:00Z',tags:[]});
const coll=(id,name,parentId,links)=>({id,name,parentId,description:'',color:'#123456',links});
const a='https://example.invalid/a',b='https://example.invalid/b';
const cases=[
 {name:'distinct',collections:[coll(1,'One',null,[link(10,a,'A'),link(11,b,'B')])],pinnedLinks:[{id:10,url:a}]},
 {name:'duplicate_url',collections:[coll(1,'One',null,[link(10,a,'A')]),coll(2,'Two',1,[link(11,a,'B')])],pinnedLinks:[{id:10,url:a}]},
 {name:'whitespace',collections:[coll(1,'One',null,[link(10,' '+a+' ','A')])],pinnedLinks:[{id:10,url:' '+a+' '}]},
 {name:'both_pinned',collections:[coll(1,'One',null,[link(10,a,'A'),link(11,a,'B')])],pinnedLinks:[{id:10,url:a},{id:11,url:a}]},
 {name:'invalid_url',collections:[coll(1,'One',null,[link(10,'not-a-url','A'),link(11,b,'B')])],pinnedLinks:[]}
];
const observations=[];const temp=mkdtempSync(join(tmpdir(),'linkwarden-replay-'));
try {for(const c of cases){
 const approved={collections:c.collections.map(x=>({name:x.name,parentId:x.parentId})),links:c.collections.flatMap(col=>col.links.map(l=>({name:l.name,url:l.url,collection:col.name,pinned:c.pinnedLinks.some(p=>p.id===l.id)})))};
 const actual=await execute(c),prediction=preflight(c);
 const mapped=c.collections.flatMap(col=>col.links.map(l=>({id:l.id,name:l.name,expected:c.pinnedLinks.some(p=>p.id===l.id)})));
 const gains=mapped.filter(l=>actual.links.some(x=>x.name===l.name&&x.pinned)&&!l.expected).map(l=>l.id);
 const losses=mapped.filter(l=>actual.links.some(x=>x.name===l.name&&!x.pinned)&&l.expected).map(l=>l.id);
 if(JSON.stringify(gains)!==JSON.stringify(prediction.pin_gain)||JSON.stringify(losses)!==JSON.stringify(prediction.pin_loss))throw Error('pin prediction differs');
 const skipped=mapped.filter(l=>!actual.links.some(x=>x.name===l.name)).map(l=>l.id);
 const flattened=c.collections.filter(col=>col.parentId!=null&&actual.collections.some(x=>x.name===col.name&&x.parentId===null)).map(col=>col.id);
 if(JSON.stringify(skipped)!==JSON.stringify(prediction.invalid_url_skipped)||JSON.stringify(flattened)!==JSON.stringify(prediction.hierarchy_flattened))throw Error('roster or hierarchy prediction differs');
 const raw=Buffer.from(JSON.stringify(c)),combined=auditBackup(raw,createHash('sha256').update(raw).digest('hex'));
 if(combined.status!=='unavailable'||combined.order.status!=='unavailable'||JSON.stringify(combined.identity.result)!==JSON.stringify(prediction)||combined.known_mismatch===prediction.preserves_covered_fields)throw Error('combined receipt hides known finding');
 const filename=join(temp,'backup.json');writeFileSync(filename,JSON.stringify(c));
 const cli=spawnSync(process.execPath,[fileURLToPath(new URL('./linkwarden_migration_preflight.mjs',import.meta.url)),filename],{encoding:'utf8'});
 if(cli.status!==Number(!prediction.preserves_covered_fields)||JSON.stringify(JSON.parse(cli.stdout))!==JSON.stringify(prediction))throw Error('CLI disagrees');
 observations.push({case:c.name,approved,actual,prediction,cli_exit:cli.status});
}} finally{rmSync(temp,{recursive:true,force:true})}
console.log(JSON.stringify({pins,observations},null,2));
