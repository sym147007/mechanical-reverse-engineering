"""Shared native features for the wrist components. Inputs in mm."""
import math
from native import call, sk, apply_fillet_all_edges, rename, status, dump
from cover import Contour, line, bindings, cut, dimensioned


def circle(doc, name, center, diameter, depth, *, boss=False, start=0, through=False):
    x, y = center
    r = diameter / 2
    sk.make_or_select_plane(doc, "Z", start)
    if start:
        plane = name + "起始面"
        rename(doc, plane)
        assert doc.FeatureByName(plane).Select2(False, 0)
    sketch = name + "定位"
    edge = dict(
        t="C", r=r, c=[x, y, start], p0=[x + r, y, start], p1=[x + r, y, start], pm=[x - r, y, start]
    )
    dimensioned(doc, "Z", sketch, [[edge]])
    if boss:
        feat = doc.FeatureManager.FeatureExtrusion2(
            True,
            False,
            False,
            0,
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
            True,
            True,
            True,
            0,
            0.0,
            False,
        )
        assert feat, name
        feat.Name = name
        return feat
    return cut(doc, name, depth, True, end=1 if through else 0)


def axis(doc, name, radius):
    doc.ClearSelection2(True)
    for face in call(doc.GetBodies2(0, False)[0].GetFaces):
        surf = call(face.GetSurface)
        if call(surf.IsCylinder) and abs(call(surf.CylinderParams)[6] - radius / 1000) < 1e-9:
            assert face.Select4(False, sk.NULL_DISP)
            assert doc.InsertAxis2(True)
            rename(doc, name)
            return doc.FeatureByName(name)
    raise ValueError(name)


def repeat(doc, name, datum, seeds, count, reverse=False):
    doc.ClearSelection2(True)
    for seed in seeds:
        assert seed.Select2(True, 4)
    assert datum.Select2(True, 1)
    full = count != 5
    angle = 2 * math.pi if full else math.pi / 3
    feature = doc.FeatureManager.FeatureCircularPattern4(
        count, angle, reverse, "NULL", False, full, False
    )
    assert feature, name
    feature.Name = name
    doc.ClearSelection2(True)
    status(doc)


def round_edges(doc, name, radius, condition, count):
    selected = []

    def match(a, b):
        if math.dist(a[:2], b[:2]) > 1e-6 or not condition(a, b):
            return False
        selected.append(a)
        return True

    assert apply_fillet_all_edges(doc, radius, match) and len(selected) == count, (name, selected)
    rename(doc, name)


def radial_slot(doc, hub, angle, pitch, overrun, depth, hub_expr, center_expr, start=0):
    # A single semicircle, two tangent sides and a cap beyond the OD.
    name = "开放沉槽"
    sk.make_or_select_plane(doc, "Z", start)
    if start:
        rename(doc, "沉槽端面")
        assert doc.FeatureByName("沉槽端面").Select2(False, 0)

    def point(u, v):
        return (
            hub[0] + u * math.cos(angle) - v * math.sin(angle),
            hub[1] + u * math.sin(angle) + v * math.cos(angle),
            start,
        )

    a, b = point(pitch, 3.25), point(pitch, -3.25)
    c, d = point(overrun, -3.25), point(overrun, 3.25)
    arc = dict(t="C", c=point(pitch, 0), p0=a, p1=b, pm=point(pitch - 3.25, 0), r=3.25)
    profile = Contour(doc, "Z", name + "轮廓", [arc, line(b, c), line(c, d), line(d, a)])
    root, side, cap, opposite = profile.segments
    for flank in (side, opposite):
        profile.relate("sgTANGENT", root, flank)
        profile.relate("sgPERPENDICULAR", cap, flank)
    profile.center(0, *center_expr)
    profile.radius(0, '"沉孔直径"/2')
    mgr = doc.SketchManager
    mgr.AddToDB = True
    ray = mgr.CreateCenterLine(*(v / 1000 for v in (*hub, 0, *point(pitch, 0)[:2], 0)))
    mgr.AddToDB = False
    profile.relate("sgCOINCIDENT", call(ray.GetEndPoint2), call(root.GetCenterPoint2))
    for i, expr in enumerate(hub_expr):
        profile.coord(call(ray.GetStartPoint2), i, expr)
    profile.relate("sgPARALLEL", side, ray)
    doc.ClearSelection2(True)
    assert side.Select4(False, sk.NULL_DISP)
    display = doc.AddDimension2(c[0] / 1000, c[1] / 1000, 0.0)
    profile.record(display, overrun - pitch, None)
    profile.finish()
    return cut(doc, name, depth, not start)


def link(doc, variables, dimensions, directory):
    eq = {k: f"{v}mm" for k, v in variables.items()}
    eq.update(bindings)
    eq.update(dimensions)
    manager = call(doc.GetEquationMgr)
    original = {}
    for key, expr in eq.items():
        if "@" in key:
            dim = doc.Parameter(key)
            assert dim is not None, key
            original[key] = dim.SystemValue * 1000
        assert manager.Add2(-1, f'"{key}" = {expr}', False) >= 0, (key, expr)
    call(manager.EvaluateAll)
    info = status(doc)
    diff = {
        k: (v, doc.Parameter(k).SystemValue * 1000)
        for k, v in original.items()
        if abs(doc.Parameter(k).SystemValue * 1000 - v) > 1e-6
    }
    print("Drift", diff, "Bodies", info["bodies"], flush=True)
    assert not diff and call(manager.GetCount) == len(eq)
    dump(directory / "原生方程.json", eq)
