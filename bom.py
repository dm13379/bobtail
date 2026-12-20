"""从模块设计生成单板 BOM。python bom.py 在线刷新，--snapshot 复用已保存的嘉立创记录。"""
import argparse
import csv
import json
import re
import runpy
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import requests


ROOT = Path(__file__).resolve().parent
SNAPSHOT = ROOT / "docs" / "jlc-stock.json"
FIELDS = ("componentCode", "componentModelEn", "componentBrandEn", "componentSpecificationEn",
          "overseasStockCount", "assemblyMode", "componentLibraryType", "xrayFlag",
          "fixtureFlag", "needAuditFlag", "specialComponentFee", "isBuyComponent")


def lookup(code):
    record = {"url": f"https://jlcpcb.com/partdetail/{code}",
              "checked": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    try:
        page = requests.get(record["url"], timeout=20)
        page.raise_for_status()
        # JLCPCB 把同一物料的装配和库存字段拆到多个 componentInfo 记录。
        chunks = re.findall(r"self\.__next_f\.push\((\[1,.*?\])\)</script>", page.text)
        data = "".join(json.loads(chunk)[1] for chunk in chunks)
        for marker in re.finditer(r'"componentInfo":\{', data):
            part, _ = json.JSONDecoder().raw_decode(data[marker.end() - 1:])
            if part.get("componentCode") == code:
                record.update({k: part[k] for k in FIELDS if part.get(k) not in (None, "$undefined")})
        if "componentCode" not in record:
            record["error"] = "详情页无该编号记录"
    except (requests.RequestException, json.JSONDecodeError) as error:
        record["error"] = str(error)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", action="store_true")
    args = parser.parse_args()
    groups = defaultdict(list)
    seen = set()
    demand = Counter()
    with (ROOT / "docs" / "jlc-matches.csv").open(encoding="utf-8-sig", newline="") as file:
        reader = csv.reader(file)
        next(reader)
        matches = {(maker, model): code for maker, model, code in reader}

    def add(ref, mpn, manufacturer, lcsc, value, footprint, x, y, rotation, pins):
        if ref in seen:
            raise ValueError(f"位号重复 {ref}")
        seen.add(ref)
        code = (lcsc or matches.get((manufacturer, mpn), "")).strip().upper()
        groups[mpn, manufacturer, code, value, footprint].append(ref)
        demand[code] += 1

    for path in sorted((ROOT / "modules").glob("*.py")):
        if not path.stem.startswith("_"):
            runpy.run_path(str(path))["build"](add)
    if not groups:
        raise ValueError("没有模块器件")
    codes = sorted(c for c in demand if re.fullmatch("C[0-9]+", c))
    if args.snapshot:
        catalog = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    else:
        with ThreadPoolExecutor(max_workers=4) as pool:
            catalog = dict(zip(codes, pool.map(lookup, codes)))
        SNAPSHOT.write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    rows = []
    for (mpn, maker, code, value, footprint), refs in groups.items():
        part = catalog.get(code, {})
        model = part.get("componentModelEn", "")
        stock = part.get("overseasStockCount")
        notes = []
        if code not in codes:
            state = "无有效编号，待匹配或外采"
        elif not model:
            state = "未核实编号"
        elif model.casefold() != mpn.casefold():
            state = "型号不一致，禁止按此编号下单"
        elif not isinstance(stock, int):
            state = "未核实库存"
        elif stock == 0:
            state = "缺货，需外采或等补货"
        elif stock < demand[code]:
            state = "不足一板"
        else:
            state = "页面库存满足一板"
        if state != "页面库存满足一板":
            notes.append(state)
        if part.get("isBuyComponent") == "0":
            notes.append("采购受限")
        if part.get("assemblyMode") != "smtWeld" or "_THT" in footprint or "ThroughHole" in footprint:
            notes.append("核实装配方式及手焊需求")
        for field, label in (("xrayFlag", "X光"), ("fixtureFlag", "治具"),
                             ("needAuditFlag", "需审核"), ("specialComponentFee", "特殊费用")):
            if part.get(field):
                notes.append(label)
        rows.append([",".join(sorted(refs)), len(refs), value, footprint, maker, mpn, code, state,
                     stock, model, part.get("componentBrandEn"), part.get("componentSpecificationEn"),
                     part.get("componentLibraryType"), part.get("assemblyMode"), part.get("checked"),
                     part.get("url"), "；".join(notes)])
    for filename, records in (("BOM.csv", rows), ("BOM-exceptions.csv", [r for r in rows if r[-1]])):
        with (ROOT / filename).open("w", encoding="utf-8-sig", newline="") as file:
            out = csv.writer(file)
            out.writerow(["位号", "单板数量", "参数", "封装", "制造商", "制造商型号", "嘉立创编号",
                          "核查状态", "该编号海外库存", "网页型号", "网页品牌", "网页封装", "库类型",
                          "装配模式", "查询时间UTC", "来源", "例外事项"])
            out.writerows(records)
    print(len(seen), "件", len(rows), "行", Counter(r[7] for r in rows))


if __name__ == "__main__":
    main()
