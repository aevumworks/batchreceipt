// One source-pinned, read-only preflight for the two independent migration contracts.
import {openSync,fstatSync,readSync,closeSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
import {preflight} from './linkwarden_migration_preflight.mjs';
import {orderPreflight} from './linkwarden_order_preflight.mjs';

const LIMIT=16*1024*1024;
const digest=raw=>createHash('sha256').update(raw).digest('hex');
function readSnapshot(path){
 const fd=openSync(path,'r');
 try{
  const stat=fstatSync(fd);
  if(!stat.isFile()||stat.size>LIMIT)throw Error('bounded file required');
  const raw=Buffer.alloc(stat.size+1);let read=0;
  while(read<raw.length){
   const n=readSync(fd,raw,read,raw.length-read,null);
   if(!n)break;read+=n;
  }
  if(read!==stat.size)throw Error('source size changed');
  return raw.subarray(0,read);
 }finally{closeSync(fd)}
}
function section(check,data){
 try{
  const result=check(data);
  return {status:result.preserves_covered_fields?'pass':'review',result};
 }catch{return {status:'unavailable'}}
}
export function auditBackup(raw,approvedSha256){
 if(!Buffer.isBuffer(raw)||raw.length>LIMIT||typeof approvedSha256!=='string'||!/^[0-9a-f]{64}$/.test(approvedSha256)||digest(raw)!==approvedSha256)throw Error('approved byte pin required');
 const data=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(raw));
 return auditBackupData(data,approvedSha256);
}
export function auditBackupData(data,approvedSha256){
 const identity=section(preflight,data),order=section(orderPreflight,data);
 const statuses=[identity.status,order.status],knownMismatch=statuses.includes('review');
 return {source_sha256:approvedSha256,identity,order,known_mismatch:knownMismatch,
         status:statuses.includes('unavailable')?'unavailable':knownMismatch?'review':'pass',
         scope:'two covered pinned-import predictions only; not migration, archive-file integrity or server state'};
}
export function exitCode(r){return {pass:0,review:1,unavailable:2}[r.status]}
if(import.meta.url===pathToFileURL(process.argv[1]||'').href){
 try{
  if(process.argv.length!==5||process.argv[3]!=='--require-sha256')throw Error('backup path and approved pin required');
  const r=auditBackup(readSnapshot(process.argv[2]),process.argv[4]);console.log(JSON.stringify(r,null,2));process.exitCode=exitCode(r);
 }catch{console.log(JSON.stringify({status:'unavailable'}));process.exitCode=2}
}
