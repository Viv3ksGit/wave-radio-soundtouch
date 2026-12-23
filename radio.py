import concurrent.futures, ipaddress, json, secrets, socket, ssl, sys, time, webbrowser
import urllib.request as web
from urllib.parse import urlsplit, urlencode
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from xml.etree import ElementTree as ET

PORT = 18767
HOME = f'http://127.0.0.1:{PORT}'
ctx = ssl.create_default_context()
try:
    import certifi
    ctx.load_verify_locations(certifi.where())
except ImportError:
    pass
local = web.build_opener(web.ProxyHandler({}))
sessions = {}
known = {}
networks = [ipaddress.ip_network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16','169.254.0.0/16')]

def private(ip):
    return any(ipaddress.IPv4Address(ip) in n for n in networks)

def public(url):
    p = urlsplit(url)
    if p.scheme not in ('http','https') or not p.hostname or p.username is not None:
        raise ValueError('Enter a public HTTP or HTTPS audio stream.')
    if any(not ipaddress.ip_address(a[4][0]).is_global for a in socket.getaddrinfo(p.hostname,p.port or 80)):
        raise ValueError('Only public station streams are supported.')
    return url

class Redirect(web.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        return super().redirect_request(req,fp,code,msg,headers,public(newurl))

internet = web.build_opener(Redirect(), web.HTTPSHandler(context=ctx))
def fetch(url):
    return internet.open(web.Request(public(url),headers={'User-Agent':'WaveRadio/1.0','Icy-MetaData':'0'}),timeout=10)

try:
    import segno
except ImportError:
    raise SystemExit('Install the dependencies with python -m pip install -r requirements.txt')

paired = {}

def search(q,field='name',offset=0):
    if field not in ('name','country','language','tag'):raise ValueError('Unknown filter')
    offset=max(0,int(offset))
    if field in ('language','tag'):q=q.lower()
    params = urlencode(dict(hidebroken='true',order='clickcount',reverse='true',limit=80,offset=offset,**({field:q} if q else {})))
    for host in ('all','de1','fi1'):
        try:
            with fetch(f'https://{host}.api.radio-browser.info/json/stations/search?{params}') as r:
                rows = json.loads(r.read(2000000))
            results = {}
            for row in rows:
                u = row['url_resolved'] or row['url']
                if row['codec'] in ('MP3','AAC','AAC+') and not row['hls'] and u.startswith(('https://','http://')):
                    results[u] = [row['name'].strip(), row['country']+' · '+row['codec'], u]
            return dict(rows=list(results.values()),more=len(rows)==80)
        except (OSError,ValueError,KeyError):
            continue
    raise ValueError('Radio Browser is unavailable. Try a featured station.')

def bose(ip,path,data=None,soap=False):
    headers = {'Content-Type':'text/xml; charset="utf-8"'}
    if soap:
        headers['SOAPACTION']='urn:schemas-upnp-org:service:AVTransport:1#SetAVTransportURI'
    req = web.Request(f'http://{ip}:{8091 if soap else 8090}/{path}',data.encode() if data else None,headers)
    with local.open(req,timeout=3) as r:
        body = r.read(131072)
    root = ET.fromstring(body) if body.strip() else ET.Element('ok')
    if root.tag in ('error','errors'):
        raise ValueError('SoundTouch rejected the command.')
    return root

def identify(ip):
    if not private(ip):
        raise ValueError('Enter a local speaker IPv4 address.')
    root = bose(ip,'info')
    if root.tag != 'info' or not root.get('deviceID'):
        raise ValueError('No SoundTouch found at that address.')
    known[ip] = root.findtext('name') or root.findtext('type') or 'SoundTouch'
    return known[ip]

def discover():
    found = set()
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
        sock.settimeout(.25)
        for target in ['urn:schemas-upnp-org:device:MediaRenderer:1','ssdp:all']:
            msg = f'M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: "ssdp:discover"\r\nMX: 2\r\nST: {target}\r\n\r\n'
            sock.sendto(msg.encode(),('239.255.255.250',1900))
        end = time.monotonic()+2.6
        while time.monotonic()<end:
            try:
                data,(ip,_) = sock.recvfrom(8192)
                if any(k in data.lower() for k in (b'bose',b'soundtouch',b'mediarenderer',b':8091/')):
                    found.add(ip)
            except socket.timeout:
                pass
    def check(ip):
        try:
            return [ip,identify(ip)]
        except Exception:
            return None
    from discovery import find
    interfaces=[ip for ip in socket.gethostbyname_ex(socket.gethostname())[2] if private(ip)]
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for addresses in pool.map(find,interfaces): found.update(addresses)
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        return list(filter(None,pool.map(check,found)))

def play(ip,url,row):
    url=public(url)
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
        sock.connect((ip,8090))
        host = sock.getsockname()[0]
    token = secrets.token_hex(18)
    link = f'http://{host}:{PORT}/live/{token}.mp3'
    body = f'''<?xml version="1.0" encoding="utf-8"?>
<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" s:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/">
<s:Body><u:SetAVTransportURI xmlns:u="urn:schemas-upnp-org:service:AVTransport:1">
<InstanceID>0</InstanceID><CurrentURIMetaData></CurrentURIMetaData><CurrentURI>{link}</CurrentURI>
</u:SetAVTransportURI></s:Body></s:Envelope>'''
    sessions[ip] = {'path':urlsplit(link).path,'url':url,'state':'Waiting for speaker','row':row}
    try:
        bose(ip,'AVTransport/Control',body,True)
    except Exception:
        sessions.pop(ip,None)
        raise ValueError('Wi-Fi playback failed on port 8091. Try PC audio with Bluetooth or AUX.')

def command(d):
    op,ip = d['op'],d.get('ip','')
    if op=='unpair':
        paired.clear()
        return
    if op=='pair' and ip in known:
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
            sock.connect((ip,8090))
            host=sock.getsockname()[0]
        if ip not in paired:paired[ip]=secrets.token_urlsafe(24)
        link=f'http://{host}:{PORT}/#'+paired[ip]
        return dict(link=link,qr=segno.make_qr(link).png_data_uri(scale=6))
    if op=='discover': return discover()
    if op=='search': return search(d['q'][:100],d.get('field','name'),d.get('offset',0))
    if op=='preview':
        path='/live/'+secrets.token_hex(18)+'.mp3'
        sessions['127.0.0.1']=dict(path=path,url=public(d['url']))
        return path
    if op=='connect': return identify(ip)
    if ip not in known: raise ValueError('Connect to your SoundTouch first.')
    if op=='volume':
        bose(ip,'volume',f'<volume>{max(0,min(100,int(d["value"])))}</volume>')
    elif op=='stop':
        if sessions.pop(ip,None):
            for state in ('press','release'):
                bose(ip,'key',f'<key state="{state}" sender="Gabbo">STOP</key>')
    elif op=='play':
        row=d['row']
        if len(row)!=3 or not all(isinstance(v,str) for v in row):raise ValueError('Invalid station')
        play(ip,row[2],row)
    elif op=='status':
        v = bose(ip,'volume')
        return dict(row=sessions.get(ip,{}).get('row'),name=known[ip],ip=ip,volume=int(v.findtext('actualvolume','0')),muted=v.findtext('muteenabled')=='true',
                    state=sessions.get(ip,{}).get('state','Ready'))

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def allowed(self):
        return self.client_address[0]=='127.0.0.1' and self.headers.get('Host')==HOME[7:]
    def mobile(self):
        host=self.connection.getsockname()[0]
        return private(self.client_address[0]) and self.headers.get('Host')==f'{host}:{PORT}'
    def reply(self,data,mime='application/json'):
        body = data if isinstance(data,bytes) else json.dumps(data).encode()
        self.send_response(200)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Frame-Options','DENY')
        self.end_headers()
        self.wfile.write(body)
    def do_POST(self):
        if not (self.allowed() or self.mobile()) or self.headers.get('Origin')!='http://'+self.headers.get('Host','') or self.path!='/api' or self.headers.get('Content-Type')!='application/json':
            return self.send_error(403)
        try:
            n = int(self.headers['Content-Length'])
            if not 0<n<16384: raise ValueError('Invalid request')
            d=json.loads(self.rfile.read(n))
            if not self.allowed():
                key=self.headers.get('X-Remote','')
                ip=next((i for i,k in paired.copy().items() if secrets.compare_digest(k,key)),None)
                if not ip or d.get('op') not in ('search','status','play','stop','volume'):
                    raise ValueError('Scan the Phone remote code on your PC to reconnect.')
                d['ip']=ip
            result=dict(data=command(d))
        except ValueError as e:
            result = dict(error=str(e))
        except Exception:
            result = dict(error='Connection failed. Check your Wi-Fi and speaker address.')
        self.reply(result)
    def do_GET(self):
        if (self.allowed() or self.mobile()) and self.path=='/':
            return self.reply(Path(__file__).with_name('index.html').read_bytes(),'text/html; charset=utf-8')
        if self.allowed() and self.path=='/health':
            return self.reply('WaveRadio')
        self.stream()
    def do_HEAD(self): self.stream()
    def stream(self):
        ip = self.client_address[0]
        session = sessions.get(ip)
        if not session or self.path!=session['path']:
            return self.send_error(404)
        try:
            with fetch(session['url']) as src:
                mime = src.headers.get_content_type()
                if mime not in ('audio/mpeg','audio/mp3','audio/aac','audio/aacp','audio/x-mpeg','application/octet-stream'):
                    raise ValueError()
                pc = ip=='127.0.0.1'
                if pc: self.protocol_version='HTTP/1.1'
                self.send_response(200)
                if pc:
                    self.send_header('Transfer-Encoding','chunked')
                    self.send_header('Cache-Control','no-store')
                self.send_header('Content-Type',mime)
                self.send_header('Connection','close')
                self.send_header('transferMode.dlna.org','Streaming')
                self.end_headers()
                if self.command=='HEAD': return
                while sessions.get(ip) is session:
                    chunk = src.read1(16384)
                    if not chunk: break
                    self.wfile.write((b'%x\r\n'%len(chunk))+chunk+b'\r\n' if pc else chunk)
                    session['state']='Streaming to speaker'
                session['state']='Stream ended'
        except (ConnectionResetError,BrokenPipeError,ConnectionAbortedError):
            session['state']='Speaker disconnected'
        except Exception:
            session['state']='Station unavailable · try another station'
            if not hasattr(self,'_headers_buffer'): self.send_error(502)

if __name__=='__main__':
    if '--discover' in sys.argv:
        print(discover())
    else:
        try:
            server = ThreadingHTTPServer(('',PORT),Handler)
        except OSError:
            with local.open(HOME+'/health',timeout=2) as r:
                if json.load(r)!='WaveRadio': raise
            webbrowser.open(HOME)
        else:
            print('Wave Radio  |  '+HOME+'\nKeep this window open while listening. Close it to quit.')
            if '--test' not in sys.argv: webbrowser.open(HOME)
            server.serve_forever()

