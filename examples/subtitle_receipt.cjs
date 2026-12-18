#!/usr/bin/env node
// Read-only SRT comparison against an explicitly selected MKV subtitle track.
// Requires Node.js and FFmpeg. Track 0 means the first subtitle stream, not
// overall stream 0. For example, check the second subtitle stream with:
//   node examples/subtitle_receipt.cjs 1 approved.srt final.mkv
// Reports JSON without caption text; exit 0 is match, 1 mismatch, 2 unable to check.
// Uses plain timed UTF-8 SRT cues. No OCR, translation scoring, visual styling
// checks, or automatic search for a language track. Refuses unsupported cues.
'use strict';
const fs=require('node:fs');
const path=require('node:path');
const {spawnSync}=require('node:child_process');
const parse=(s)=>{
  s=s.replace(/^\uFEFF/,"").replace(/\r\n?/g,"\n").replace(/\n+$/,"");if(s==="")return [];
  const ms=m=>((+m[1]*60 + +m[2])*60 + +m[3])*1000 + +m[4];
  return s.split(/\n{2,}/).map((block,i)=>{
    const [index,timing,...lines]=block.split("\n");
    const p=timing?.match(/^(\d{2,}):([0-5]\d):([0-5]\d),(\d{3})[ \t]+-->[ \t]+(\d{2,}):([0-5]\d):([0-5]\d),(\d{3})$/);
    if(!/^\d+$/.test(index)||!p||!lines.length||!lines.some(x=>x.trim()))throw Error("unsupported SRT cue "+(i+1));
    const start=ms(p.slice(0,5)),end=ms([null,...p.slice(5)]);
    if(!Number.isSafeInteger(start)||!Number.isSafeInteger(end)||start>=end)throw Error("invalid timing "+(i+1));
    return [start,end,lines.join("\n").normalize("NFC")];
  });
};
const compare=(expected,received)=>{
 let a,b;
 try{a=parse(expected);b=parse(received);}catch(e){return {ok:false,reason:e.message};}
 if(a.length!==b.length)return {ok:false,reason:"cue-count",expected:a.length,received:b.length};
 for(let i=0;i<a.length;i++){const [s,e,t]=a[i], [s2,e2,t2]=b[i];if(s!==s2||e!==e2)return {ok:false,at:i+1,reason:"timing",deltaMs:[s2-s,e2-e]};if(t!==t2)return {ok:false,at:i+1,reason:"text"};}
 return {ok:true,cues:a.length};
};
const LIMIT=4*1024*1024;
const decode=b=>new TextDecoder('utf-8',{fatal:true}).decode(b);
function run(args){
  if(args.length!==3 || !/^(0|[1-9]\d{0,3})$/.test(args[0]))
    throw Error('usage: node subtitle_receipt.cjs SUBTITLE_INDEX REFERENCE.srt VIDEO.mkv');
  const idx=args[0], ref=path.resolve(args[1]), video=path.resolve(args[2]);
  if(path.extname(ref).toLowerCase()!=='.srt'||path.extname(video).toLowerCase()!=='.mkv')
    throw Error('only a local SRT reference and MKV input are supported');
  const rstat=fs.statSync(ref);
  if(!rstat.isFile()||!fs.statSync(video).isFile())throw Error('inputs must be regular files');
  if(rstat.size>LIMIT)throw Error('reference exceeds 4 MiB');
  const reference=decode(fs.readFileSync(ref));
  if(parse(reference).length===0)throw Error('empty reference');
  const x=spawnSync('ffmpeg',['-nostdin','-v','error','-protocol_whitelist','file,pipe','-f','matroska','-i',video,
      '-map','0:s:'+idx,'-c:s','srt','-f','srt','pipe:1'],{timeout:30000,maxBuffer:LIMIT});
  if(x.error)throw Error('FFmpeg failed: '+x.error.code);
  if(x.status!==0)throw Error('could not extract the requested text subtitle track');
  const received=decode(x.stdout);
  parse(received);
  return {...compare(reference,received),subtitle_index:Number(idx)};
}
try{
  const result=run(process.argv.slice(2));
  console.log(JSON.stringify(result));
  process.exitCode=result.ok?0:1;
}catch(e){
  console.log(JSON.stringify({ok:false,error:e.message}));
  process.exitCode=2;
}
