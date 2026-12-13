from pathlib import Path
from urllib.parse import urljoin, urlsplit
import json
import re
import requests
from bs4 import BeautifulSoup

OUT = Path("operator-research")
OUT.mkdir(exist_ok=True)
PAGES = {
    "coomicro": "https://coomicroltda.com.co/nuestras-rutas/",
    "transoriental": "https://www.transoriental.com.co/Acercade.html",
    "cooptransoriente": "https://www.cooptransoriente.com/",
}
session = requests.Session()
session.headers["User-Agent"] = "ColombiaTransit public route map research"
report = {}
for name, url in PAGES.items():
    try:
        r = session.get(url, timeout=30)
        r.raise_for_status()
        (OUT / f"{name}.html").write_bytes(r.content)
        soup = BeautifulSoup(r.content, "html.parser")
        links = []
        for tag in soup.select("script[src], iframe[src], a[href], link[href], img[src], [data-src]"):
            raw = tag.get("src") or tag.get("href") or tag.get("data-src")
            if not raw:
                continue
            link = urljoin(r.url, raw)
            if urlsplit(link).scheme not in {"https", "http"}:
                continue
            links.append({"tag": tag.name, "url": link, "label": tag.get_text(" ", strip=True)[:300]})
        report[name] = {"url": r.url, "links": links}
        print(name, r.status_code, "links", len(links), flush=True)
        for i, link in enumerate(links):
            u = link["url"]
            same_host = urlsplit(u).netloc.removeprefix("www.") == urlsplit(r.url).netloc.removeprefix("www.")
            geographic = bool(re.search(r"\\.(kml|kmz|geojson|gpx|json)(?:\\?|$)|maps/d/|mymaps|mapserver|featureserver", u, re.I))
            script = link["tag"] == "script" and same_host
            if geographic or script or link["tag"] == "iframe":
                print(name, link["tag"], u, flush=True)
            if not (same_host and (geographic or script)):
                continue
            try:
                with session.get(u, timeout=20, stream=True) as a:
                    a.raise_for_status()
                    body = bytearray()
                    for chunk in a.iter_content(65536):
                        body.extend(chunk)
                        if len(body) > 10 * 1024 * 1024:
                            raise ValueError("asset too large")
                suffix = Path(urlsplit(u).path).suffix or ".txt"
                dest = f"{name}-{i}{suffix}"
                (OUT / dest).write_bytes(body)
                link["local_file"] = dest
                if geographic:
                    print("GEO ASSET", dest, len(body), flush=True)
            except (requests.RequestException, ValueError) as e:
                link["error"] = str(e)
        for i, script in enumerate(soup.find_all("script")):
            if not script.get("src") and script.get_text(strip=True):
                (OUT / f"{name}-inline-{i}.js").write_text(script.get_text(), encoding="utf-8")
    except requests.RequestException as e:
        report[name] = {"error": str(e)}
(OUT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
