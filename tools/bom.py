"""Generate the board BOM and stock exceptions from the tscircuit parts list."""

import argparse
import csv
import json
import re
import subprocess
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "build/bom"
OUT = ROOT / "hardware"


def search(query):
    result = subprocess.run(
        ["tsci", "search", "--jlcpcb", "--json", query],
        capture_output=True, check=True, encoding="utf-8", timeout=60,
    )
    return json.loads(result.stdout)["results"]


def product(code):
    with urlopen(f"https://jlcpcb.com/partdetail/{code}", timeout=12) as res:
        page = res.read().decode("utf-8")
    records = re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)
    item = next((p for p in map(json.loads, records)
                 if p.get("@type") == "Product" and p["sku"] == code), None)
    if item is None:
        raise ValueError(f"{code}: JLCPCB returned no matching Product")
    # Match the requested SKU only. The page also lists stock for related products.
    details = {}
    pieces = re.findall(r'<script>self\.__next_f\.push\((.*?)\)</script>', page, re.S)
    stream = "".join(row[1] for row in map(json.loads, pieces) if row[0] == 1)
    for data in re.findall(r'\{"componentCode":"' + code + r'","componentModelEn":[^{}]+\}', stream):
        fields = json.loads(data)
        if "overseasStockCount" in fields and fields["componentModelEn"] == item["mpn"]:
            details = fields
            break
    return {
        "Manufacturer": item["brand"]["name"], "JLC MPN": item["mpn"],
        "Manufacturer URL": f"https://jlcpcb.com/partdetail/{code}",
        "JLC Package": details.get("componentSpecificationEn"),
        "JLC Availability": item["offers"]["availability"].split("/")[-1],
        "JLC Stock": details.get("overseasStockCount"),
        "Source": "JLCPCB",
    }


def catalog(mpn, code, refresh):
    path = CACHE / f"{code}.json"
    now = datetime.now(timezone.utc)
    if not refresh and path.exists():
        cached = json.loads(path.read_text(encoding="utf-8"))
        if cached["Checked UTC"].startswith(now.date().isoformat()) and cached["JLC Stock"] is not None:
            return cached
    try:
        info = product(code)
    except (OSError, ValueError, KeyError) as err:
        print(f"{code}: {err}, checking tscircuit catalog")
        hit = next((p for p in search(mpn) if "C" + str(p["lcsc"]) == code), None)
        if hit is None:
            hit = next((p for p in search(code) if "C" + str(p["lcsc"]) == code), None)
        if hit is None:
            raise
        qty = hit.get("stock")
        info = {
            "Source": "tsci search --jlcpcb", "JLC MPN": hit["mfr"],
            "JLC Package": hit["package"], "JLC Stock": qty,
            "JLC Availability": "" if qty is None else "InStock" if qty > 0 else "OutOfStock",
        }
    info["Checked UTC"] = now.isoformat(timespec="seconds")
    path.write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
    return info


def lookup(mpn, code, refresh):
    try:
        if not code:
            exact = [p for p in search(mpn) if p["mfr"].casefold() == mpn.casefold()]
            if not exact:
                return {"Status": "未找到精确料号"}
            code = "C" + str(max(exact, key=lambda p: p.get("stock") or 0)["lcsc"])
        if not re.fullmatch("C[0-9]+", code):
            raise ValueError(f"Invalid part code {code}")
        info = catalog(mpn, code, refresh)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as err:
        print(f"{mpn} {code}: {err}")
        return {"Status": "未核实"}
    if info["JLC MPN"].strip().casefold() != mpn.casefold():
        return {**info, "Status": "型号不符", "URL": f"https://jlcpcb.com/partdetail/{code}"}
    return {**info, "LCSC Part #": code, "URL": f"https://jlcpcb.com/partdetail/{code}"}


def main(refresh):
    parts = json.loads((ROOT / "build/parts.json").read_text(encoding="utf-8"))
    groups = defaultdict(list)
    codes = {}
    for part in parts:
        mpn = part["mpn"].strip()
        if not mpn:
            raise ValueError(f"{part['ref']} has no manufacturer part number")
        if code := part.get("lcsc"):
            if codes.setdefault(mpn, code) != code:
                raise ValueError(f"{mpn}: conflicting part numbers {codes[mpn]} and {code}")
        groups[mpn, part["footprint"]].append(part)

    CACHE.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(exist_ok=True)
    needed = Counter(p["mpn"].strip() for p in parts)
    with ThreadPoolExecutor(max_workers=4) as pool:
        stock = dict(zip(needed, pool.map(lambda m: lookup(m, codes.get(m), refresh), needed)))
    rows = []
    for (mpn, footprint), placement in sorted(groups.items()):
        info = stock[mpn]
        status = info.get("Status")
        if not status:
            if info["JLC Availability"] == "OutOfStock":
                status = "缺货"
            elif info["JLC Availability"] != "InStock" or info["JLC Stock"] is None:
                status = "库存数量未核实"
            elif info["JLC Stock"] < needed[mpn]:
                status = "单板库存不足"
            else:
                status = "单板有货"
        refs = sorted((p["ref"] for p in placement), key=lambda s:
                      [int(k) if k.isdigit() else k for k in re.split(r"(\d+)", s)])
        rows.append({
            "Designator": ",".join(refs), "Footprint": footprint, "Quantity": len(placement),
            "Value": " / ".join(sorted(set(p["value"] for p in placement))),
            "Manufacturer Part #": mpn,
            "URL": f"https://jlcpcb.com/parts/componentSearch?searchTxt={quote(mpn)}",
            **info, "Status": status,
        })
    exceptions = [row for row in rows if row["Status"] != "单板有货"]
    headers = ["Designator", "Footprint", "Quantity", "Value", "LCSC Part #", "Manufacturer",
               "Manufacturer Part #", "JLC MPN", "JLC Package", "JLC Availability", "JLC Stock",
               "Checked UTC", "Source", "Status", "URL", "Manufacturer URL"]
    for name, records in [("BOM.csv", rows), ("stock-exceptions.csv", exceptions)]:
        with (OUT / name).open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, headers)
            writer.writeheader()
            writer.writerows(records)
    print(f"{len(parts)} placements, {len(needed)} MPNs, {len(rows)} rows, {len(exceptions)} exceptions")
    for row in exceptions:
        print(row["Designator"], row["Manufacturer Part #"], row["Status"], row.get("JLC MPN", ""))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="ignore today's cached JLCPCB data")
    main(parser.parse_args().refresh)
