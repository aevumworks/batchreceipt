/* Tagged Immich source methods, actual temporary filesystem, simulated catalog only. */
import fs, { constants } from "node:fs/promises";
import { join, parse, basename, dirname } from "node:path";
import { tmpdir } from "node:os";
import { stripTypeScriptTypes } from "node:module";
import { createHash } from "node:crypto";
import { fileURLToPath } from "node:url";
const here=dirname(fileURLToPath(import.meta.url));
const pin=(raw)=>createHash("sha256").update(raw).digest("hex");
const pins=["a61caf6a7b498a23631499a0519867d9d44e211adf08470a3f99eb295d0ef8b7","9e059f10c8d83aaa86cacb544b921f0871d9a7b5ed68e3ee133d127eccec58da","33a7c278be202c95440e41ec79c77025c02adda59baa93aacfbb117bffeb3413"];
const sources=await Promise.all(process.argv.slice(2).map(p=>fs.readFile(p)));
if(sources.length!==3||sources.some((v,i)=>pin(v)!==pins[i]))throw Error("tagged source pin mismatch");
function slice(s,start,end) {
  const a=s.indexOf(start),b=s.indexOf(end,a+start.length);
  if(a<0||b<0)throw Error("source boundary changed");
  return s.slice(a,b).trim();
}
const [metadata,asset,storage]=sources.map(x=>x.toString("utf8"));
const fileHelpers=slice(asset,"export const getAssetFile =","export const addAssets =").replaceAll("export const","const");
const method=slice(metadata,"async handleSidecarCheck(","@OnEvent({ name: 'AssetTag' })");
const candidates=slice(metadata,"private getSidecarCandidates(","private async getExifTags(");
const fileCheck=slice(storage,"async checkFileExists(","async unlink(");
const source=`
import fs,{constants} from "node:fs/promises";
import {join,parse} from "node:path";
const AssetFileType={Sidecar:"sidecar",FullSize:"fullsize",Preview:"preview",Thumbnail:"thumbnail",EncodedVideo:"encoded"};
const JobStatus={Skipped:"skipped",Success:"success"};
${fileHelpers}
export class Storage {${fileCheck}}
export class Service {${method}\n${candidates}}
`;
const js=stripTypeScriptTypes(source,{mode:"strip"});
const {Storage,Service}=await import("data:text/javascript;base64,"+Buffer.from(js).toString("base64"));
const observed=[];
const fixtures=join(here,"immich-sidecar-demo");
for(const extension of ["jpg","mp4"]){
  for(const test of [
    {name:"fresh-none",initial:null,present:[],wanted:null,expected:null},
    {name:"fresh-full",initial:null,present:["full"],wanted:"full",expected:"full"},
    {name:"fresh-stem",initial:null,present:["stem"],wanted:"full",expected:"stem"},
    {name:"fresh-both",initial:null,present:["full","stem"],wanted:"full",expected:"full"},
    {name:"linked-stem-both",initial:"stem",present:["full","stem"],wanted:"full",expected:"stem"},
    {name:"linked-stem-removed",initial:"stem",present:["full"],wanted:"full",expected:"full"},
    {name:"linked-other-readable",initial:"other",present:["full","other"],wanted:"full",expected:"other"},
    {name:"linked-full-removed",initial:"full",present:[],wanted:"full",expected:null},
  ]){
    const root=await fs.mkdtemp(join(tmpdir(),"immich-sidecar-"));
    try {
      const original=join(root,`moon.${extension}`);
      await fs.copyFile(join(fixtures,basename(original)),original);
      const sourceBefore=pin(await fs.readFile(original));
      const paths={full:`${original}.xmp`,stem:join(root,"moon.xmp"),other:join(root,"other.xmp")};
      for(const p of test.present){
        await fs.writeFile(paths[p],`<?xml version="1.0"?><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" xmlns:dc="http://purl.org/dc/elements/1.1/"><rdf:Description><dc:description>${p}-${extension}</dc:description></rdf:Description></rdf:RDF>`);
      }
      let linked=test.initial?paths[test.initial]:null;
      const before=linked;let writes=0;
      const service=new Service();
      service.storageRepository=new Storage();
      service.assetJobRepository={getForSidecarCheckJob:async()=>({id:"asset",originalPath:original,
        files:linked?[{type:"sidecar",path:linked,isEdited:false}]:[]})};
      service.assetRepository={
        deleteFile:async()=>{linked=null;writes++},
        upsertFile:async(row)=>{if(row.type!=="sidecar")throw Error("unexpected type");linked=row.path;writes++},
      };
      service.logger={debug(){},verbose(){}};
      const status=await service.handleSidecarCheck({id:"asset"});
      const selected=linked?Object.keys(paths).find(p=>paths[p]===linked):null;
      if(selected!==test.expected)throw Error("independent expectation differs");
      const expectedStatus=linked===before?"skipped":"success";
      if(status!==expectedStatus||writes!==Number(linked!==before))throw Error("unexpected simulated write");
      let sidecarSha=null;
      if(linked)sidecarSha=pin(await fs.readFile(linked));
      if(sourceBefore!==pin(await fs.readFile(original)))throw Error("original changed");
      observed.push({extension,case:test.name,expected:test.expected,selected,approved:test.wanted,
        approvedMatches:selected===test.wanted,status,writes,originalSha:sourceBefore,sidecarSha});
    } finally {await fs.rm(root,{recursive:true,force:true})}
  }
}
const sequence=[];
const root=await fs.mkdtemp(join(tmpdir(),"immich-pair-"));
try {
  const names=["moon.jpg","moon.mp4"],linked=new Map(),originalHashes={};
  const stem=join(root,"moon.xmp");
  const xmp=(text)=>`<?xml version="1.0"?><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" xmlns:dc="http://purl.org/dc/elements/1.1/"><rdf:Description><dc:description>${text}</dc:description></rdf:Description></rdf:RDF>`;
  for(const name of names){
    await fs.copyFile(join(fixtures,name),join(root,name));
    originalHashes[name]=pin(await fs.readFile(join(root,name)));
  }
  await fs.writeFile(stem,xmp("legacy-shared"));
  let writes;
  const service=new Service();service.storageRepository=new Storage();service.logger={debug(){},verbose(){}};
  service.assetJobRepository={getForSidecarCheckJob:async id=>({id,originalPath:join(root,id),files:linked.has(id)?[{type:"sidecar",path:linked.get(id),isEdited:false}]:[]})};
  service.assetRepository={deleteFile:async({assetId})=>{linked.delete(assetId);writes++},upsertFile:async({assetId,path})=>{linked.set(assetId,path);writes++}};
  for(const stage of ["initial-stem","full-added","stem-removed"]){
    if(stage==="full-added")for(const name of names)await fs.writeFile(join(root,name+".xmp"),xmp(name));
    if(stage==="stem-removed")await fs.unlink(stem); // disposable synthetic sidecar only
    writes=0;const checks=[];
    for(const name of names)checks.push(await service.handleSidecarCheck({id:name}));
    const chosen=names.map(name=>basename(linked.get(name)));
    const expected=stage==="stem-removed"?names.map(n=>n+".xmp"):["moon.xmp","moon.xmp"];
    if(JSON.stringify(chosen)!==JSON.stringify(expected))throw Error("sequence differs from independent expectation");
    const actualHashes=await Promise.all(names.map(n=>fs.readFile(linked.get(n)).then(pin)));
    for(const name of names)if(originalHashes[name]!==pin(await fs.readFile(join(root,name))))throw Error("original changed");
    sequence.push({stage,chosen,shared:chosen[0]===chosen[1],checks,writes,actualHashes});
  }
}finally{await fs.rm(root,{recursive:true,force:true})}
console.log(JSON.stringify({version:"v4.0.1",methodSourcePins:pins,observed,sequence},null,2));
