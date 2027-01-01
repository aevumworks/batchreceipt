import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync,writeFileSync,mkdtempSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {auditBackup,exitCode} from './linkwarden_backup_receipt.mjs';

const day=i=>`2024-01-0${i}T00:00:00.000Z`;
const link=(id,rank,date,url)=>({id,collectionOrder:rank,createdAt:date,url,name:'PRIVATE-NAME'});
const shared='https://example.invalid/private-url';
const plan=()=>({collectionOrder:[],pinnedLinks:[],collections:[{id:1,links:[link(10,1,day(1),shared),link(11,2,day(2),shared+'2')]}]});
const hash=b=>createHash('sha256').update(b).digest('hex');
const raw=d=>Buffer.from(JSON.stringify(d));
const audit=d=>{const b=raw(d);return auditBackup(b,hash(b))};

test('known loss is never hidden by an unavailable independent section',()=>{
 const d=plan();d.collections[0].links[1].url=shared;d.pinnedLinks=[{id:10,url:shared}];delete d.collectionOrder;
 const r=audit(d);assert.equal(r.status,'unavailable');assert.equal(r.known_mismatch,true);
 assert.deepEqual(r.identity.result.pin_gain,[11]);assert.equal(r.order.status,'unavailable');
 const b=plan();delete b.pinnedLinks;b.collections[0].links[0].collectionOrder=9;
 const q=audit(b);assert.equal(q.status,'unavailable');assert.equal(q.known_mismatch,true);
 assert.equal(q.identity.status,'unavailable');assert.equal(q.order.status,'review');
});
test('pass, review and incomplete statuses and no private content',()=>{
 const d=plan();const b=raw(d);const r=auditBackup(b,hash(b));assert.equal(exitCode(r),0);assert.equal(r.source_sha256,hash(b));
 d.collectionOrder=[1];const q=audit(d);assert.equal(exitCode(q),1);assert.equal(q.order.status,'review');assert.equal(q.identity.status,'pass');
 delete d.collectionOrder;assert.equal(exitCode(audit(d)),2);
 for(const obj of [r,q,audit(d)]){const s=JSON.stringify(obj);assert(!s.includes(shared));assert(!s.includes('PRIVATE-NAME'))}
});
test('source pin, malformed UTF-8 and wrong evidence reject',()=>{
 const b=raw(plan());assert.throws(()=>auditBackup(b,'0'.repeat(64)));const invalid=Buffer.from([0xff]);assert.throws(()=>auditBackup(invalid,hash(invalid)));
 assert.throws(()=>auditBackup(Buffer.alloc(16*1024*1024+1), '0'.repeat(64)));
});
test('actual CLI shares one pinned snapshot and leaves the input unchanged',()=>{
 const temp=mkdtempSync(join(tmpdir(),'linkwarden-combined-'));
 try{
  const file=join(temp,'backup with spaces.json'),script=fileURLToPath(new URL('./linkwarden_backup_receipt.mjs',import.meta.url));
  const data=plan();
  for(const mode of ['pass','review','unavailable','malformed']){
   const d=structuredClone(data);
   if(mode==='review')d.collectionOrder=[1];
   if(mode==='unavailable'){delete d.collectionOrder;d.collections[0].links[1].url=shared;d.pinnedLinks=[{id:10,url:shared}]}
   const b=mode==='malformed'?Buffer.from('{'):raw(d);writeFileSync(file,b);
   const cmd=[script,file,'--require-sha256',hash(b)];
   const proc=spawnSync(process.execPath,cmd,{encoding:'utf8'});
   assert.equal(proc.status,{pass:0,review:1,unavailable:2,malformed:2}[mode]);assert.deepEqual(readFileSync(file),b);
   if(mode!=='malformed')assert.deepEqual(JSON.parse(proc.stdout),auditBackup(b,hash(b)));
   assert.equal(spawnSync(process.execPath,[...cmd.slice(0,-1),'0'.repeat(64)]).status,2);
  }
 }finally{rmSync(temp,{recursive:true,force:true})}
});

test('fixed downloadable invented backup and all results',()=>{
 const demo=fileURLToPath(new URL('./linkwarden-backup-demo/backup.json',import.meta.url));
 const expected=JSON.parse(readFileSync(new URL('./linkwarden-backup-demo/receipt.json',import.meta.url),'utf8'));
 const approved='3c062018e0fa428070491c0b31c2d5ef7e5b4e41674efb8870d0722c769cfbfa';
 const b=readFileSync(demo);assert.equal(hash(b),approved);
 const actual=auditBackup(b,approved);assert.deepEqual(actual,expected);
 assert.deepEqual(actual.identity.result.hierarchy_flattened,[20]);assert.deepEqual(actual.identity.result.pin_gain,[201]);
 assert.deepEqual(actual.order.result.link_orders[0].predicted,[102,101]);
 const proc=spawnSync(process.execPath,[fileURLToPath(new URL('./linkwarden_backup_receipt.mjs',import.meta.url)),demo,'--require-sha256',approved],{encoding:'utf8'});
 assert.equal(proc.status,1);assert.deepEqual(JSON.parse(proc.stdout),expected);assert.deepEqual(readFileSync(demo),b);
});
