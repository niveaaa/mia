import webbrowser
import ipaddress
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
        pass
    opened = webbrowser.open(url)
    return {"ok": bool(opened), "message": "Opened the website in your default browser." if opened else "The browser did not confirm opening the URL."}
