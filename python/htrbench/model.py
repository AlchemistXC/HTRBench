"""Units are mm, s, W, V, ohm, Celsius. Pixel centres use MATLAB indices starting at 1."""

from copy import deepcopy
from dataclasses import dataclass, field, replace
from uuid import uuid4

import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import Polygon

MODES = ("rated_20C", "matched_instant_power", "matched_total_energy")
SLOTS = ("U1", "U2", "U3", "L1", "L2", "L3")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def rotation(deg):
    a = np.deg2rad(deg)
    return np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])


@dataclass
class Calibration:
    scale: float = 4.0
    origin: tuple = (300.0, 300.0)
    angle: float = 0.0
    method: str = ""
    error: float | None = None
    refs: dict = field(default_factory=dict)
    matrix: object = None

    def __post_init__(self):
        check(
            self.scale > 0
            and np.isfinite([*self.origin, self.scale, self.angle]).all(),
            "校正値が無効です",
        )

    def mm(self, uv):
        return (
            ((np.asarray(uv) - self.origin) * [1, -1])
            @ rotation(self.angle)
            / self.scale
        )

    def px(self, xy):
        return (np.asarray(xy) @ rotation(self.angle).T) * [
            self.scale,
            -self.scale,
        ] + self.origin


@dataclass
class Edge:
    points: object
    branch: int = 1
    hot: bool = True

    def __post_init__(self):
        self.points = np.asarray(self.points, float)
        check(
            self.points.ndim == 2
            and self.points.shape[1] == 2
            and len(self.points) >= 2
            and np.isfinite(self.points).all()
            and self.branch >= 1
            and int(self.branch) == self.branch,
            "配線データが無効です",
        )

    @property
    def length(self):
        return float(np.linalg.norm(np.diff(self.points, axis=0), axis=1).sum())


@dataclass
class ROI:
    name: str = "Center"
    center: tuple = (0.0, 0.0)
    size: tuple = (40.0, 40.0)
    angle: float = 0.0
    shape: str = "rect"
    vertices: object = None  # local, before rotation
    rings: tuple = (50, 60, 80)

    def __post_init__(self):
        check(
            self.shape in ("circle", "rect", "poly")
            and min(self.size) > 0
            and np.isfinite([*self.center, *self.size, self.angle]).all(),
            "ROI の寸法が無効です",
        )
        if self.shape == "circle":
            self.size = (self.size[0],) * 2
        if self.shape == "poly":
            poly = Polygon(self.vertices)
            check(
                poly.is_valid and poly.area > 0, "多角形の交差や面積を確認してください"
            )

    @classmethod
    def polygon(cls, pts, name="Polygon"):
        pts = np.asarray(pts, float)
        mid = pts.mean(axis=0)
        return cls(name, tuple(mid), tuple(np.ptp(pts, axis=0)), 0, "poly", pts - mid)

    def resized(self, size):
        pts = (
            None
            if self.shape != "poly"
            else np.asarray(self.vertices) * np.divide(size, self.size)
        )
        return replace(self, size=tuple(size), vertices=pts)

    def outline(self):
        if self.shape == "circle":
            a = np.linspace(0, 2 * np.pi, 180, endpoint=False)
            return self.center + np.c_[np.cos(a), np.sin(a)] * self.size[0] / 2
        pts = (
            self.vertices
            if self.shape == "poly"
            else np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]]) * self.size / 2
        )
        return np.asarray(pts) @ rotation(self.angle).T + self.center

    @property
    def area(self):
        return (
            np.pi * (self.size[0] / 2) ** 2
            if self.shape == "circle"
            else Polygon(self.outline()).area
        )


@dataclass
class Circuit:
    voltage: float = 13.5
    watts: float = 60.0
    duty: float = 1.0
    coefficient: float = 0.002
    topology: str = "series"
    branches: tuple = ()
    reference: float | None = None
    t0: float = 20.0
    mode: str = "linear"
    poly: tuple = (0.002, 0.0)
    temperatures: tuple = ()
    resistances: tuple = ()
    drives: tuple = (12.0, 13.5, 14.4)

    def __post_init__(self):
        values = [self.voltage, self.watts, *self.branches, *self.drives]
        if self.reference is not None:
            values.append(self.reference)
        check(
            min(values) > 0
            and np.isfinite([*values, self.t0, self.coefficient, *self.poly]).all()
            and 0 < self.duty <= 1
            and self.topology in ("series", "parallel"),
            "回路パラメータを確認してください",
        )
        check(self.mode in ("linear", "poly", "table"), "R(T) モードが無効です")
        if self.mode == "table":
            check(
                len(self.temperatures) == len(self.resistances) >= 2
                and min(self.resistances) > 0
                and np.isfinite([*self.temperatures, *self.resistances]).all()
                and np.all(np.diff(self.temperatures) > 0),
                "実測表は温度昇順、抵抗は正値です",
            )

    @property
    def r0(self):
        return self.reference or self.voltage**2 / self.watts


@dataclass
class Thermal:
    sigma: float = 8.0
    eta: float = 0.65
    mass: float | None = None
    cp: float = 385.0
    loss: float | None = None
    capacity: float | None = None
    resistance: float | None = None
    diffusion: str = "masked"

    def __post_init__(self):
        check(
            0 <= self.eta <= 1
            and self.diffusion in ("masked", "legacy")
            and all(
                v is None or (np.isfinite(v) and v > 0)
                for v in (
                    self.sigma,
                    self.cp,
                    self.mass,
                    self.loss,
                    self.capacity,
                    self.resistance,
                )
            ),
            "熱パラメータを確認してください",
        )


@dataclass
class Item:
    name: str = "HTR 1"
    id: str = field(default_factory=lambda: uuid4().hex)
    selected: bool = True
    color: str = "#0075b6"
    raw: object = None
    raw_mask: object = None
    image: object = None
    carrier: object = None
    wire: object = None
    cold: object = None
    cal: Calibration = field(default_factory=Calibration)
    edges: list = field(default_factory=list)
    counts: tuple = (0, 0, 0)
    dirty: bool = False
    complete: bool = False
    circuit: Circuit = field(default_factory=Circuit)
    thermal: Thermal = field(default_factory=Thermal)
    log: dict = field(default_factory=dict)
    plans: dict = field(default_factory=dict)
    trials: dict = field(default_factory=dict)
    revision: int = 0
    crop: dict = field(default_factory=dict)
    frames: dict = field(default_factory=dict)
    instruments: dict = field(default_factory=dict)

    def capture_frame(self):
        """Freeze a display frame once per geometry revision, without nested histories."""
        key = str(self.revision)
        if key not in self.frames:
            self.frames[key] = Item(
                name=self.name,
                id=self.id,
                revision=self.revision,
                image=self.image.copy(),
                cal=deepcopy(self.cal),
                carrier=None if self.carrier is None else self.carrier.copy(),
                edges=deepcopy(self.edges),
                counts=self.counts,
                crop=deepcopy(self.crop),
            )

    def frame(self, record):
        if record is None:
            return self
        return self.frames.get(str(record["revision"]), self)

    def clone(self):
        new = deepcopy(replace(self, trials={}, frames={}))
        new.name += " (2)"
        new.id = uuid4().hex
        new.trials = {}
        return new

    def edit(self, wire, cold=None):
        check(
            self.image is not None and wire.shape == self.image.shape[:2],
            "マスクサイズが一致しません",
        )
        self.wire = np.asarray(wire, bool).copy()
        self.cold = (
            np.zeros_like(self.wire)
            if cold is None
            else np.logical_and(cold, self.wire)
        )
        self.edges = []
        self.complete = False
        self.counts = (0, 0, 0)
        self.dirty = True
        self.revision += 1

    def rebuild(self):
        from .vision import trace

        check(
            self.wire is not None and self.cal.method, "校正と配線抽出を行ってください"
        )
        self.edges, self.counts = trace(self.wire, self.cal, self.cold)
        self.dirty = False
        self.revision += 1

    def datum(self, origin, direction):
        from .projection import transfer

        v = np.subtract(direction, origin)
        check(np.linalg.norm(v) >= 1, "X 軸の指定点が近すぎます")
        new = replace(
            self.cal,
            origin=tuple(origin),
            angle=float(np.degrees(np.arctan2(-v[1], v[0]))),
        )
        self.edges, self.plans = transfer(self, new, np.eye(3))
        self.cal = new
        self.revision += 1


@dataclass
class Project:
    items: list = field(default_factory=list)
    name: str = "HTRBench"
    roi: ROI = field(default_factory=ROI)
    mode: str = MODES[0]
    reference: float = 60.0
    end: float | None = None
    study: dict = field(default_factory=dict)


def demo():
    project = Project(name="HTRBench デモ")
    for index, (n, step, left, right) in enumerate(
        [(6, 18, -53, 53), (7, 16, -42, 56)]
    ):
        item = Item(
            f"デモ HTR {index + 1}", color=["#1478bd", "#db612c"][index], complete=True
        )
        item.cal.method = "demo"
        item.circuit.watts = 60 + 10 * index
        pts = [
            (x, (j - (n - 1) / 2) * step)
            for j in range(n)
            for x in ((left, right) if j % 2 == 0 else (right, left))
        ]
        item.edges = [Edge(pts)]
        item.counts = (2, 0, 1)
        mask = Image.new("L", (600, 600))
        ImageDraw.Draw(mask).line(list(map(tuple, item.cal.px(pts) - 1)), 255, width=3)
        item.wire = np.array(mask) > 0
        item.cold = np.zeros_like(item.wire)
        item.carrier = item.raw_mask = np.ones_like(item.wire)
        item.image = item.raw = np.repeat(
            np.where(item.wire, 40, 218).astype("uint8")[:, :, None], 3, axis=2
        )
        t = np.arange(0.0, 301.0, 5.0)
        tw = 20 + 55 * (1 - np.exp(-t / 100))
        item.log = {
            "t": t,
            "V": t * 0 + 13.5,
            "I": 13.5 / (item.circuit.r0 * (1 + 0.002 * (tw - 20))),
            "Tw": tw,
            "Cu": 20 + 22 * (1 - np.exp(-t / 125)),
            "Ta": t * 0 + 20,
        }
        project.items.append(item)
    return project
