"""01 standard cover. Millimetres in OpenArm local coordinates."""
import math
import re
import pythoncom
from win32com.client import VARIANT
from native import BASE, call, sk, read, dump, status, rename, apply_fillet_all_edges

template = BASE / "01/mark.json"
parting = -30.0
normal = (0, math.sin(math.radians(25)), math.cos(math.radians(25)))
posts = [
    [68.2928205383, 608.741449437],
    [76.7071138882, 623.9970122593],
    [42.3324912193, 759.1813437208],
]


def adjacent(center, other, r):
    length = math.dist(center, other)
    return tuple(x + r * (y - x) / length for x, y in zip(center, other))


def line(a, b):
    return dict(t="L", p0=list(a), p1=list(b))


def arc(center, r, a, b):
    mid = adjacent(center, [(x + y) / 2 for x, y in zip(a, b)], r)
    return dict(t="C", c=list(center), r=r, p0=list(a), p1=list(b), pm=list(mid))


def longitudinal(angle=25):
    slope = math.radians(angle)
    crown_y = 745 - (20 + 5 * math.cos(slope)) / math.sin(slope)
    circles = [
        ((0, 625), 20),
        ((-5, crown_y), 40),
        ((-10, 745), 20),
        ((-70, 745), 20),
        ((-75, crown_y), 40),
        ((-80, 625), 20),
    ]
    joints = []
    for (a, r), (b, s) in zip(circles, circles[1:] + circles[:1]):
        direction = math.atan2(b[1] - a[1], b[0] - a[0])
        normal = direction - math.acos((r - s) / math.dist(a, b))
        joints.append(
            [
                (0, y + radius * math.sin(normal), z + radius * math.cos(normal))
                for (z, y), radius in [(a, r), (b, s)]
            ]
        )
    loop = []
    for i, ((z, y), r) in enumerate(circles):
        loop.extend([arc((0, y, z), r, joints[i - 1][1], joints[i][0]), line(*joints[i])])
    return loop


def lateral(angle=10):
    upper, lower = (35, 750), (65, 625)
    t = math.radians(angle)
    distance = (30**2 + 125**2) / (2 * (30 * math.cos(t) - 125 * math.sin(t)))
    flank = (35 + distance * math.cos(t), 750 + distance * math.sin(t))
    bottom = (0, 657.8125)
    toe = (math.sqrt((87.8125 - 7.5) ** 2 - (657.8125 - 612.5) ** 2), 612.5)
    circles = [(toe, 7.5), (bottom, 87.8125), (lower, 15), (flank, distance - 15), (upper, 15)]
    points = [
        (toe[0], 605),
        adjacent(bottom, toe, 87.8125),
        adjacent(bottom, lower, 87.8125),
        adjacent(lower, flank, 15),
        adjacent(upper, flank, 15),
        (35, 765),
    ]

    def xyz(pt, side):
        return (side * pt[0], pt[1], 0)

    loop = [line(xyz(points[0], -1), xyz(points[0], 1))]
    for side in (1, -1):
        for i in range(5) if side == 1 else reversed(range(5)):
            c, r = circles[i]
            a, b = points[i : i + 2]
            if side == -1:
                a, b = b, a
            assert max(abs(math.dist(p, c) - r) for p in (a, b)) < 1e-8
            loop.append(arc(xyz(c, side), r, xyz(a, side), xyz(b, side)))
        if side == 1:
            loop.append(line(xyz(points[-1], 1), xyz(points[-1], -1)))
    return loop


bottom = ((0, 657.8125), 85.8125)
upper = ((35, 750), 13)
flank_edge = lateral()[4]
flank = (tuple(flank_edge["c"][:2]), flank_edge["r"] + 2)


def intersections(a, r, b, s):
    d = math.dist(a, b)
    along = (r * r + d * d - s * s) / (2 * d)
    across = math.sqrt(r * r - along * along)
    x, y = adjacent(a, b, along)
    dx, dy = [(p - q) / d for p, q in zip(b, a)]
    return [(x - sign * dy * across, y + sign * dx * across) for sign in (-1, 1)]


def profile(index, front, side):
    r = (1.29 if front else 3.25) + 2
    post = posts[index]
    x, y = post

    def xyz(p):
        return (side * p[0], p[1], 0)

    def curve(c, radius, a, b):
        return arc(xyz(c), radius, xyz(a), xyz(b))

    def straight(a, b):
        return line(xyz(a), xyz(b))

    def blend(wall, choice):
        c, rw = wall
        offset = rw + 2 if wall == flank else rw - 2
        center = intersections(post, r + 2, c, offset)[choice]
        return adjacent(c, center, rw), center, adjacent(post, center, r)

    if index == 0:
        cx = x - math.sqrt((r + 2) ** 2 - (609 - y) ** 2)
        a, first = (cx, 607), (cx, 609)
        b = adjacent(post, first, r)
        if front:
            d, last, c = max((blend(bottom, i) for i in (0, 1)), key=lambda q: q[0][1])
        else:
            cy = y + r + 2
            cx = math.sqrt((bottom[1] - 2) ** 2 - (cy - bottom[0][1]) ** 2)
            last = (cx, cy)
            d = adjacent(bottom[0], last, bottom[1])
            c = (x, y + r)
        close = [(82, d[1]), (82, 600), (a[0], 600)]
    elif index == 1:
        a, first, b = min((blend(bottom, i) for i in (0, 1)), key=lambda q: q[0][1])
        d, last, c = blend(flank, 1)
        close = [(85, d[1]), (85, a[1])]
    else:
        alternatives = [blend(upper, i) for i in (0, 1)]
        (a, first, b), (d, last, c) = sorted(alternatives, key=lambda item: item[0][0])
        close = [(55, d[1]), (55, 770), (a[0], 770)]
    exposed = [curve(first, 2, a, b), curve(post, r, b, c)]
    if index == 0 and not front:
        tangent = (last[0], y + r)
        exposed.append(straight(c, tangent))
        c = tangent
    exposed.append(curve(last, 2, c, d))
    path = [d, *close, a]
    return exposed, [straight(p, q) for p, q in zip(path, path[1:])]


def rib(front):
    # The rib ends on an offset of the tangent profile. The lower runout is 2 + 3 at 45°.
    outer = longitudinal()
    low, crown, high = (outer[i] for i in ((0, 2, 4) if front else (10, 8, 6)))
    side = 1 if front else -1
    base_z = 0.25 if front else -60.25
    start_y = 645 if front else 628.4322936
    cy, cz = crown["c"][1:]

    def pt(y, z):
        return (0, y, z)

    t = math.radians(25)
    radial = (cy - low["c"][1], cz - low["c"][2])
    lower_angle = math.asin(20 / math.hypot(*radial)) + math.atan2(side * radial[1], radial[0])
    s, c = math.sin(lower_angle), math.cos(lower_angle)
    a = pt(start_y, cz + side * (38 + (start_y - cy) * s) / c)
    b = pt(a[1] + 2 * s, a[2] - side * 2 * c)
    d = pt(b[1] + 3 * (s + c), b[2] + side * 3 * (s - c))
    e = pt(cy - 33 * s, cz + side * 33 * c)
    f = pt(cy + 33 * math.sin(t), cz + side * 33 * math.cos(t))
    blend = pt(729, cz + side * (28 - (729 - cy) * math.sin(t)) / math.cos(t))
    g = pt(729 + 5 * math.sin(t), blend[2] + side * 5 * math.cos(t))
    h = pt(734, blend[2])
    chain = [
        line(a, b),
        line(b, d),
        line(d, e),
        arc(crown["c"], 33, e, f),
        line(f, g),
        arc(blend, 5, g, h),
    ]
    tail = [
        h,
        pt(734, base_z + side * 3),
        pt(737, base_z),
        pt(767, base_z),
        pt(767, cz + side * 46),
        pt(start_y - 2, cz + side * 46),
        pt(start_y - 2, a[2] + side * 2),
        pt(start_y - 2 * s, a[2] + side * 2 * c),
        a,
    ]
    chain.extend(line(p, q) for p, q in zip(tail, tail[1:]))
    return chain


def frame():
    # 84.5 x 60.5 is the through aperture of the horizontal partition.
    def rectangle(x, z0, z1):
        points = [(-x, 0, z0), (x, 0, z0), (x, 0, z1), (-x, 0, z1)]
        return [line(p, q) for p, q in zip(points, points[1:] + points[:1])]

    return [rectangle(60, -110, 30), rectangle(42.25, -60.25, 0.25)]


def shoulder(right):
    y = 689.0
    r = 49.5
    w = 4.0
    blend = 2.0 if right else 0.0
    radius = r + blend
    dz = math.sqrt(radius**2 - (w + blend) ** 2)
    z = parting - dz
    centre = (0, y, parting)
    bottom = parting - r - 10

    def mouth(side):
        return (0, y + side * (w + blend) * r / radius, parting - dz * r / radius)

    a, b = (0, y - w, bottom), (0, y + w, bottom)
    left, right_edge = (0, y - w, z), (0, y + w, z)
    edges = [
        line(left, a),
        dict(t="C", c=(0, y, bottom), r=w, p0=a, pm=(0, y, bottom - w), p1=b),
        line(b, right_edge),
    ]
    if blend:
        edges.append(arc((0, y + w + blend, z), blend, right_edge, mouth(1)))
    vertices = [mouth(1), (0, y + r, parting), (0, y, parting + r), (0, y - r, parting), mouth(-1)]
    edges.extend(arc(centre, r, p, q) for p, q in zip(vertices, vertices[1:]))
    if blend:
        edges.append(arc((0, y - w - blend, z), blend, mouth(-1), left))
    return edges


def window(front):
    r = 15 if front else 20
    y = 630 if front else -40
    direction = 1 if front else -1

    def point(x, h):
        return (x, h, 0) if front else (x, 0, h)

    a, b = point(-50, y), point(50, y)
    c, d = point(50 - r, y + direction * r), point(r - 50, y + direction * r)
    e, f = point(-50, y - direction * 40), point(50, y - direction * 40)
    return [
        line(e, f),
        line(f, b),
        arc(point(50 - r, y), r, b, c),
        line(c, d),
        arc(point(r - 50, y), r, d, a),
        line(a, e),
    ]


def slot(index, side):
    x, y = posts[index]
    r = 3.25
    angle = math.pi / 4 if index == 2 else 0.0
    co, si = math.cos(angle), math.sin(angle)

    def point(u, v):
        return (side * (x + u * co - v * si), y + u * si + v * co, 0)

    origin = point(0, 0)
    top = point(0, r)
    if index == 0:
        foot = point(-r, 0)
        start = arc(origin, r, foot, top)
        end = [top, point(14, r), point(14, -10), point(-r, -10), foot]
    else:
        foot = point(0, -r)
        start = dict(t="C", c=origin, r=r, p0=foot, pm=point(-r, 0), p1=top)
        end = [top, point(12, r), point(12, -r), foot]
    return [start] + [line(a, b) for a, b in zip(end, end[1:])]


def rolled(doc):
    chosen = []

    def match(a, b):
        if math.dist(a[:2], b[:2]) > 1e-6 or abs(max(a[2], b[2]) + 32) > 1e-6:
            return False
        p = (abs(a[0]), a[1])
        if min(math.dist(p, post) for post in posts) <= 3.25 + 1e-6:
            return False
        chosen.append([a, b])
        return True

    success = apply_fillet_all_edges(doc, 1.0, match)
    dump(work / "沉槽出口边.json", dict(selected=chosen, success=success))
    print("槽口直边", len(chosen), success, flush=True)
    assert len(chosen) == 12 and success
    rename(doc, "六槽外缘滚圆")
    assert len(status(doc)["bodies"]) == 2
    doc.ShowNamedView2("", 7)
    call(doc.ViewZoomtofit2)


def roots(doc):
    for front in (True, False):
        radius = 3.29 if front else 5.25
        label = "前壳" if front else "后壳"
        selected = {}

        def match(a, b):
            if any((p[2] < -12 if front else p[2] > -65) for p in (a, b)):
                return False
            for i, (x, y) in enumerate(posts):
                key = (i, a[0] > 0)
                if key in selected:
                    continue
                if all(abs(math.hypot(abs(p[0]) - x, p[1] - y) - radius) < 1e-5 for p in (a, b)):
                    selected[key] = [a, b]
                    return True
            return False

        ok = apply_fillet_all_edges(doc, 2, match)
        dump(work / (label + "柱底选择.json"), dict(edges=list(selected.values()), success=ok))
        print(label, len(selected), ok, flush=True)
        assert ok and len(selected) == 6
        rename(doc, label + "柱底滚圆")
        print(status(doc)["bodies"], flush=True)


def doubles(values):
    return VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, list(values))


def sketch(doc, regions):
    doc.ClearSelection2(True)
    assert doc.Extension.SelectByID2(
        "",
        "FACE",
        0.0,
        0.721,
        (0.32578752711001886 - normal[1] * 0.721) / normal[2],
        False,
        0,
        sk.NULL_DISP,
        0,
    )
    mgr = doc.SketchManager
    mgr.InsertSketch(True)
    active = call(mgr.ActiveSketch)
    m = call(active.ModelToSketchTransform).ArrayData

    def local(point):
        xyz = [sum(point[j] * m[i + 3 * j] for j in range(3)) / 1000 + m[9 + i] for i in range(3)]
        assert abs(xyz[2]) < 1e-8, xyz
        return [xyz[0], xyz[1], 0.0]

    mgr.AddToDB = True
    try:
        for region in regions:
            for ring in region["rings"]:
                for edge in ring:
                    points = [v for pt in edge["poles"] for v in local(pt)]
                    if not edge["knots"]:
                        assert mgr.CreateLine(*points)
                        continue
                    params = call(mgr.CreateSplineParamData)
                    params.Dimension = 3
                    params.Order = 4
                    params.Periodic = False
                    params.ControlPointsCount = len(points) // 3
                    ole = params._oleobj_
                    for fn, values in [
                        ("SetControlPoints", points),
                        ("SetKnotPoints", edge["knots"]),
                    ]:
                        ok = ole.Invoke(
                            ole.GetIDsOfNames(fn), 0, pythoncom.DISPATCH_METHOD, True, doubles(values)
                        )
                        assert ok, fn
                    result = mgr.CreateSplinesByEqnParams2(params)
                    assert result is not None
    finally:
        mgr.AddToDB = False
    print(
        "segments",
        len(call(active.GetSketchSegments)),
        "points",
        len(call(active.GetSketchPoints2)),
        "status",
        call(active.GetConstrainedStatus),
        flush=True,
    )
    return active


def engrave(doc):
    active = sketch(doc, read(template)["regions"])
    points = list(call(active.GetSketchPoints2))
    assert len(points) == 28
    origin = sk.get_origin_name(doc)
    x_axis, y_axis = sk._add_datum_axes(doc, origin)
    for point in points:
        sk._constrain_point_xy_to_origin(doc, point, point.X, point.Y, origin, x_axis, y_axis)
    doc.ClearSelection2(True)
    doc.SketchManager.InsertSketch(True)
    print("标识约束", call(active.GetConstrainedStatus), flush=True)
    assert call(active.GetConstrainedStatus) == 3
    sketch_feature = sk.select_last_sketch(doc)
    sketch_feature.Name = "标识原始节点及外轮廓"
    assert sketch_feature.Select2(False, 0)
    feature = doc.FeatureManager.FeatureCut4(
        True,
        False,
        False,
        0,
        0,
        0.001,
        0.0,
        False,
        False,
        False,
        False,
        0.0,
        0.0,
        False,
        False,
        False,
        False,
        False,
        True,
        True,
        True,
        True,
        False,
        0,
        0.0,
        False,
        False,
    )
    assert feature
    feature.Name = "前壳标识凹刻"
    info = status(doc)
    print(info["bodies"], flush=True)
    assert len(info["bodies"]) == 2


labels = [
    "纵向共切包络",
    "横向收腰包络",
    "隔板矩形通口",
    "前筋避空",
    "后筋避空",
    "左肩开口",
    "右肩开口",
    "后窗圆角",
    "前窗圆角",
    "后壳截断",
    "前壳截断",
    "前壳柱群",
    "后壳柱群",
    "前壳孔群",
    "后壳孔群",
    "后壳槽群",
]

masters = {
    "肩口直径": 99,
    "肩槽宽": 8,
    "底窗宽度": 100,
    "后窗圆角": 20,
    "前窗圆角": 15,
    "隔板净宽": 84.5,
    "中心筋厚": 2,
    "前柱盲孔直径": 2.58,
    "后柱通孔直径": 3.4,
    "前柱盲孔深度": 8,
    "标识深度": 1,
}


def relationships():
    eq = {k: f"{v}mm" for k, v in masters.items()}

    def dims(index, ids, expression):
        for i in ids:
            eq[f"D{i}@{labels[index-1]}轮廓"] = expression

    for i in (14, 15):
        dims(i, range(5, 21, 3), '"前柱盲孔直径"' if i == 14 else '"后柱通孔直径"')
    for i in (3, 4, 6, 7, 9, 10, 12, 13, 15, 16, 18, 19):
        dims(15, [i], f'"D{i}@前壳孔群轮廓"')
    for i in (3, 4, 6, 7, 9, 10):
        j = 21 - i if i % 3 == 0 else 23 - i
        dims(14, [j], f'"D{i}@前壳孔群轮廓"')
    eq["D1@前壳六处盲孔"] = '"前柱盲孔深度"'
    eq["D1@前壳标识凹刻"] = '"标识深度"'
    for name in ("前", "后"):
        eq[f"D1@{name}壁中心筋"] = '"中心筋厚"'
        eq[f"D1@{name}筋避空起始面"] = '"中心筋厚"/2'
    dims(3, [11, 13, 15, 17], '"隔板净宽"/2')
    dims(8, [3, 4, 5, 11], '"底窗宽度"/2')
    dims(8, [7, 9], '"底窗宽度"/2-"后窗圆角"')
    dims(8, [6, 12], '60mm-"后窗圆角"')
    dims(8, [13, 14], '"后窗圆角"')
    dims(9, [3, 5, 7, 13], '"底窗宽度"/2')
    dims(9, [9, 11], '"底窗宽度"/2-"前窗圆角"')
    dims(9, [8, 14], '645mm-"前窗圆角"')
    dims(9, [15, 16], '"前窗圆角"')
    radius = '("肩口直径"/2)'
    half = '("肩槽宽"/2)'
    for i in (6, 7):
        dims(i, [4, 6], "689mm-" + half)
        dims(i, [8, 10], "689mm+" + half)
        dims(i, [5, 7, 17 if i == 6 else 21], "40mm+" + radius)
        dims(i, [12 if i == 6 else 14], "689mm+" + radius)
        dims(i, [13 if i == 6 else 15], radius + "-30mm")
    dims(6, [3, 9], f"30mm+sqr({radius}^2-{half}^2)")
    dz = f"sqr(({radius}+2mm)^2-({half}+2mm)^2)"
    dims(7, [3, 9], "30mm+" + dz)
    dims(7, [11, 19], f"30mm+{dz}*{radius}/({radius}+2mm)")
    dims(7, [12], f"689mm+({half}+2mm)*{radius}/({radius}+2mm)")
    return eq


def post_outline(index, front):
    exposed, _ = profile(index, front, 1)
    start, stop = exposed[0]["p0"], exposed[-1]["p1"]
    if index == 2:
        return exposed + [arc((*upper[0], 0), 13, stop, start)]
    lower = (65, 625)
    if index == 1:
        upper_join = (*adjacent(lower, flank[0], 13), 0)
        lower_join = (*adjacent(bottom[0], lower, bottom[1]), 0)
        return exposed + [
            arc((*flank[0], 0), flank[1], stop, upper_join),
            arc((*lower, 0), 13, upper_join, lower_join),
            arc((*bottom[0], 0), bottom[1], lower_join, start),
        ]
    toe = lateral()[1]["c"]
    join = (*adjacent(bottom[0], toe[:2], bottom[1]), 0)
    base = (toe[0], 607, 0)
    return exposed + [
        arc((*bottom[0], 0), bottom[1], stop, join),
        arc(toe, 5.5, join, base),
        line(base, start),
    ]


def split(doc):
    doc.ClearSelection2(True)
    assert doc.FeatureByName("接合面").Select2(False, 0)
    fm = doc.FeatureManager
    pieces = call(fm.PreSplitBody2)
    print("分壳预览", pieces, flush=True)
    assert len(pieces) == 2
    bodies = VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_DISPATCH, pieces)
    origins = VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_DISPATCH, [None, None])
    paths = VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_BSTR, ["", ""])
    feature = fm.PostSplitBody2(bodies, False, origins, paths, "")
    assert feature
    feature.Name = "接合面分壳"
    assert len(doc.GetBodies2(0, False)) == 2


class Contour:
    def __init__(self, doc, axis, name, edges):
        self.doc, self.name, self.edges = doc, name, edges
        mgr = doc.SketchManager
        mgr.InsertSketch(True)
        self.sketch = call(mgr.ActiveSketch)
        self.axes = sk._add_datum_axes(doc, sk.get_origin_name(doc))

        def local(p):
            return (*sk.proj_3d_to_2d_m(axis, p), 0.0)

        self.segments = []
        self.points = []
        mgr.AddToDB = True
        try:
            for edge in edges:
                a, b = local(edge["p0"]), local(edge["p1"])
                if edge["t"] == "L":
                    seg = mgr.CreateLine(*a, *b)
                else:
                    seg = mgr.Create3PointArc(*a, *b, *local(edge["pm"]))
                ends = [call(seg.GetStartPoint2), call(seg.GetEndPoint2)]
                ends.sort(key=lambda p: math.dist([p.X, p.Y], a[:2]))
                self.segments.append(seg)
                self.points.append(ends)
        finally:
            mgr.AddToDB = False
        for i, pair in enumerate(self.points):
            prev = self.points[i - 1][1]
            if call(pair[0].GetID) != call(prev.GetID):
                self.relate("sgCOINCIDENT", pair[0], prev)

    def relate(self, kind, *items):
        self.doc.ClearSelection2(True)
        for i, item in enumerate(items):
            assert item.Select4(i > 0, sk.NULL_DISP)
        self.doc.SketchAddConstraints(kind)

    def tangent(self):
        for i, item in enumerate(self.segments):
            self.relate("sgTANGENT", self.segments[i - 1], item)

    def horizontal(self, i):
        self.relate("sgHORIZONTAL2D", self.segments[i])

    def coord(self, point, axis, expr=None):
        other = self.axes[1 - axis]
        value = (point.X, point.Y)[axis]
        if abs(value) < 1e-10:
            self.relate("sgCOINCIDENT", point, other)
            return
        self.doc.ClearSelection2(True)
        assert point.Select4(False, sk.NULL_DISP)
        assert other.Select4(True, sk.NULL_DISP)
        display = self.doc.AddDimension2(
            point.X + 0.004 if axis else point.X / 2, point.Y / 2 if axis else point.Y + 0.004, 0.0
        )
        self.record(display, abs(value) * 1000, expr)

    def record(self, display, expected, expr):
        dim = display.GetDimension2(0)
        assert abs(dim.SystemValue * 1000 - expected) < 1e-5, (
            self.name,
            dim.Name,
            expected,
            dim.SystemValue,
        )
        if expr:
            bindings[dim.Name + "@" + self.name] = expr

    def radius(self, i, expr=None):
        self.doc.ClearSelection2(True)
        assert self.segments[i].Select4(False, sk.NULL_DISP)
        p = self.points[i][0]
        display = self.doc.AddDimension2(p.X + 0.004, p.Y + 0.004, 0.0)
        self.record(display, self.edges[i]["r"], expr)

    def center(self, i, x=None, y=None):
        point = call(self.segments[i].GetCenterPoint2)
        self.coord(point, 0, x)
        self.coord(point, 1, y)

    def finish(self):
        self.doc.ClearSelection2(True)
        self.doc.SketchManager.InsertSketch(True)
        state = call(self.sketch.GetConstrainedStatus)
        print(self.name, "约束", state, flush=True)
        assert state == 3
        feat = sk.select_last_sketch(self.doc)
        feat.Name = self.name
        assert feat.Select2(False, 0)
        return feat


bindings = {}
stations = ["底角", "中部", "顶部"]


def make_post(doc, index, front):
    name = ("前" if front else "后") + stations[index] + "柱座"
    assert doc.FeatureByName("接合面").Select2(False, 0)
    sketch = Contour(doc, "Z", name + "截面", post_outline(index, front))
    sketch.tangent()
    sketch.center(1, f'"{stations[index]}轴X"', f'"{stations[index]}轴Y"')
    sketch.radius(1, '"前柱半径"' if front else '"后座半径"')
    sketch.radius(0, '"柱侧圆角"')
    sketch.radius(2 if front or index else 3, '"柱侧圆角"')
    if index == 0:
        sketch.horizontal(-1)
        sketch.coord(sketch.points[-1][0], 1, '605mm+"壳厚"')
        sketch.radius(-2, '7.5mm-"壳厚"')
        sketch.center(-3)
        sketch.radius(-3, '87.8125mm-"壳厚"')
        if not front:
            sketch.horizontal(2)
    elif index == 1:
        sketch.center(3)
        sketch.radius(3, f'{flank[1]-2:.12f}mm+"壳厚"')
        sketch.radius(4, '15mm-"壳厚"')
        sketch.center(5)
        sketch.radius(5, '87.8125mm-"壳厚"')
    else:
        sketch.center(3)
        sketch.radius(3, '15mm-"壳厚"')
    sketch.finish()
    body = next(b for b in doc.GetBodies2(0, False) if (b.GetMassProperties(1.0)[2] > -0.03) == front)
    data = call(doc.SelectionManager.CreateSelectData)
    data.Mark = 8
    assert body.Select2(True, data)
    feat = doc.FeatureManager.FeatureExtrusion2(
        True,
        False,
        not front,
        11,
        0,
        0.085,
        0.0,
        False,
        False,
        False,
        False,
        0.0,
        0.0,
        False,
        False,
        False,
        False,
        True,
        True,
        False,
        0,
        0.0,
        False,
    )
    assert feat, name
    feat.Name = name
    assert len(doc.GetBodies2(0, False)) == 2
    return feat


def mirror(doc, features, name):
    plane = sk.select_std_plane(doc, "X")
    assert doc.FeatureByName(plane).Select2(False, 2)
    for feat in features:
        assert feat.Select2(True, 1)
    feature = doc.FeatureManager.InsertMirrorFeature2(False, False, False, False, 0)
    assert feature, name
    feature.Name = name
    print(name, status(doc)["bodies"], flush=True)


def build_posts(doc):
    for front in (False, True):
        seeds = [make_post(doc, i, front) for i in range(3)]
        mirror(doc, seeds, ("前" if front else "后") + "壳三柱镜像")


def boss(doc, name, depth, end=6, both=False):
    feature = doc.FeatureManager.FeatureExtrusion2(
        not both,
        False,
        False,
        end,
        end,
        depth / 1000,
        depth / 1000,
        False,
        False,
        False,
        False,
        0.0,
        0.0,
        False,
        False,
        False,
        False,
        True,
        True,
        True,
        0,
        0.0,
        False,
    )
    assert feature, name
    feature.Name = name
    return feature


def envelope(doc):
    sk.select_std_plane(doc, "X")
    sketch = Contour(doc, "X", "纵剖公切轮廓", longitudinal())
    sketch.tangent()
    for i in range(0, 12, 2):
        sketch.center(i, None, '"拱心高度"' if i in (2, 8) else None)
        sketch.radius(i, '"拱半径"' if i in (2, 8) else '"端部半径"')
    sketch.finish()
    boss(doc, "纵剖对称拉伸", 170)
    sk.select_std_plane(doc, "Z")
    sketch = Contour(doc, "Z", "腰线共切轮廓", lateral())
    sketch.tangent()
    sketch.horizontal(0)
    sketch.coord(sketch.points[0][0], 1)
    for i in (1, 11):
        sketch.radius(i, '"底角半径"')
    for i in (2, 10):
        sketch.coord(call(sketch.segments[i].GetCenterPoint2), 0)
        sketch.radius(i, '"底弧半径"')
    for i in (3, 5, 7, 9):
        sketch.center(i)
        sketch.radius(i, '"侧肩半径"')
    for i in (4, 8):
        sketch.radius(i, '"腰弧半径"')
    sketch.finish()
    cut = doc.FeatureManager.FeatureCut4(
        False,
        True,
        False,
        1,
        1,
        0.0,
        0.0,
        False,
        False,
        False,
        False,
        0.0,
        0.0,
        False,
        False,
        False,
        False,
        False,
        True,
        True,
        True,
        True,
        False,
        0,
        0.0,
        False,
        False,
    )
    assert cut
    cut.Name = "收腰反侧贯穿"

    def rim(a, b):
        return (
            min(abs(a[0]), abs(b[0])) > 34
            and min(a[1], b[1]) > 630
            and max(a[1], b[1]) < 740
            and abs(a[1] - b[1]) > 10
        )

    assert apply_fillet_all_edges(doc, 7.5, rim)
    rename(doc, "外缘成形圆角")
    doc.ClearSelection2(True)
    doc.InsertFeatureShell(0.002, False)
    rename(doc, "等厚壳体")
    bindings["D1@等厚壳体"] = '"壳厚"'
    sk.make_or_select_plane(doc, "Z", -30)
    rename(doc, "接合面")


def cut(doc, name, depth, reverse=False, body=None, end=0):
    if body:
        data = call(doc.SelectionManager.CreateSelectData)
        data.Mark = 8
        assert body.Select2(True, data)
    feat = doc.FeatureManager.FeatureCut4(
        True,
        False,
        reverse,
        end,
        0,
        depth / 1000,
        0.0,
        False,
        False,
        False,
        False,
        0.0,
        0.0,
        False,
        False,
        False,
        False,
        False,
        True,
        body is None,
        True,
        True,
        False,
        0,
        0.0,
        False,
        False,
    )
    assert feat, name
    feat.Name = name
    return feat


def dimensioned(doc, axis, name, loops):
    doc.SketchManager.InsertSketch(True)
    sk.draw_and_fully_define_loops(doc, axis, loops)
    doc.SketchManager.InsertSketch(True)
    sketch = sk.select_last_sketch(doc)
    sketch.Name = name
    assert sketch.Select2(False, 0)


def partition(doc):
    assert doc.FeatureByName("接合面").Select2(False, 0)
    (cx, cy), radius = flank

    def side(y):
        return cx - math.sqrt(radius**2 - (y - cy) ** 2)

    a, b = (side(739), 739, 0), (side(741), 741, 0)
    c, d = (-b[0], 741, 0), (-a[0], 739, 0)
    edges = [arc((cx, cy, 0), radius, a, b), line(b, c), arc((-cx, cy, 0), radius, c, d), line(d, a)]
    sketch = Contour(doc, "Z", "隔板两侧内壁", edges)
    for i in (0, 2):
        sketch.center(i)
        sketch.radius(i, '"腰弧半径"+"壳厚"')
    for i in (1, 3):
        sketch.horizontal(i)
        sketch.coord(sketch.points[i][0], 1)
    sketch.finish()
    boss(doc, "隔板双向至内壁", 50, 11, True)
    sk.make_or_select_plane(doc, "Y", 739)
    rename(doc, "隔板下表面")
    dimensioned(doc, "Y", "隔板矩形通口轮廓", [frame()[1]])
    cut(doc, "隔板净开口", 2, True)


def rib_loop(front):
    path = rib(front)[:9]
    sign = 1 if front else -1
    center = path[3]["c"]
    top = (0, 745, -10 if front else -70)
    end_z = path[8]["p0"][2]
    end = (0, 745 + math.sqrt(18**2 - (end_z - top[2]) ** 2), end_z) if front else (0, 763, end_z)
    path[8] = line(path[8]["p0"], end)
    high = adjacent(center, path[3]["p1"], 38)
    low = adjacent(center, path[3]["p0"], 38)
    join = [0, 745 + 18 * math.sin(math.radians(25)), top[2] + sign * 18 * math.cos(math.radians(25))]
    if not front:
        path.append(line(end, (0, 763, -70)))
        end = (0, 763, -70)
    return path + [
        arc(top, 18, end, join),
        line(join, high),
        arc(center, 38, high, low),
        line(low, path[0]["p0"]),
    ]


def web(doc, front):
    sk.select_std_plane(doc, "X")
    name = ("前" if front else "后") + "壁中心筋"
    sketch = Contour(doc, "X", name + "截面", rib_loop(front))
    seg = sketch.segments
    for i in (3, 4, 5, 6, *range(10, len(seg))):
        sketch.relate("sgTANGENT", seg[i - 1], seg[i])
    sketch.relate("sgPERPENDICULAR", seg[-1], seg[0])
    sketch.relate("sgPARALLEL", seg[2], seg[-1])
    sketch.relate("sgPARALLEL", seg[4], seg[-3])
    sketch.horizontal(6)
    sketch.relate("sgVERTICAL2D", seg[8])
    if not front:
        sketch.horizontal(9)
    sketch.center(-4)
    sketch.radius(-4, '"端部半径"-"壳厚"')
    sketch.center(3, None, '"拱心高度"')
    c1, c2 = [call(seg[i].GetCenterPoint2) for i in (3, -2)]
    if call(c1.GetID) != call(c2.GetID):
        sketch.relate("sgCOINCIDENT", c1, c2)
    sketch.radius(3, '"拱半径"-"壳厚"-"筋高"')
    sketch.radius(-2, '"拱半径"-"壳厚"')
    sketch.radius(5)
    for i in (7, 8):
        sketch.coord(sketch.points[i][0], 0)
        sketch.coord(sketch.points[i][0], 1)
    sketch.coord(sketch.points[0][0], 1)
    sketch.coord(sketch.points[0][0], 0, '"前筋起始深度"' if front else '"后筋起始深度"')
    sketch.coord(sketch.points[1][0], 1)
    sketch.coord(sketch.points[2][0], 1)
    sketch.finish()
    boss(doc, name, 2)
    bindings["D1@" + name] = '"中心筋厚"'


def internal(doc):
    partition(doc)
    print("隔板", status(doc)["bodies"], flush=True)
    for front in (True, False):
        web(doc, front)
        print("筋", status(doc)["bodies"], flush=True)


def ports(doc):
    for front in (False, True):
        side = "右" if front else "左"
        sk.make_or_select_plane(doc, "X", 90 if front else -90)
        rename(doc, side + "肩加工面")
        dimensioned(doc, "X", side + "肩开口轮廓", [shoulder(front)])
        cut(doc, side + "肩槽与轴孔", 55, not front)
    sk.make_or_select_plane(doc, "Y", 595)
    rename(doc, "后底窗起始面")
    dimensioned(doc, "Y", "后窗圆角轮廓", [window(False)])
    cut(doc, "后壳底窗", 20, True)
    assert doc.FeatureByName("接合面").Select2(False, 0)
    dimensioned(doc, "Z", "前窗圆角轮廓", [window(True)])
    cut(doc, "前壳底窗", 75, True, end=1)
    split(doc)


def half(doc, front):
    return next(b for b in doc.GetBodies2(0, False) if (b.GetMassProperties(1.0)[2] > -0.03) == front)


def fasteners(doc):
    for front in (True, False):
        name = "前壳六处盲孔" if front else "后壳六处通孔"
        assert doc.FeatureByName("接合面").Select2(False, 0)
        radius = 1.29 if front else 1.7
        mgr = doc.SketchManager
        mgr.InsertSketch(True)
        active = call(mgr.ActiveSketch)
        origin = sk.get_origin_name(doc)
        axes = sk._add_datum_axes(doc, origin)
        circles = []
        mgr.AddToDB = True
        for x, y in posts:
            for side in (1, -1):
                circles.append(
                    mgr.CreateCircleByRadius(side * x / 1000, y / 1000, 0.0, radius / 1000)
                )
        mgr.AddToDB = False
        for i, circle in enumerate(circles):
            p = call(circle.GetCenterPoint2)
            sk._constrain_point_xy_to_origin(doc, p, p.X, p.Y, origin, *axes)
            doc.ClearSelection2(True)
            circle.Select4(False, sk.NULL_DISP)
            doc.AddDimension2(p.X + 0.005, p.Y + 0.005, 0.0)
            for j, expr in enumerate(
                [stations[i // 2] + "轴X", stations[i // 2] + "轴Y", "前柱盲孔直径" if front else "后柱通孔直径"]
            ):
                bindings[f"D{3+i*3+j}@{name}布局"] = f'"{expr}"'
        mgr.InsertSketch(True)
        assert call(active.GetConstrainedStatus) == 3
        feature = sk.select_last_sketch(doc)
        feature.Name = name + "布局"
        assert feature.Select2(False, 0)
        cut(doc, name, 8 if front else 2, front, half(doc, front))
    sk.make_or_select_plane(doc, "Z", -32)
    rename(doc, "后座承压面")
    features = []
    for i, station in enumerate(stations):
        name = station + "开放沉槽"
        assert doc.FeatureByName("后座承压面").Select2(False, 0)
        dimensioned(doc, "Z", name + "轮廓", [slot(i, 1)])
        features.append(cut(doc, name, 88, False, half(doc, False), 1))
    mirror(doc, features, "后座三槽镜像")
    rolled(doc)
    roots(doc)


def link(doc):
    values = {
        "壳厚": 2,
        "筋高": 5,
        "拱半径": 40,
        "端部半径": 20,
        "侧肩半径": 15,
        "底弧半径": 87.8125,
        "底角半径": 7.5,
        "腰弧半径": flank[1] - 2,
        "拱心高度": longitudinal()[2]["c"][1],
        "腰弧中心X": flank[0][0],
        "腰弧中心Y": flank[0][1],
        "柱侧圆角": 2,
        "前柱半径": 3.29,
        "后座半径": 5.25,
        "沉槽半径": 3.25,
    }
    for station, (x, y) in zip(stations, posts):
        values[station + "轴X"] = x
        values[station + "轴Y"] = y
    eq = {k: f"{v}mm" for k, v in values.items()}
    for feature, expr in (relationships()).items():
        if not any(s in feature for s in ("孔群轮廓", "筋避空起始面", "隔板矩形通口轮廓")):
            eq[feature] = expr
    for i in (3, 5, 7, 9):
        eq[f"D{i}@隔板矩形通口轮廓"] = '"隔板净宽"/2'
    for sketch, number in [("隔板两侧内壁", 3), ("隔板两侧内壁", 6), ("前中部柱座截面", 8), ("后中部柱座截面", 8)]:
        eq[f"D{number}@{sketch}"] = '"腰弧中心X"'
        eq[f"D{number+1}@{sketch}"] = '"腰弧中心Y"'
    for side, front in [("前", True), ("后", False)]:
        # Hold the lower tangent direction when the wall moves normal to itself.
        edges = rib(front)
        depth = abs(edges[0]["p0"][2])
        cosine = abs(edges[0]["p0"][2] - edges[0]["p1"][2]) / 2
        # Both sketch dimensions are unsigned distances. Moving inward reduces both magnitudes.
        eq[side + "筋起始深度"] = f'{depth}mm-("壳厚"-2mm)/{cosine}'
    for key, expr in bindings.items():
        if key == "D19@腰线共切轮廓":
            continue
        for size, variable in [
            ("7.5mm", "底角半径"),
            ("87.8125mm", "底弧半径"),
            ("15mm", "侧肩半径"),
            ("1039.130930062098mm", "腰弧半径"),
        ]:
            if expr.startswith(size):
                expr = f'"{variable}"' + expr[len(size) :]
        eq[key] = expr
    for i, station in enumerate(stations):
        x, y = f'"{station}轴X"', f'"{station}轴Y"'
        r = '"沉槽半径"'
        if i == 0:
            offsets = [
                x + "-" + r,
                y,
                x,
                y + "+" + r,
                x + "+14mm",
                y + "+" + r,
                x + "+14mm",
                y + "-10mm",
                x + "-" + r,
                y + "-10mm",
                r,
            ]
        elif i == 1:
            offsets = [
                x,
                y + "-" + r,
                x,
                y + "+" + r,
                x + "+12mm",
                y + "+" + r,
                x + "+12mm",
                y + "-" + r,
                x,
            ]
        else:
            delta = r + "/sqr(2)"
            run = "12mm/sqr(2)"
            offsets = [
                x + "+" + delta,
                y + "-" + delta,
                x + "-" + delta,
                y + "+" + delta,
                x + "-" + delta + "+" + run,
                y + "+" + delta + "+" + run,
                x + "+" + delta + "+" + run,
                y + "-" + delta + "+" + run,
                x,
            ]
        for j, expr in enumerate(offsets, 3):
            eq[f"D{j}@{station}开放沉槽轮廓"] = expr
    manager = call(doc.GetEquationMgr)
    before = {}
    for key, expr in eq.items():
        if "@" in key:
            dim = doc.Parameter(key)
            assert dim is not None, key
            before[key] = dim.SystemValue * 1000
        assert manager.Add2(-1, f'"{key}" = {expr}', False) >= 0, (key, expr)
    call(manager.EvaluateAll)
    info = status(doc)
    changes = {
        k: (v, doc.Parameter(k).SystemValue * 1000)
        for k, v in before.items()
        if abs(v - doc.Parameter(k).SystemValue * 1000) > 1e-5
    }
    print("方程", call(manager.GetCount), len(eq), "漂移", changes, flush=True)
    assert not changes and len(info["bodies"]) == 2 and call(manager.GetCount) == len(eq)
    dump(work / "原生方程.json", eq)


def remove_references(doc, rules, validate=status):
    referenced = set(rules)
    for value in rules.values():
        referenced.update(re.findall(r'"([^"]+@[^"]+)"', value))
    removed = []
    retained = []
    features = [f for f in validate(doc)["features"] if "constraint" in f]
    for f in features:
        feat = doc.FeatureByName(f["name"])
        manager = call(call(feat.GetSpecificFeature2).RelationManager)
        if not manager.GetRelations(2):
            continue
        doc.ClearSelection2(True)
        assert feat.Select2(False, 0)
        call(doc.EditSketch)
        sketch = call(doc.GetActiveSketch2)
        manager = call(sketch.RelationManager)
        doc.ClearSelection2(True)
        chosen = []
        for relation in reversed(manager.GetRelations(2) or ()):
            display = call(relation.GetDisplayDimension)
            assert display is not None
            dimension = display.GetDimension2(0)
            name = "@".join(dimension.FullName.split("@")[:2])
            assert dimension.DrivenState == 1
            if name in referenced:
                retained.append(name)
                continue
            assert call(display.GetNameForSelection) == name
            assert doc.Extension.SelectByID2(
                name, "DIMENSION", 0, 0, 0, True, 0, sk.NULL_DISP, 0
            ), name
            chosen.append(name)
        if chosen:
            assert doc.SelectionManager.GetSelectedObjectCount2(-1) == len(chosen)
            assert doc.Extension.DeleteSelection2(0)
        removed.extend(chosen)
        doc.ClearSelection2(True)
        doc.SketchManager.InsertSketch(True)
        validate(doc)
        print(f["name"], chosen, retained, flush=True)
    return dict(removed=removed, retained=retained)


def build(doc, directory):
    global work
    work = directory
    bindings.clear()
    for stage in (envelope, internal, ports, build_posts, fasteners, engrave, link):
        print(stage.__name__, flush=True)
        stage(doc)
        status(doc)
    report = remove_references(doc, read(work / "原生方程.json"))
    assert not report["retained"]
    dump(work / "reference-cleanup.json", report)
