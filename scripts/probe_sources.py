"""Collect public source evidence; no feed generation or automatic publication."""
from pathlib import Path
from urllib.parse import urljoin, urlsplit
import json
import re
import hashlib
import requests
from bs4 import BeautifulSoup

OUT = Path("research-output")
OUT.mkdir(exist_ok=True)
SOURCES = {
    "operator": "https://cortadistancia.com.co/?page_id=674",
    "municipal_index": "https://cucuta.gov.co/estructuracion-del-sistema-estrategico-de-transporte-publico-y-el-plan-de-movilidad-sostenible-y-segura-del-area-metropolitana-de-cucuta/",
    "diagnosis": "https://cucuta.gov.co/wp-content/uploads/2023/02/PAF024-UT-2-GEN-INF-BIM-Informe-Etapa-II-Diagnostico-PMSS-2.2_TOMO-II.pdf",
    "formulation": "https://cucuta.gov.co/wp-content/uploads/2023/02/PAF024-UT-7-GEN-INF-BIM-Informe-Fomulacion-PMSS_Tomo2.pdf",
    "gis": "https://ide.cucuta.gov.co/ideep_datos_abiertos/",
    "resolutions": "https://amc.gov.co/amc/resoluciones-metropolitanas/",
    "guasimales149": "https://amc.gov.co/amc/download/resolucion-149-reestructuracion-de-rutas-transportes-guasimales-sa/?wpdmdl=13508",
    "guasimales047": "https://amc.gov.co/amc/download/resolucion-047-se-deja-sin-efecto-res-149-2023-transguasimales/?wpdmdl=13911",
    "cross_border": "https://amc.gov.co/amc/download/17301/",
    "findeter": "https://www.findeter.gov.co/convocatorias/paf-amc-c-024-2021",
    "technical_annex": "https://www.findeter.gov.co/system/files/convocatorias/PAF-AMC-C-024-2021/anexo_tecnico.pdf",
    "catalogue": "https://issuu.com/mittcucuta/docs/catalogo_rtp_mitt_cucuta",
}
SESSION = requests.Session()
SESSION.headers["User-Agent"] = "ColombiaTransit source research (public documents)"
MAX_BYTES = 100 * 1024 * 1024

def fetch(key, url):
    record = {"key": key, "url": url}
    try:
        with SESSION.get(url, timeout=(10, 25), stream=True) as response:
            record.update(status=response.status_code, final_url=response.url,
                          content_type=response.headers.get("Content-Type", ""))
            response.raise_for_status()
            body = bytearray()
            for chunk in response.iter_content(65536):
                body.extend(chunk)
                if len(body) > MAX_BYTES:
                    raise ValueError("download exceeds size limit")
        record["bytes"] = len(body)
        record["sha256"] = hashlib.sha256(body).hexdigest()
        if body.startswith(b"%PDF"):
            (OUT / (key + ".pdf")).write_bytes(body)
            record["kind"] = "pdf"
        elif "text/html" in record["content_type"]:
            soup = BeautifulSoup(bytes(body), "html.parser")
            record["kind"] = "html"
            record["title"] = soup.title.get_text(strip=True) if soup.title else ""
            links = []
            for tag in soup.select("a[href], iframe[src]"):
                link = urljoin(record["final_url"], tag.get("href") or tag.get("src"))
                if urlsplit(link).scheme not in {"https", "http"}:
                    continue
                label = tag.get_text(" ", strip=True)
                if re.search(r"\.pdf|\.kml|\.kmz|\.zip|\.shp|\.gdb|\.geojson|\.png|\.jpg|\.jpeg|mapserver|featureserver|geoserver|mymaps|maps/d/|wpdmdl|/download/|ruta|paradero|anexo|transporte|geovisor", link + " " + label, re.I):
                    links.append({"label": label, "url": link})
            record["links"] = links
            (OUT / (key + "-links.json")).write_text(json.dumps(links, ensure_ascii=False, indent=2), encoding="utf-8")
        else:
            record["kind"] = "other"
    except (requests.RequestException, ValueError) as error:
        record["error"] = str(error)
    return record

def main():
    report = []
    for key, url in SOURCES.items():
        result = fetch(key, url)
        report.append(result)
        print(key, result.get("status"), result.get("kind"), result.get("error", ""), flush=True)
        (OUT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    operator = next(r for r in report if r["key"] == "operator")
    images = [link for link in operator.get("links", []) if re.search(r"\.(png|jpe?g)$", urlsplit(link["url"]).path, re.I)]
    (OUT / "operator-map-index.json").write_text(json.dumps(images, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Operator linked image candidates:", len(images))
    print("Download results are research artifacts, not reviewed GTFS inputs.")

if __name__ == "__main__":
    main()
