"""Versioned, atomic, non-executable project archive and MATLAB exchange."""

import json
from dataclasses import fields, is_dataclass
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np
from PIL import Image

from .model import MODES, ROI, Calibration, Circuit, Edge, Item, Project, Thermal, check

TYPES = {
    t.__name__: t for t in (Project, Item, Thermal, Calibration, Edge, Circuit, ROI)
}


def fingerprint(project):
    """Check for unsaved edits, including arrays modified by a brush."""
    import hashlib

    def encode(v):
        if is_dataclass(v):
            return {f.name: getattr(v, f.name) for f in fields(v)}
        if isinstance(v, np.ndarray):
            return [
                v.dtype.str,
                v.shape,
                hashlib.sha256(np.ascontiguousarray(v)).hexdigest(),
            ]
        if isinstance(v, np.generic):
            return v.item()
        raise TypeError(type(v))

    return hashlib.sha256(json.dumps(project, default=encode).encode()).digest()


def validate(p):
    check(
        isinstance(p, Project) and p.mode in MODES and p.reference > 0,
        "工程ファイルが無効です",
    )
    check(len({i.id for i in p.items}) == len(p.items), "ID が重複しています")
    for i in p.items:
        check(not i.dirty, "配線を再解析してください")
        for mask, source in (
            (i.wire, i.image),
            (i.cold, i.image),
            (i.carrier, i.image),
            (i.raw_mask, i.raw),
        ):
            check(
                mask is None or (source is not None and mask.shape == source.shape[:2]),
                "マスクと画像が一致しません",
            )
    return p


def save(project, path):
    validate(project)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        temp = Path(tmp.name)
    try:
        with ZipFile(temp, "w", compression=ZIP_DEFLATED, compresslevel=4) as z:

            def encode(v):
                if is_dataclass(v):
                    return {
                        "$type": type(v).__name__,
                        "values": {f.name: getattr(v, f.name) for f in fields(v)},
                    }
                if isinstance(v, np.ndarray):
                    key = f"arrays/{len(z.filelist)}.npy"
                    buf = BytesIO()
                    np.save(buf, v, allow_pickle=False)
                    z.writestr(key, buf.getvalue())
                    return {"$array": key}
                if isinstance(v, np.generic):
                    return v.item()
                raise TypeError(type(v))

            z.writestr(
                "manifest.json",
                json.dumps(
                    {"version": 2, "project": project},
                    ensure_ascii=False,
                    default=encode,
                    allow_nan=False,
                ),
            )
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def load(path):
    path = Path(path)
    if path.suffix.lower() == ".json":
        return exchange(path)
    with ZipFile(path) as z:

        def decode(v):
            if set(v) == {"$array"}:
                return np.load(BytesIO(z.read(v["$array"])), allow_pickle=False)
            if set(v) == {"$type", "values"}:
                return TYPES[v["$type"]](**v["values"])
            return v

        data = json.loads(z.read("manifest.json"), object_hook=decode)
        check(data["version"] in (1, 2), "未知のファイル形式です")
        project = validate(data["project"])
        if data["version"] == 1:
            for item in project.items:
                if item.image is not None and any(
                    r["revision"] == item.revision for r in item.trials.values()
                ):
                    item.capture_frame()
        return project


def exchange(path):
    path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    check(data["format"] == "HTRExchange/1", "MATLAB 交換形式が無効です")
    r = data["roi"]
    vertices = (
        np.asarray(r["polyVerticesMM"]) - r["centerMM"]
        if r["shape"] == "poly"
        else None
    )
    roi = ROI(
        r["name"],
        r["centerMM"],
        r["sizeMM"],
        r["angleDeg"],
        r["shape"],
        vertices,
        r["ringSizesMM"],
    )
    project = Project(
        name=data["name"], roi=roi, mode=data["mode"], reference=data["reference"]
    )

    def vector(x):
        return tuple(np.atleast_1d(x).tolist())

    for row in data["items"]:

        def image(name, mask=False, row=row):
            if name not in row:
                return None
            filename = path.parent / row[name]
            check(
                filename.resolve().parent == path.parent.resolve(),
                "画像パスを確認してください",
            )
            with Image.open(filename) as im:
                return (
                    np.array(im.convert("L")) > 0
                    if mask
                    else np.array(im.convert("RGB"))
                )

        a, b, t, g = (row[k] for k in ("calibration", "circuit", "thermal", "graph"))
        i = Item(
            row["name"],
            row["id"],
            row["selected"],
            "#" + "".join(f"{round(x * 255):02x}" for x in row["color"]),
        )
        i.raw = image("rawImage")
        i.image = image("rectifiedImage")
        i.raw_mask = image("rawCarrierMask", True)
        i.carrier = image("carrierMask" if "carrierMask" in row else "padMask", True)
        i.wire = image("wireMask", True)
        i.cold = image("nonHeatingMask", True)
        i.cal = Calibration(
            a["pxPerMm"],
            a["originPx"],
            a["xAxisAngleDeg"],
            a["method"] if a["isCalibrated"] else "",
            a["scaleMismatchPct"],
            a,
            a.get("matrix"),
        )
        i.circuit = Circuit(
            b["V_rated_V"],
            b["P20_W"],
            b["dutyCycle"],
            b["alpha_per_C"],
            b["topology"],
            vector(b["branchR20_ohm"]),
            b["R20_ohm"],
            b["T_ref_C"],
            b["rtMode"],
            vector(b["polyCoeffs"]),
            vector(b["tableT_C"]),
            vector(b["tableR_ohm"]),
            vector(b["V_eval_list_V"]),
        )
        i.thermal = Thermal(
            t["sigma_mm"],
            t["eta_transfer"],
            t["m_cu_kg"],
            t["cp_cu_J_kgK"],
            t["R_loss_K_W"],
            t["C_th_J_K"],
            t["R_th_K_W"],
            t["diffusionMode"],
        )
        for key, old in {
            "t": "t_s",
            "V": "V_V",
            "I": "I_A",
            "Tw": "T_wire_C",
            "Cu": "T_cu_C",
            "Ta": "T_amb_C",
        }.items():
            if np.size(t[old]) and np.size(t["t_s"]):
                i.log[key] = np.broadcast_to(t[old], (len(t["t_s"]),)).copy()
        recs = g["edges"]
        for e in [recs] if isinstance(recs, dict) else recs:
            edge = Edge(e["ptsMM"], e["branchID"], e["isHeating"])
            check(
                abs(edge.length - e["lengthMM"]) <= max(1e-6, 0.001 * edge.length),
                "移行時の線長誤差",
            )
            i.edges.append(edge)
        i.counts = (
            g["endpointCount"],
            g["branchpointCount"],
            g["disconnectedComponentCount"],
        )
        i.complete = bool(i.edges)
        if "Cu" in i.log:
            i.log["unassigned"] = True
        project.items.append(i)
    return validate(project)
