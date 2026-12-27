"""Actual SDK streaming file controls using a fictional local HTTP server."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading
import json
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory

from examples.batch_id_receipt import reconcile
from examples.batch_download_gate import receive


def replay():
    from openai import OpenAI
    import httpx2
    def row(ident):
        return json.dumps({"custom_id":ident,"response":{"status_code":200},"error":None}).encode()+b"\n"
    full=row("a")+row("b")+row("c")
    partial=row("a")
    duplicate=row("a")+row("a")+row("x")
    cases={"complete":(full,len(full)),"cut":(partial,len(full)),
           "short":(partial,len(partial)),"same-count":(duplicate,len(duplicate))}
    class Server(BaseHTTPRequestHandler):
        protocol_version="HTTP/1.1"
        def log_message(self,*args):pass
        def do_GET(self):
            case=self.path.split("/")[-2]
            data,n=cases[case]
            self.send_response(200)
            self.send_header("Content-Type","application/octet-stream")
            self.send_header("Content-Length",str(n))
            self.send_header("Connection","close")
            self.end_headers()
            self.wfile.write(data)
            self.wfile.flush()
            self.close_connection=True
    server=ThreadingHTTPServer(("127.0.0.1",0),Server)
    thread=threading.Thread(target=server.serve_forever,daemon=True)
    thread.start()
    results={}
    try:
        with TemporaryDirectory() as tmp, httpx2.Client(trust_env=False) as http:
            root=Path(tmp)
            req=root/"req.jsonl"
            req.write_bytes(b"".join(json.dumps({"custom_id":i}).encode()+b"\n" for i in "abc"))
            pin=hashlib.sha256(req.read_bytes()).hexdigest()
            with OpenAI(api_key="fictional-test",base_url=f"http://127.0.0.1:{server.server_port}/v1",
                        http_client=http,max_retries=0) as client:
                for case in cases:
                    dest=root/(case+".jsonl")
                    dest.write_bytes(full)
                    error=None
                    try:
                        with client.files.with_streaming_response.content(case) as response:
                            response.stream_to_file(dest)
                    except httpx2.RemoteProtocolError as exc:
                        error=type(exc).__name__
                    raw=reconcile(req,dest)
                    guarded=root/(case+"-accepted.jsonl")
                    guarded_error=None
                    try:
                        with client.files.with_streaming_response.content(case) as response:
                            accepted=receive(req,pin,response.iter_bytes(),guarded)
                            if accepted["published"] != (case=="complete"):
                                raise RuntimeError("wrong publish result")
                    except httpx2.RemoteProtocolError as exc:
                        guarded_error=type(exc).__name__
                    results[case]={"sdk_error":error,"old_bytes_preserved":dest.read_bytes()==full,
                                   "direct_bytes":len(dest.read_bytes()),"direct_ids_match":raw["all_succeeded"],
                                   "guarded_error":guarded_error,"guarded_published":guarded.exists()}
                    if guarded.exists() and guarded.read_bytes()!=full:
                        raise RuntimeError("wrong accepted bytes")
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
    return results


if __name__=="__main__":
    print(json.dumps(replay(),indent=2,sort_keys=True))
