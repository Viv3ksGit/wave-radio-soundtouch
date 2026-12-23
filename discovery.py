import socket,time
from zeroconf import Zeroconf,ServiceBrowser,IPVersion
def find(iface):
    try:
        return _find(iface)
    except OSError:
        return set()

def _find(iface):
    found=set()
    class Listener:
        def add_service(self,z,t,name):
            info=z.get_service_info(t,name,timeout=1300)
            if info:found.update(info.parsed_addresses(IPVersion.V4Only))
        update_service=add_service
        def remove_service(self,*args): pass
    z=Zeroconf(interfaces=[iface],ip_version=IPVersion.V4Only)
    try:
        browser=ServiceBrowser(z,['_soundtouch._tcp.local.','_bose._tcp.local.'],Listener())
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
            sock.bind((iface,0))
            sock.setsockopt(socket.IPPROTO_IP,socket.IP_MULTICAST_IF,socket.inet_aton(iface))
            sock.settimeout(.3)
            for target in ('urn:schemas-upnp-org:device:MediaRenderer:1','urn:schemas-upnp-org:device:SoundTouch:1'):
                msg=f'M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: "ssdp:discover"\r\nMX: 2\r\nST: {target}\r\n\r\n'
                sock.sendto(msg.encode(),('239.255.255.250',1900))
            end=time.monotonic()+4
            while time.monotonic()<end:
                try:
                    data,(ip,_)=sock.recvfrom(8192)
                    if any(k in data.lower() for k in (b'bose',b'soundtouch',b':8091/')):found.add(ip)
                except socket.timeout:pass
    finally:z.close()
    return found
