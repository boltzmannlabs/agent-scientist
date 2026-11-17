"""Controlled local model response for real CLI/browser qualification; never contacts a provider."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json
requests=[]
class Stub(BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def do_GET(self):
  self.send_response(200);self.send_header('Content-Type','application/json');self.end_headers()
  self.wfile.write(json.dumps({'data':[{'id':'sci-local-check','context_length':131072,'max_completion_tokens':1024}]}).encode())
 def do_POST(self):
  body=json.loads(self.rfile.read(int(self.headers.get('Content-Length',0))));requests.append(body)
  payload={'id':'sci-controlled-response','object':'chat.completion','created':1,'model':'sci-local-check',
   'choices':[{'index':0,'message':{'role':'assistant','content':'SCI_LOCAL_CHAT_OK'},'finish_reason':'stop'}],
   'usage':{'prompt_tokens':100,'completion_tokens':5,'total_tokens':105}}
  if body.get('stream'):
   first={**payload,'object':'chat.completion.chunk','choices':[{'index':0,'delta':{'role':'assistant','content':'SCI_LOCAL_CHAT_OK'},'finish_reason':None}]}
   last={**payload,'object':'chat.completion.chunk','choices':[{'index':0,'delta':{},'finish_reason':'stop'}]}
   data=('data: '+json.dumps(first)+'\n\ndata: '+json.dumps(last)+'\n\ndata: [DONE]\n\n').encode();kind='text/event-stream'
  else:data=json.dumps(payload).encode();kind='application/json'
  self.send_response(200);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)

