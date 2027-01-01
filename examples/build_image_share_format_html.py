"""Build single local image header reviewer with a controlled byte-copy action."""
import base64,json
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def render():
    demo=ROOT/"image-share-format-demo"
    samples=[{"name":n,"base64":base64.b64encode((demo/n).read_bytes()).decode()} for n in ("preview.jpg","preview.webp","original.jpg")]
    return '''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src blob:; connect-src 'none'; form-action 'none'; base-uri 'none'">
<title>Image share format review</title>
<style>
:root{color-scheme:light dark;--bg:#f3f5f9;--panel:#fff;--ink:#16243b;--sub:#4b5c74;--border:#d5dce8;--accent:#244a83}
@media(prefers-color-scheme:dark){:root{--bg:#111827;--panel:#1d2939;--ink:#e8eef9;--sub:#bac9da;--border:#3f5067;--accent:#8ebaff}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,sans-serif}main{max-width:760px;margin:auto;padding:32px 18px}h1{font-size:clamp(25px,5vw,38px);letter-spacing:-.03em;margin:0 0 8px}p{margin:8px 0 20px;color:var(--sub)}section{background:var(--panel);border:1px solid var(--border);border-radius:15px;padding:20px;margin:14px 0}
label{display:block;font-weight:600;margin-bottom:8px}input{width:100%;padding:12px;border:1px solid var(--border);border-radius:8px;background:var(--panel);color:var(--ink)}button{padding:11px 16px;border:1px solid var(--accent);background:var(--panel);color:var(--accent);border-radius:8px;font:inherit;font-weight:600;cursor:pointer;margin:8px 6px 0 0}button:disabled{opacity:.5;cursor:not-allowed}.eyebrow{font-size:12px;letter-spacing:.13em;text-transform:uppercase;font-weight:700;color:var(--accent)}.small{font-size:13px}output{display:block;font-weight:700;margin:4px 0 12px}.row{border-top:1px solid var(--border);padding:12px 0;overflow-wrap:anywhere}.row strong{display:block}.row p{margin:3px 0;font-size:14px}.row output{font-size:13px;font-weight:400}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:12px/1.45 ui-monospace,monospace;background:var(--bg);padding:12px;max-height:55vh;overflow:auto;border-radius:8px}
</style></head><body><main><div class="eyebrow">BatchReceipt · local-only tool</div><h1>Image share format review</h1><p>Find JPEG, PNG or WebP files whose filename extension disagrees with the header. No upload or server.</p>
<section><label for="files">Choose up to 32 images (16 MiB each)</label><input type="file" id="files" multiple><button id="demo">Try three invented sample files</button><p class="small">Header inspection is not a complete image-integrity check. A byte-identical corrected-name copy is available only after a local browser decode succeeds.</p></section>
<section><div class="eyebrow">Local review</div><output id="status" aria-live="polite">Choose files or try the sample.</output><div id="rows"></div><details><summary>Receipt JSON</summary><pre id="receipt">No receipt yet.</pre></details></section>
</main><script>
"use strict";
const EXTS={".jpg":"JPEG",".jpeg":"JPEG",".jpe":"JPEG",".png":"PNG",".webp":"WEBP"}, CORRECT={JPEG:".jpg",PNG:".png",WEBP:".webp"}, MIME={JPEG:"image/jpeg",PNG:"image/png",WEBP:"image/webp"};
const MAX=16*1024*1024, demoData='''+json.dumps(samples,separators=(",",":"))+''';
const $=id=>document.getElementById(id), files=$("files"),demo=$("demo"),status=$("status"),rows=$("rows"),receipt=$("receipt");
function has(raw,seq,at=0){return raw.length>=at+seq.length&&seq.every((x,i)=>raw[at+i]===x)}
function chars(raw,a,b){return String.fromCharCode(...raw.slice(a,b))}
function signature(raw){
 if(has(raw,[255,216,255]))return "JPEG";
 if(has(raw,[137,80,78,71,13,10,26,10]))return "PNG";
 if(raw.length>=20&&chars(raw,0,4)==="RIFF"&&chars(raw,8,12)==="WEBP"){
  const view=new DataView(raw.buffer,raw.byteOffset,raw.byteLength),size=view.getUint32(4,true),chunk=view.getUint32(16,true);
  if(size+8===raw.length&&["VP8 ","VP8L","VP8X"].includes(chars(raw,12,16))&&chunk>0&&20+chunk+(chunk%2)<=raw.length)return "WEBP";
 }return null;
}
function suffix(name){const i=name.lastIndexOf(".");return i>0?name.slice(i).toLowerCase():""}
async function hexDigest(raw){return [...new Uint8Array(await crypto.subtle.digest("SHA-256",raw))].map(x=>x.toString(16).padStart(2,"0")).join("")}
async function inspect(file,index){
 const declared=EXTS[suffix(file.name)]||null;
 if(file.size>MAX)return {index,status:"unavailable",declared};
 const raw=new Uint8Array(await file.arrayBuffer()),known=signature(raw);
 const mismatch=Boolean(known&&declared&&known!==declared);
 return {index,declared,signature:known,sha256:await hexDigest(raw),decoded:false,signature_mismatch:mismatch,status:known&&declared?(mismatch?"review":"pass"):"unavailable"};
}
async function corrected(file,kind,button,message){
 button.disabled=true;message.textContent="Checking browser decode…";
 let url;
 try{
  const blob=file.slice(0,file.size,MIME[kind]);
  const image=await createImageBitmap(blob);
  const pixels=image.width*image.height;image.close();
  if(pixels>16000000)throw Error("pixel budget");
  url=URL.createObjectURL(blob);
  const a=document.createElement("a");a.href=url;a.download=file.name.slice(0,file.name.lastIndexOf("."))+CORRECT[kind];a.click();
  message.textContent="Byte-identical copy requested; original unchanged.";
  setTimeout(()=>URL.revokeObjectURL(url),2000);
 }catch{if(url)URL.revokeObjectURL(url);message.textContent="Browser decode unavailable; no copy made."}
 finally{button.disabled=false}
}
let busy=false;
async function run(list){
 if(busy)return;busy=true;files.disabled=demo.disabled=true;rows.replaceChildren();receipt.textContent="Reviewing locally…";
 try{
  if(!list.length||list.length>32)throw Error("roster");
  const checked=[];
  for(let i=0;i<list.length;i++){
   const f=list[i];let r;
   try{r=await inspect(f,i+1)}catch{r={index:i+1,status:"unavailable",declared:EXTS[suffix(f.name)]||null}}
   checked.push(r);
   const row=document.createElement("div");row.className="row";
   const name=document.createElement("strong");name.textContent=f.name;
   const line=document.createElement("p");line.textContent=r.status+" · name: "+(r.declared||"unknown")+" · header: "+(r.signature||"unknown");
   row.append(name,line);
   if(r.status==="review"){
    const button=document.createElement("button"),message=document.createElement("output");button.textContent="Save matching-suffix copy";
    button.addEventListener("click",()=>corrected(f,r.signature,button,message));row.append(button,message);
   }
   rows.append(row);
  }
  const states=checked.map(r=>r.status),known=checked.some(r=>r.signature_mismatch),outcome=states.includes("unavailable")?"unavailable":states.includes("review")?"review":"pass";
  status.textContent="Files: "+checked.length+" · mismatches: "+checked.filter(r=>r.status==="review").length+" · unavailable: "+checked.filter(r=>r.status==="unavailable").length;
  receipt.textContent=JSON.stringify({outcome,known_mismatch:known,decode_required:false,files:checked},null,2);
 }catch{status.textContent="Choose 1 to 32 files.";receipt.textContent=JSON.stringify({outcome:"unavailable"},null,2)}
 finally{busy=false;files.disabled=demo.disabled=false}
}
files.addEventListener("change",()=>run([...files.files]));
demo.addEventListener("click",()=>run(demoData.map(x=>new File([Uint8Array.from(atob(x.base64),c=>c.charCodeAt(0))],x.name))));
</script></body></html>
'''

if __name__=="__main__":(ROOT/"image-share-format-offline.html").write_bytes(render().encode("utf-8"))
