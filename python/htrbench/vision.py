"""Rectification, dark-ridge segmentation, editing and ordered metric chains."""

from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image, ImageOps
from scipy import ndimage as ndi
from skimage.morphology import skeletonize

from .model import Calibration, Edge, check


def read_image(path):
    with Image.open(path) as im:
        return np.array(ImageOps.exif_transpose(im).convert("RGB"))


def crop_item(item, corners):
    """Make a local analysis copy without modifying the original or its electrical scope."""
    from .model import Item

    h, w = item.raw.shape[:2]
    xy = np.rint(np.clip(np.asarray(corners) - 1, [0, 0], [w - 1, h - 1])).astype(int)
    x, y = xy.min(axis=0)
    b, t = xy.max(axis=0) + 1
    check(min(t - y, b - x) >= 40, "範囲を広げてください")
    new = Item(
        item.name + " ・部分",
        selected=False,
        raw=item.raw[y:t, x:b].copy(),
        crop={"source": item.id, "rect": [int(x + 1), int(y + 1), int(b), int(t)]},
    )
    if item.raw_mask is not None:
        new.raw_mask = item.raw_mask[y:t, x:b].copy()
    return new


def disk(r):
    return cv.getStructuringElement(cv.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))


def carrier(image):
    h, w = image.shape[:2]
    n = min(h, w)
    check(n >= 40, "写真が小さすぎます")
    border = np.ones((h, w), bool)
    k = max(2, round(0.03 * n))
    border[k:-k, k:-k] = False
    rgb = image.reshape(h, w, -1).astype(np.float32) / 255
    diff = rgb - np.median(rgb[border], axis=0)
    dist = cv.GaussianBlur(np.sqrt(np.mean(diff**2, axis=-1)), (0, 0), 1.2)
    d = np.median(dist[border])
    mask = (dist > max(0.045, d + 4 * np.median(abs(dist[border] - d)))).astype("uint8")
    mask = cv.morphologyEx(mask, cv.MORPH_CLOSE, disk(max(2, round(n / 100))))
    mask = cv.morphologyEx(
        ndi.binary_fill_holes(mask).astype("uint8"),
        cv.MORPH_OPEN,
        disk(max(2, round(n / 50))),
    )
    count, lab, stats, _ = cv.connectedComponentsWithStats(mask)
    message = "載体を識別できません。手動で輪郭を指定してください"
    check(count > 1, message)
    mask = lab == (1 + np.argmax(stats[1:, 4]))
    check(0.04 <= mask.mean() <= 0.94, message)
    for axis in [0, 1]:
        coverage = mask.sum(axis=axis)
        ids = np.flatnonzero(coverage >= 0.12 * coverage.max())
        view = mask.T if axis == 0 else mask
        view[: ids[0]] = False
        view[ids[-1] + 1 :] = False
    check(mask[border].mean() <= 0.35, message)
    return mask


def scale_fit(points, distances):
    pairs = np.asarray(points, float).reshape(2, 2, 2)
    lengths = np.linalg.norm(pairs[:, 1] - pairs[:, 0], axis=1)
    ref = np.asarray(distances, float)
    check(
        min(lengths) >= 2
        and ref.shape == (2,)
        and min(ref) > 0
        and np.isfinite(ref).all(),
        "基準線を 2 本指定してください",
    )
    k = float(lengths @ ref / (lengths @ lengths))
    return k, float(100 * np.max(abs(k * lengths / ref - 1)))


def rectify(
    item, scale, points, dimensions, corners=None, refs=None, retain=False, roi=None
):
    """Commit only after the complete image and carrier were successfully warped."""
    h, w = item.raw.shape[:2]
    points = np.asarray(points, float).reshape(4, 2)
    check(
        scale > 0 and min(dimensions) > 0 and np.isfinite([scale, *dimensions]).all(),
        "実測値と解像度を確認してください",
    )
    error = None
    meta = {"points": points, "dimensions": dimensions}
    if corners:
        turns = np.diff(np.vstack([points, points[:1]]), axis=0)
        cross = np.linalg.det(np.stack([turns, np.roll(turns, -1, axis=0)], axis=1))
        check(
            ((cross > 1).all() or (cross < -1).all())
            and cv.contourArea(points.astype("float32")) >= 25,
            "左上・右上・右下・左下の順に指定してください",
        )
        sw, sh = np.rint(np.array(dimensions) * scale)
        check(min(sw, sh) >= 2, "参照矩形が小さすぎます")
        H = cv.getPerspectiveTransform(
            points.astype("float32"), np.float32([[0, 0], [sw, 0], [sw, sh], [0, sh]])
        )
        if refs is not None:
            refpoints, dist = refs
            scale_fit(refpoints, dist)
            mapped = cv.perspectiveTransform(
                np.array(refpoints, float).reshape(2, 2, 2), H
            )
            error = float(
                100
                * np.max(
                    abs(
                        np.linalg.norm(mapped[:, 0] - mapped[:, 1], axis=1)
                        / scale
                        / dist
                        - 1
                    )
                )
            )
            meta["refs"] = refs
        x, y, b, t = 1, 1, w, h
        if item.raw_mask is not None:
            j, i = np.nonzero(item.raw_mask)
            check(i.size, "載体が空です")
            x, y, b, t = i.min() + 1, j.min() + 1, i.max() + 1, j.max() + 1
        bounds = np.array([[x, y], [b, y], [b, t], [x, t]], float)
        z = bounds @ H[2, :2] + H[2, 2]
        check((z > 1e-9).all() or (z < -1e-9).all(), "投影が不安定です")
        warped = cv.perspectiveTransform(bounds[None, :, :], H)[0]
        off = np.floor(warped.min(axis=0) + 1e-7)
        size = np.ceil(warped.max(axis=0) - 1e-7) - off
        method = "projective"
    else:
        factor, error = scale_fit(points, dimensions)
        factor *= scale
        H = np.diag([factor, factor, 1.0])
        size = np.rint(np.array([w, h]) * factor)
        off = np.zeros(2)
        method = "scale"
    check(
        np.all(size >= 2) and np.all(size <= [8 * w, 8 * h]) and size.prod() < 65e6,
        "出力画像が範囲外です。基準点と px/mm を確認してください",
    )
    # Convert one-based inputs to OpenCV image indices.
    target = np.eye(3)
    target[:2, 2] = -off - 0.5 if corners else -np.ones(2)
    matrix = target @ H @ np.array([[1, 0, 1], [0, 1, 1], [0, 0, 1]])
    shape = tuple(map(int, size))
    image = cv.warpPerspective(item.raw, matrix, shape)
    mask = (
        None
        if item.raw_mask is None
        else cv.warpPerspective(
            item.raw_mask.astype("uint8"), matrix, shape, flags=cv.INTER_NEAREST
        )
        > 0
    )
    new = Calibration(scale, tuple(size / 2), 0, method, error, meta, matrix)
    edges, plans, wire, cold, counts = [], {}, None, None, (0, 0, 0)
    if retain:
        from .projection import move_roi, projector, transfer

        check(
            item.cal.method
            and not item.dirty
            and "outputOffsetPx" not in item.cal.refs,
            "写真の初回校正・旧形式・未解析の配線では再投影できません",
        )
        if item.cal.matrix is None:
            check(item.image.shape == item.raw.shape, "旧画像の変換情報が必要です")
            transform = matrix
        else:
            transform = matrix @ np.linalg.inv(item.cal.matrix)
        edges, plans = transfer(item, new, transform)
        if roi is not None:
            roi = move_roi(roi, projector(item.cal, new, transform))
        for edge in edges:
            px = new.px(edge.points)
            check(
                np.all(px >= 0.49) and np.all(px <= size + 0.51),
                "再投影後の配線が画像外です。基準点と載体を確認してください",
            )

        def warp(data):
            if data is not None:
                return (
                    cv.warpPerspective(
                        data.astype("uint8"), transform, shape, flags=cv.INTER_NEAREST
                    )
                    > 0
                )
            return None

        wire, cold = warp(item.wire), warp(item.cold)
        counts = item.counts
    item.cal = new
    item.image, item.carrier = image, mask
    item.wire, item.cold = wire, cold
    item.edges, item.plans, item.counts = edges, plans, counts
    item.dirty = item.complete = False
    item.revision += 1
    return roi


def extract(
    image,
    width=5,
    sensitivity=0.55,
    structure=1,
    channel="gray",
    flat=False,
    mask=None,
    min_area=8,
):
    """Scale-normalized Hessian dark ridge response with a local contrast gate."""
    if image.dtype != np.uint8:
        image = (np.clip(image, 0, 1) * 255).astype("uint8")
    if image.ndim == 2:
        src = image
    elif channel == "gray":
        src = cv.cvtColor(image, cv.COLOR_RGB2GRAY)
    elif channel in ("R", "G", "B"):
        src = image[:, :, "RGB".index(channel)]
    else:
        src = cv.cvtColor(image, cv.COLOR_RGB2LAB)[:, :, "Lab".index(channel)]
    if flat:
        n = max(5, round(min(src.shape) / 12))
        src = cv.addWeighted(src, 1, cv.blur(src, (n, n)), -1, 128)
    gray = cv.createCLAHE(clipLimit=2.0).apply(src).astype("float32") / 255
    response = np.zeros_like(gray)
    for w in range(2, round(width) + 1):
        sigma = 0.45 * w
        blur = cv.GaussianBlur(gray, (0, 0), sigma)

        def derivative(i, j, blur=blur, sigma=sigma):
            return cv.Sobel(blur, cv.CV_32F, i, j, ksize=3, scale=sigma**2 / 4)

        xx, xy, yy = derivative(2, 0), derivative(1, 1), derivative(0, 2)
        gap = np.hypot(xx - yy, 2 * xy)
        major = 0.5 * (xx + yy + gap)
        minor = 0.5 * (xx + yy - gap)
        score = np.maximum(0, major) * np.exp(
            -0.5 * (minor / np.maximum(major, 0.0001) / structure) ** 2
        )
        np.maximum(response, score, out=response)
    response /= max(float(response.max()), 1e-8)
    local = cv.blur(response, (31, 31))
    result = (
        (response > 0.08) & (response > local + (0.9 - sensitivity) * 0.27)
    ).astype("uint8")
    _, labels, stats, _ = cv.connectedComponentsWithStats(result)
    result = (labels > 0) & (stats[labels, 4] >= min_area)
    result = cv.morphologyEx(result.astype("uint8"), cv.MORPH_CLOSE, disk(1)) > 0
    return result if mask is None else result & mask


def brush(wire, cold, points, radius, action):
    layer = np.zeros_like(wire, "uint8")
    p = np.rint(np.asarray(points) - 1).astype("int32")
    cv.polylines(layer, [p], False, 1, 2 * radius)
    for point in (p[0], p[-1]):
        cv.circle(layer, tuple(point), radius, 1, -1)
    m = layer.astype(bool)
    if action == "add":
        wire[m] = True
    elif action == "erase":
        wire[m] = cold[m] = False
    else:
        cold[m] = wire[m] if action == "cold" else False


def trace(mask, cal, cold=None, tolerance=0.15):
    sk = skeletonize(mask)
    nodes = set(zip(*np.nonzero(sk)))
    graph = {}
    for y, x in nodes:
        graph[y, x] = [
            (y + j, x + i)
            for i in (-1, 0, 1)
            for j in (-1, 0, 1)
            if (i or j)
            and (y + j, x + i) in nodes
            and not (i * j and ((y + j, x) in nodes or (y, x + i) in nodes))
        ]
    visited = set()
    edges = []

    def append(chain):
        ids = np.array(chain)
        hot = cold is None or np.mean(cold[ids[:, 0], ids[:, 1]]) <= 0.5
        xy = cal.mm(ids[:, ::-1] + 1)
        loop = chain[0] == chain[-1]
        if loop and len(xy) > 5:
            q = xy[:-1]
            xy[:-1] = (
                sum(
                    k * np.roll(q, j, axis=0) for j, k in enumerate([1, 2, 3, 2, 1], -2)
                )
                / 9
            )
            xy[-1] = xy[0]
        elif len(xy) > 4:
            xy[1:-1] = (xy[:-2] + 2 * xy[1:-1] + xy[2:]) / 4

        def simplify(v):
            return (
                cv.approxPolyDP(v.astype(np.float32), tolerance, False)
                .reshape(-1, 2)
                .astype(float)
            )

        if loop:
            mid = np.argmax(np.linalg.norm(xy - xy[0], axis=1))
            pts = np.vstack([simplify(xy[: mid + 1]), simplify(xy[mid:])[1:]])
        else:
            pts = simplify(xy)
        if len(pts) > 1:
            edges.append(Edge(pts, hot=hot))

    for start in sorted(nodes, key=lambda n: (len(graph[n]) == 2, n)):
        for nxt in graph[start]:
            if (start, nxt) in visited:
                continue
            chain = [start]
            while (chain[-1], nxt) not in visited:
                prev = chain[-1]
                visited.update(((prev, nxt), (nxt, prev)))
                chain.append(nxt)
                if len(graph[nxt]) != 2:
                    break
                a, b = graph[nxt]
                nxt = a if b == prev else b
            append(chain)
    degrees = list(map(len, graph.values()))
    return edges, (
        degrees.count(1),
        sum(d > 2 for d in degrees),
        ndi.label(sk, np.ones((3, 3)))[1],
    )


def patches(item, folder, size=512):
    check(item.wire is not None, "マスクが必要です")
    path = Path(folder)
    path.mkdir(parents=True, exist_ok=True)
    n = 0
    for y in range(0, len(item.image), size):
        for x in range(0, item.image.shape[1], size):
            n += 1
            for prefix, data in (
                ("img", item.image),
                ("mask", item.wire.astype("uint8") * 255),
            ):
                patch = Image.fromarray(data[y : y + size, x : x + size])
                tile = Image.new(patch.mode, (size, size))
                tile.paste(patch)
                tile.save(path / f"{prefix}_{n:04d}.png")
    return n


def onnx(image, path):
    check(Path(path).is_file(), "ONNX ファイルを選択してください")
    try:
        import onnxruntime as ort
    except ImportError as exc:
        raise ValueError("onnxruntime が必要です。通常抽出も使用できます") from exc
    net = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
    h, w = image.shape[:2]
    src = np.pad(
        image, ((0, max(0, 512 - h)), (0, max(0, 512 - w)), (0, 0)), mode="edge"
    )
    p = np.zeros(src.shape[:2], np.float32)
    weights = np.zeros_like(p)
    ramp = np.minimum(1, np.minimum(np.arange(1, 513), np.arange(512, 0, -1)) / 64)
    feather = np.maximum(0.02, np.outer(ramp, ramp))
    inp = net.get_inputs()[0]

    def starts(n):
        return [*range(0, n - 512, 448), n - 512]

    for y in starts(len(src)):
        for x in starts(src.shape[1]):
            s = np.s_[y : y + 512, x : x + 512]
            tile = src[s].astype("float32") / 255
            if inp.shape[1] == 3:
                tile = tile.transpose(2, 0, 1)
            out = net.run(None, {inp.name: tile[None]})[0].squeeze()
            if out.ndim == 3:
                out = out[-1] if out.shape[0] != 512 else out[:, :, -1]
            check(
                out.shape == (512, 512)
                and np.isfinite(out).all()
                and out.min() >= 0
                and out.max() <= 1,
                "512 × 512 の確率マップが必要です",
            )
            p[s] += out * feather
            weights[s] += feather
    return (p / weights)[:h, :w] >= 0.5
