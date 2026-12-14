"""
core/access.py - keeps the dashboard off the internet.

Owner: tech lead (Stewart).

For real WhatsApp, the laptop is reachable from the internet through an ngrok or
Cloudflare tunnel, so Twilio can call /whatsapp. That tunnel would also expose the
dashboard (photos, case details) to anyone who finds the link, and there is no login
(logins are out of scope). So requests that come through a tunnel may only reach the
paths in PUBLIC_PATHS. The dashboard keeps working on the laptop itself and on the
same Wi-Fi (e.g. a teammate's phone at the booth).

Set ALLOW_REMOTE_DASHBOARD=true in .env only if you really need the dashboard online.
On the public demo website (PUBLIC_DEMO=true, pretend data only) everything is open except /dev/.
"""

import ipaddress

from fastapi import Request
from fastapi.responses import PlainTextResponse

from core import config

PUBLIC_PATHS = ("/whatsapp", "/health")
TUNNEL_HEADERS = ("x-forwarded-for", "x-forwarded-host", "cf-connecting-ip", "ngrok-trace-id")


def _local_host(host):
    host = host.strip().lower()
    if host.startswith("["):                       # [::1]:8000
        host = host[1:host.find("]")]
    elif host.count(":") == 1:                     # localhost:8000
        host = host.split(":")[0]
    if "." not in host and ":" not in host:        # localhost, testserver, laptop name
        return True
    if host.endswith(".local"):
        return True
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return False                               # a real domain, e.g. abc.ngrok-free.app
    return address.is_private or address.is_loopback


def from_tunnel(request: Request):
    if any(header in request.headers for header in TUNNEL_HEADERS):
        return True
    return not _local_host(request.headers.get("host", ""))


async def local_only_middleware(request: Request, call_next):
    path = request.url.path
    if config.PUBLIC_DEMO:
        # public demo website: everything is open except the developer test pages
        if path.startswith("/dev/"):
            return PlainTextResponse("Not found", status_code=404)
        return await call_next(request)
    if not config.ALLOW_REMOTE_DASHBOARD and from_tunnel(request) and not path.startswith(PUBLIC_PATHS):
        return PlainTextResponse("Not found", status_code=404)
    return await call_next(request)
