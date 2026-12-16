"""Logger CSV import. Missing channels remain missing; sparse meter readings stay sparse."""

import csv
import re
from datetime import datetime
from io import StringIO
from pathlib import Path

import numpy as np

from .model import check

SENSORS = [f"P{i:02}" for i in range(1, 7)]
ALIASES = {
    "t": ("t", "time", "clock", "时间", "時間", "時刻", "timestamp"),
    "Tw": (
        "tw",
        "twire",
        "t_wire",
        "wiretemp",
        "线温",
        "发热线温度",
        "発熱線温度",
        "htr温度",
    ),
    "Ta": ("ta", "t_amb", "ambient", "周囲温度", "环境温度", "室温"),
    "V": ("u", "v", "voltage", "电压", "電圧"),
    "I": ("i", "current", "电流", "電流"),
    "Cu": ("cu", "tcu", "t_cu", "copper", "銅板温度", "铜板温度"),
    "Power": ("power", "有功功率", "電力"),
    "Wh": ("wh", "energy", "積算電力"),
    "Flux": ("flux", "熱流束", "热流密度"),
}
UNITS = {
    "t": ["s", "ms"],
    "V": ["V", "mV"],
    "I": ["A", "mA"],
    "Power": ["W", "mW"],
    "Wh": ["Wh", "J"],
    "Flux": ["W/m²", "kW/m²"],
}
for j, s in enumerate(SENSORS, 1):
    ALIASES[s] = (
        s.lower(),
        f"p{j}",
        f"t{j}",
        f"cu{j}",
        f"t_cu{j}",
        f"铜板{j}",
        f"銅板{j}",
        f"ch{j}",
    )
    ALIASES["Flux" + str(j)] = (f"flux{j}", f"熱流束{j}", f"热流密度{j}")
    UNITS["Flux" + str(j)] = UNITS["Flux"]


def units(key):
    return UNITS.get(key, ["°C", "K"])


def read_csv(path):
    return parse_csv(Path(path).read_bytes())


def parse_csv(raw):
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp932")
    rows = [r for r in csv.reader(StringIO(text)) if r and any(v.strip() for v in r)]
    check(
        len(rows) >= 3
        and len(set(rows[0])) == len(rows[0])
        and all(len(r) == len(rows[0]) for r in rows),
        "CSV の列名、行数、区切りを確認してください",
    )
    return rows[0], rows[1:]


def suggest(headers):
    result = {}
    for head in headers:
        h = re.sub(r"[\s()\[\]°]", "", head.lower()).replace("℃", "c")
        for key, names in ALIASES.items():
            found = False
            for unit in ["", *units(key)]:
                suffix = unit.lower().replace("°", "")
                if suffix and not h.endswith(suffix):
                    continue
                if h.removesuffix(suffix).rstrip("_") in names:
                    result[key] = (head, unit or units(key)[0])
                    found = True
                    break
            if found:
                break
    return result


def convert(headers, rows, mapping=None, tp=False):
    mapping = suggest(headers) if mapping is None else mapping
    used = [m[0] for m in mapping.values()]
    check(len(used) == len(set(used)), "同じ列を複数のセンサーに割り当てられません")
    result = {}
    for key, (name, unit) in mapping.items():
        check(unit in units(key), "単位を確認してください")
        col = headers.index(name)
        values = [r[col].strip() for r in rows]
        try:
            a = np.array([float(v) if v else np.nan for v in values])
        except ValueError:
            check(key == "t", f"非数値の列 {name}")
            dates = [datetime.fromisoformat(v) for v in values]
            a = np.array([(v - dates[0]).total_seconds() for v in dates])
            unit = "s"
        sparse = tp and key not in ("t", "Tw")
        check(
            np.isfinite(a).all() or (sparse and not np.isinf(a).any()),
            f"欠測を確認してください {name}",
        )
        if unit == "K":
            a -= 273.15
        a *= {"ms": 0.001, "mV": 0.001, "mA": 0.001, "mW": 0.001, "J": 1 / 3600}.get(
            unit, 1000 if unit == "kW/m²" else 1
        )
        result[key] = a
    check(
        "t" in result and len(rows) >= 2 and np.all(np.diff(result["t"]) > 0),
        "時間は厳密な昇順で指定してください",
    )
    if tp:
        check(
            "Tw" in result and any(k in result for k in SENSORS),
            "線温と銅板温度の割り当てが必要です",
        )
    else:
        check(
            "V" in result and ("I" in result or "Tw" in result),
            "電圧と電流または線温が必要です",
        )
    return result


def write_csv(path, rows):
    rows = list(rows)
    keys = dict.fromkeys(k for row in rows for k in row)
    with Path(path).open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)
