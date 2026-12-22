"""J7_A. Offset indexing frame, D opening and two independent bore levels."""
import math
from native import BASE, read, sk, named, call, apply_fillet_all_edges
from sketches import make_oblique_plane_from_normal_origin
from cover import Contour, bindings, line, cut
from wrist import axis, circle, repeat, radial_slot, round_edges, link

faces = read(BASE / "06/source.json")["bodies"][0]["faces"]
cx, cy, _ = faces[12]["origin"]
theta = math.atan2(faces[5]["axis"][1], faces[5]["axis"][0])
side_offset = cy * math.cos(theta) - cx * math.sin(theta)
main_radius = faces[15]["R"]
shoulder_radius = faces[49]["R"]
corner_radius = faces[53]["R"]


def local(u, v):
    c, s = math.cos(theta), math.sin(theta)
    return (cx + c * u - s * v) / 1000, (cy + s * u + c * v) / 1000, 0.0


def d_bore(doc):
    sk.make_or_select_plane(doc, "Z", 0)
    manager = doc.SketchManager
    manager.InsertSketch(True)
    sketch = call(manager.ActiveSketch)
    origin = sk.get_origin_name(doc)
    axes = sk._add_datum_axes(doc, origin)
    r = main_radius
    a, b, c, d = local(-r, 0), local(r, 0), local(r, 7.5), local(-r, 7.5)
    manager.AddToDB = True
    arc = manager.CreateArc(*local(0, 0), *a, *b, 1)
    right = manager.CreateLine(*b, *c)
    top = manager.CreateLine(*c, *d)
    left = manager.CreateLine(*d, *a)
    manager.AddToDB = False

    def relate(first, second, relation):
        doc.ClearSelection2(True)
        assert first.Select4(False, sk.NULL_DISP)
        assert second.Select4(True, sk.NULL_DISP)
        doc.SketchAddConstraints(relation)

    for u, v in [(arc, right), (right, top), (top, left), (left, arc)]:
        end, start = call(u.GetEndPoint2), call(v.GetStartPoint2)
        assert math.hypot(end.X - start.X, end.Y - start.Y) < 1e-8
        if call(end.GetID) != call(start.GetID):
            relate(end, start, "sgCOINCIDENT")
    for side in (left, right):
        relate(side, arc, "sgTANGENT")
        relate(side, top, "sgPERPENDICULAR")
    center = call(arc.GetCenterPoint2)
    sk._constrain_point_xy_to_origin(doc, center, cx / 1000, cy / 1000, origin, *axes)
    doc.ClearSelection2(True)
    assert arc.Select4(False, sk.NULL_DISP)
    doc.AddDimension2(*local(0, -26))
    doc.ClearSelection2(True)
    assert call(arc.GetEndPoint2).Select4(False, sk.NULL_DISP)
    assert axes[0].Select4(True, sk.NULL_DISP)
    doc.AddDimension2(0.025, -0.001, 0)
    doc.ClearSelection2(True)
    assert right.Select4(False, sk.NULL_DISP)
    doc.AddDimension2(*local(24, 4))
    doc.ClearSelection2(True)
    print(
        "D profile",
        call(sketch.GetConstrainedStatus),
        len(call(sketch.RelationManager).GetRelations(2) or ()),
        flush=True,
    )
    assert call(sketch.GetConstrainedStatus) == 3
    assert not call(sketch.RelationManager).GetRelations(2)
    manager.InsertSketch(True)
    profile = sk.select_last_sketch(doc)
    profile.Name = "止口相切轮廓"
    assert profile.Select2(False, 0)
    cut = doc.FeatureManager.FeatureCut4(
        True,
        False,
        True,
        1,
        0,
        0.0085,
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
    named(doc, cut, "D形通口")


def round_corners(doc, name, radius, zmin, zmax, low_u, high_u):
    hits = []

    def match(a, b):
        if math.dist(a[:2], b[:2]) > 1e-6:
            return False
        if math.dist(sorted([a[2], b[2]]), [zmin, zmax]) > 1e-6:
            return False
        dx, dy = a[0] - cx, a[1] - cy
        u = dx * math.cos(theta) + dy * math.sin(theta)
        v = dy * math.cos(theta) - dx * math.sin(theta)
        if 6 < v < 8 and low_u < abs(u) < high_u:
            hits.append([u, v])
            return True
        return False

    assert apply_fillet_all_edges(doc, radius, match) and len(hits) == 2, hits
    named(doc, doc.FeatureByPositionReverse(0), name)


def drill(doc, cylinders):
    normal = cylinders[0]["axis"]
    plane, _ = make_oblique_plane_from_normal_origin(doc, normal, [0, 0, 0])
    doc.ClearSelection2(True)
    assert doc.Extension.SelectByID2(plane, "PLANE", 0, 0, 0, False, 0, sk.NULL_DISP, 0)
    manager = doc.SketchManager
    manager.InsertSketch(True)
    active = call(manager.ActiveSketch)
    matrix = call(active.ModelToSketchTransform).ArrayData
    centers = []
    for cylinder in cylinders:
        point = [x / 1000 for x in cylinder["origin"]]
        xy = tuple(
            sum(matrix[3 * k + i] * point[k] for k in range(3)) + matrix[9 + i] for i in (0, 1)
        )
        if all(math.dist(xy, prev) > 1e-8 for prev in centers):
            centers.append(xy)
    assert len(centers) == 2, centers
    origin = sk.get_origin_name(doc)
    axes = sk._add_datum_axes(doc, origin)
    manager.AddToDB = True
    circles = [manager.CreateCircleByRadius(x, y, 0, 0.00125) for x, y in centers]
    manager.AddToDB = False
    for bore, (x, y) in zip(circles, centers):
        sk._constrain_point_xy_to_origin(doc, call(bore.GetCenterPoint2), x, y, origin, *axes)
        doc.ClearSelection2(True)
        bore.Select4(False, sk.NULL_DISP)
        doc.AddDimension2(x + 0.003, y + 0.003, 0)
    manager.InsertSketch(True)
    profile = sk.select_last_sketch(doc)
    profile.Name = "双侧钻孔布局"
    assert profile.Select2(False, 0)
    cut = doc.FeatureManager.FeatureCut4(
        False,
        False,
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
    named(doc, cut, "两侧径向孔")


def position(angle, radius, offset):
    # Project local (u,v) into the assembly definition. SW distances are unsigned.
    c, s = [f"({v*1e6:.8f}/1000000)" for v in (math.cos(angle), math.sin(angle))]
    return (
        f'abs(({radius})*{c}-({offset})*{s}-"D3@车削圆坯定位")',
        f'abs(({radius})*{s}+({offset})*{c}-"D4@车削圆坯定位")',
    )


def flats(doc, datum):
    sk.select_std_plane(doc, "Z")
    points = [
        tuple(v * 1000 for v in local(x, y))
        for x, y in [(27.5, -10), (27.5, 10), (31, 10), (31, -10)]
    ]
    edges = [line(p, q) for p, q in zip(points, points[1:] + points[:1])]
    sketch = Contour(doc, "Z", "扁方边界", edges)
    for i in range(3):
        sketch.relate("sgPERPENDICULAR", sketch.segments[i], sketch.segments[i + 1])
    for j, v in enumerate(("-10mm", "10mm")):
        for i, expr in enumerate(position(theta, '"扁方跨距"/2', v)):
            sketch.coord(sketch.points[0][j], i, expr)
    doc.ClearSelection2(True)
    assert sketch.segments[1].Select4(False, sk.NULL_DISP)
    sketch.record(doc.AddDimension2(0.031, 0.013, 0.0), 3.5, None)
    sketch.finish()
    flat = cut(doc, "侧面扁方", 9, True, end=1)
    repeat(doc, "对侧扁方", datum, [flat], 2)
    round_edges(doc, "扁方过渡", 1, lambda a, b: abs(math.hypot(a[0] - cx, a[1] - cy) - 28.5) < 1e-6, 4)


def build(doc, directory):
    bindings.clear()
    hub = (cx, cy)
    circle(doc, "车削圆坯", hub, 57, 8.5, boss=True)
    datum = axis(doc, "车削分度轴", 28.5)
    flats(doc, datum)
    d_bore(doc)
    round_corners(doc, "直壁与平边过渡", corner_radius, 0, 8.5, 20, 21)
    circle(doc, "内台肩通孔", hub, 2 * shoulder_radius, 9, through=True)
    round_corners(doc, "台肩交界圆角", 0.5, 0, 8.5, 16, 18)
    circle(doc, "背面定位口", hub, 2 * main_radius, 2)
    round_corners(doc, "背口交界圆角", 0.5, 0, 2, 18, 20)
    az = theta + math.pi / 2
    location = (cx + 25 * math.cos(az), cy + 25 * math.sin(az))
    hole = circle(doc, "轴向安装孔", location, 3.4, 9, through=True)
    center = position(az, '"轴向孔距圆"/2', "0mm")
    base = ('"D3@车削圆坯定位"', '"D4@车削圆坯定位"')
    slot = radial_slot(doc, hub, az, 25, 31, 5, base, center, start=8.5)
    repeat(doc, "三组孔槽等分", datum, [hole, slot], 3)
    round_edges(
        doc,
        "槽口过渡",
        1,
        lambda a, b: abs(math.hypot(a[0] - cx, a[1] - cy) - 28.5) < 1e-6
        and abs(abs(a[2] - b[2]) - 5) < 1e-6,
        6,
    )
    drill(doc, [faces[i - 1] for i in (4, 5, 6, 12)])
    features = []
    feat = call(doc.FirstFeature)
    while feat:
        if call(feat.GetTypeName2) in ("RefPlane", "ProfileFeature"):
            features.append(feat)
        feat = call(feat.GetNextFeature)
    features[-3].Name = "侧钻方向线"
    features[-2].Name = "侧钻基准面"
    variables = {
        "定位口半径": 20.2,
        "台肩半径": round(shoulder_radius, 10),
        "平边高": 7.5,
        "总厚": 8.5,
        "轴向孔距圆": 50,
        "通孔直径": 3.4,
        "径向孔距": 8.5,
        "扁方跨距": 55,
        "沉孔直径": 6.5,
        "槽底厚": 3.5,
        "背口深": 2,
        "径向孔径": 2.5,
        "外径": 57,
        "出口圆角": 1,
    }
    eq = {
        "D1@车削圆坯": '"总厚"',
        "D5@车削圆坯定位": '"外径"',
        "D1@沉槽端面": '"总厚"',
        "D1@开放沉槽": '"总厚"-"槽底厚"',
        "D1@背面定位口": '"背口深"',
        "D1@扁方过渡": '"出口圆角"',
        "D1@槽口过渡": '"出口圆角"',
        "D5@止口相切轮廓": '"定位口半径"',
        "D7@止口相切轮廓": '"平边高"',
        "D6@止口相切轮廓": f'"D4@车削圆坯定位"-"定位口半径"*{math.sin(theta)*1e6:.8f}/1000000',
        "D5@内台肩通孔定位": '2*"台肩半径"',
        "D5@背面定位口定位": '2*"定位口半径"',
        "D1@直壁与平边过渡": '"定位口半径"-sqr("定位口半径"^2-"平边高"^2)',
        "D1@背口交界圆角": '"D1@台肩交界圆角"',
        "D3@轴向安装孔定位": center[0],
        "D4@轴向安装孔定位": center[1],
        "D5@轴向安装孔定位": '"通孔直径"',
        "D4@双侧钻孔布局": f'"径向孔距"/2+{-side_offset:.14f}mm',
        "D7@双侧钻孔布局": f'"径向孔距"/2-{-side_offset:.14f}mm',
    }
    for name in ("止口相切轮廓", "内台肩通孔定位", "背面定位口定位"):
        for i, expr in enumerate(base, 3):
            eq[f"D{i}@{name}"] = expr
    for j in (3, 6):
        eq[f"D{j}@双侧钻孔布局"] = '("总厚"+"背口深")/2'
        eq[f"D{j+2}@双侧钻孔布局"] = '"径向孔径"'
    link(doc, variables, eq, directory)
