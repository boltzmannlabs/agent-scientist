"""Install controlled transports ONLY inside a disposable qualification assembly."""
import json


def write(build,routes):
    code='''import ipaddress,socket
import httpx,requests
ROUTES=ROUTE_TABLE
def route(url):
    value=httpx.URL(url)
    if value.host in ROUTES:
        path=value.path.removeprefix('/backend-api/codex')
        return str(httpx.URL(ROUTES[value.host]+path))
    if value.host not in {'127.0.0.1','localhost','::1'}:
        raise RuntimeError('Qualification blocked external HTTP traffic: '+value.host)
    return str(value)
original=httpx.HTTPTransport.handle_request
async_original=httpx.AsyncHTTPTransport.handle_async_request
def send(self,request):
    request.url=httpx.URL(route(request.url));return original(self,request)
async def send_async(self,request):
    request.url=httpx.URL(route(request.url));return await async_original(self,request)
httpx.HTTPTransport.handle_request=send
httpx.AsyncHTTPTransport.handle_async_request=send_async
requests_original=requests.sessions.Session.request
def request(self,method,url,*args,**kwargs):return requests_original(self,method,route(url),*args,**kwargs)
requests.sessions.Session.request=request
connect=socket.create_connection
def local_only(address,*args,**kwargs):
    host=str(address[0])
    if host!='localhost' and not ipaddress.ip_address(host).is_loopback:
        raise RuntimeError('Qualification blocked external socket')
    return connect(address,*args,**kwargs)
socket.create_connection=local_only
'''.replace('ROUTE_TABLE',repr(routes))
    (build/'sitecustomize.py').write_text(code)
    (build/'.sci-qualification-only.json').write_text(json.dumps({'disposable_test_transports':True,'hosts':sorted(routes)},indent=2)+'\n')
