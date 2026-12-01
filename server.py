import os,json,threading,secrets,sys,socket,hmac
from pathlib import Path
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
ROOT=Path(__file__).resolve().parent
DB=ROOT/'istore_data.json'; LOCK=threading.Lock(); MAPS=('items','records','days','audit')
TOKEN=os.environ.get('ISTORE_TOKEN') or (ROOT/'sync_token.txt').read_text().strip() if (ROOT/'sync_token.txt').exists() else os.environ.get('ISTORE_TOKEN') or secrets.token_urlsafe(18)
if not (ROOT/'sync_token.txt').exists(): (ROOT/'sync_token.txt').write_text(TOKEN)
def load(): return json.loads(DB.read_text()) if DB.exists() else {k:{} for k in MAPS}
class H(BaseHTTPRequestHandler):
 def reply(self,status,body,ctype='application/json'):
  if not isinstance(body,bytes):body=json.dumps(body,ensure_ascii=False).encode()
  self.send_response(status);self.send_header('Content-Type',ctype);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(body)
 def do_GET(self):
  if self.path in ('/','/index.html'): self.reply(200,(ROOT/'index.html').read_bytes(),'text/html; charset=utf-8')
  else:self.reply(404,{'error':'Not found'})
 def do_POST(self):
  if self.path!='/api/sync':return self.reply(404,{'error':'Not found'})
  if not hmac.compare_digest(self.headers.get('X-Store-Token',''),TOKEN):return self.reply(403,{'error':'رمز المزامنة غير صحيح'})
  try:
   n=int(self.headers.get('Content-Length','0'))
   if not 0<n<=20_000_000:raise ValueError('Invalid size')
   changes=json.loads(self.rfile.read(n))['changes']; conflicts=[]
   with LOCK:
    state=load(); updated=False
    for k in MAPS:
     for id,c in changes.get(k,{}).items():
      before,after=c['before'],c['after']; current=state[k].get(id)
      if not isinstance(after,dict) or id in ('__proto__','constructor','prototype'):raise ValueError('Invalid data')
      if current==after:continue
      if current!=before:conflicts.append([k,id]);continue
      if k=='records' and state['days'].get(after.get('date'),{}).get('closed') and not (changes.get('days',{}).get(after.get('date'),{}).get('after',{}).get('closed') is False and state['days'].get(after.get('date'))==changes['days'][after['date']].get('before')):conflicts.append([k,id]);continue
      state[k][id]=after;updated=True
    if updated:
     tmp=DB.with_suffix('.tmp');tmp.write_text(json.dumps(state,ensure_ascii=False));os.replace(tmp,DB)
   self.reply(200,{'state':state,'conflicts':conflicts})
  except Exception as e:self.reply(400,{'error':'تعذر معالجة المزامنة'})
if __name__=='__main__':
 port=int(os.environ.get('PORT','8765'));print('i Store — local network only',flush=True);print('Sync token:',TOKEN,flush=True)
 try:
  with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:s.connect(('192.0.2.1',80));ip=s.getsockname()[0]
 except OSError:ip='127.0.0.1'
 print(f'Open on phones: http://{ip}:{port}',flush=True);ThreadingHTTPServer(('0.0.0.0',port),H).serve_forever()
