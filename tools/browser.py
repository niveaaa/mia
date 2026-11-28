import webbrowser
import ipaddress
import socket
from urllib.parse import urlparse


def open_website(url: str):
    try:
        parsed = urlparse(url)
        host = parsed.hostname
        if parsed.port is not None and not 1 <= parsed.port <= 65535:
            raise ValueError
    except ValueError:
        return {"ok": False, "error": "That URL is malformed."}
    if parsed.scheme not in ("http", "https") or not host or parsed.username or parsed.password:
        return {"ok": False, "error": "Only complete http:// or https:// URLs are allowed."}
    if host == "localhost" or host.endswith((".localhost", ".local")):
        return {"ok": False, "error": "Local network addresses are not allowed."}
    try:
        address = ipaddress.ip_address(host)
        if not address.is_global:
            return {"ok": False, "error": "Local or non-public IP addresses are not allowed."}
    except ValueError:
        try:
            addresses = {
                ipaddress.ip_address(info[4][0])
                for info in socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)
            }
        except (OSError, ValueError):
            return {"ok": False, "error": "The website hostname could not be resolved safely."}
        if not addresses or any(not address.is_global for address in addresses):
            return {"ok": False, "error": "The website hostname resolves to a local or non-public address."}
    opened = webbrowser.open(url)
    return {"ok": bool(opened), "message": "Opened the website in your default browser." if opened else "The browser did not confirm opening the URL."}
