import webbrowser
from urllib.parse import urlparse


def open_website(url: str):
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return {"ok": False, "error": "Only complete http:// or https:// URLs are allowed."}
    opened = webbrowser.open(url)
    return {"ok": bool(opened), "message": "Opened the website in your default browser." if opened else "The browser did not confirm opening the URL."}
