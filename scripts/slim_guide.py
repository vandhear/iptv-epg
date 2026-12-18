#!/usr/bin/env python3
"""Уменьшает guide.xml, чтобы он не перегружал слабый ТВ-процессор.

Что делает:
  - оставляет только передачи из короткого окна: [сейчас - BACK_H ... сейчас + AHEAD_H]
  - убирает описания (<desc>), категории и прочие тяжёлые поля, оставляет название
  - выбрасывает каналы без передач
  - пишет компактный XML без отступов

Использование:
    python3 slim_guide.py <вход.xml> <выход.xml> [AHEAD_H=30] [BACK_H=3] [KEEP_DESC=0]
"""
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone


def parse_xmltv_time(value: str) -> datetime:
    value = value.strip()
    fmt = "%Y%m%d%H%M%S %z" if " " in value else "%Y%m%d%H%M%S"
    dt = datetime.strptime(value, fmt)
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    src, dst = sys.argv[1], sys.argv[2]
    ahead_h = float(sys.argv[3]) if len(sys.argv) > 3 else 30
    back_h = float(sys.argv[4]) if len(sys.argv) > 4 else 3
    keep_desc = (sys.argv[5] == "1") if len(sys.argv) > 5 else False

    now = datetime.now(timezone.utc)
    lo, hi = now - timedelta(hours=back_h), now + timedelta(hours=ahead_h)

    root = ET.parse(src).getroot()
    out = ET.Element("tv", root.attrib)

    channels = {c.get("id"): c for c in root.findall("channel")}
    used = set()
    total = kept = 0

    for prog in root.findall("programme"):
        total += 1
        try:
            start = parse_xmltv_time(prog.get("start"))
            stop = parse_xmltv_time(prog.get("stop") or prog.get("start"))
        except (TypeError, ValueError):
            continue
        if stop < lo or start > hi:
            continue
        slim = ET.Element("programme", {k: v for k, v in prog.attrib.items()
                                        if k in ("start", "stop", "channel")})
        title = prog.find("title")
        if title is not None and (title.text or "").strip():
            t = ET.SubElement(slim, "title", {"lang": title.get("lang", "ru")})
            t.text = title.text.strip()
        if keep_desc:
            desc = prog.find("desc")
            if desc is not None and (desc.text or "").strip():
                d = ET.SubElement(slim, "desc", {"lang": desc.get("lang", "ru")})
                d.text = desc.text.strip()[:300]
        out.append(slim)
        used.add(prog.get("channel"))
        kept += 1

    # каналы вставляем перед передачами, как в стандартном XMLTV
    for idx, cid in enumerate(sorted(i for i in used if i in channels)):
        ch = channels[cid]
        slim_ch = ET.Element("channel", {"id": cid})
        name = ch.find("display-name")
        if name is not None:
            ET.SubElement(slim_ch, "display-name").text = name.text
        out.insert(idx, slim_ch)

    ET.ElementTree(out).write(dst, encoding="UTF-8", xml_declaration=True)
    print(f"передач: {total} -> {kept}; каналов с программой: {len(used)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
