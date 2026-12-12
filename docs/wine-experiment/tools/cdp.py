#!/usr/bin/env python3
"""Minimal Chrome DevTools Protocol client (stdlib only).
usage: cdp.py <out.png>   -> screenshot + title/text of the web.whatsapp.com page"""
import base64, json, os, socket, struct, sys, urllib.request

PORT = 9222


def ws_connect(url):
    assert url.startswith('ws://')
    hostport, path = url[5:].split('/', 1)
    host, port = hostport.split(':')
    s = socket.create_connection((host, int(port)), timeout=30)
    key = base64.b64encode(os.urandom(16)).decode()
    req = (f'GET /{path} HTTP/1.1\r\nHost: {hostport}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n'
           f'Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n')
    s.sendall(req.encode())
    resp = b''
    while b'\r\n\r\n' not in resp:
        resp += s.recv(4096)
    if b' 101 ' not in resp.split(b'\r\n')[0]:
        raise RuntimeError(resp[:200])
    return s


def ws_send(s, text):
    data = text.encode()
    hdr = bytes([0x81])
    mask = os.urandom(4)
    n = len(data)
    if n < 126:
        hdr += bytes([0x80 | n])
    elif n < 65536:
        hdr += bytes([0x80 | 126]) + struct.pack('>H', n)
    else:
        hdr += bytes([0x80 | 127]) + struct.pack('>Q', n)
    s.sendall(hdr + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))


def recv_exact(s, n):
    buf = b''
    while len(buf) < n:
        chunk = s.recv(n - len(buf))
        if not chunk:
            raise EOFError
        buf += chunk
    return buf


def ws_recv(s):
    msg = b''
    while True:
        b0, b1 = recv_exact(s, 2)
        n = b1 & 0x7f
        if n == 126:
            n = struct.unpack('>H', recv_exact(s, 2))[0]
        elif n == 127:
            n = struct.unpack('>Q', recv_exact(s, 8))[0]
        payload = recv_exact(s, n)
        msg += payload
        if b0 & 0x80:
            return msg.decode('utf-8', 'replace')


def call(s, mid, method, params=None):
    ws_send(s, json.dumps({'id': mid, 'method': method, 'params': params or {}}))
    while True:
        m = json.loads(ws_recv(s))
        if m.get('id') == mid:
            return m


def main():
    out = sys.argv[1]
    pages = json.load(urllib.request.urlopen(f'http://127.0.0.1:{PORT}/json/list', timeout=10))
    page = next(p for p in pages if p.get('type') == 'page' and 'whatsapp' in (p.get('url') or ''))
    s = ws_connect(page['webSocketDebuggerUrl'])
    r = call(s, 1, 'Runtime.evaluate', {'expression': 'document.title + " || " + (document.body ? document.body.innerText.slice(0,300) : "")',
                                        'returnByValue': True})
    print('TEXTO:', r.get('result', {}).get('result', {}).get('value'))
    r = call(s, 2, 'Page.captureScreenshot', {'format': 'png'})
    data = r.get('result', {}).get('data')
    if data:
        open(out, 'wb').write(base64.b64decode(data))
        print('captura guardada en', out)
    else:
        print('sin captura:', str(r)[:300])


if __name__ == '__main__':
    main()
