import sys, itertools, hashlib, json
from pathlib import Path
import numpy as np

BASE = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False), "utf8")
    tmp.replace(path)


def read(path):
    return json.loads(path.read_text("utf8"))


import io
import math


from OCP.BRep import BRep_Builder
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepTools import BRepTools
from OCP.Bnd import Bnd_Box
from OCP.GProp import GProp_GProps
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_Reader
from OCP.TopAbs import TopAbs_FACE, TopAbs_SOLID, TopAbs_EDGE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS, TopoDS_Shape


def load_step(path):
    reader = STEPControl_Reader()
    if reader.ReadStream("local.step", io.BytesIO(path.read_bytes())) != IFSelect_RetDone:
        raise ValueError("STEP 读取失败")
    if not reader.TransferRoots():
        raise ValueError("STEP 未转换出几何")
    return reader.OneShape()


def load_brep(path):
    shape = TopoDS_Shape()
    BRepTools.Read_s(shape, io.BytesIO(path.read_bytes()), BRep_Builder())
    if shape.IsNull():
        raise ValueError("B-Rep 读取失败")
    return shape


def children(shape, kind):
    exp = TopExp_Explorer(shape, kind)
    while exp.More():
        yield exp.Current()
        exp.Next()


def vec(pt):
    return [round(x, 10) for x in pt.Coord()]


def props(shape, dim=3):
    p = GProp_GProps()
    if dim == 3:
        BRepGProp.VolumeProperties_s(shape, p, 1e-9)
    else:
        BRepGProp.SurfaceProperties_s(shape, p, 1e-8)
    return p.Mass(), vec(p.CentreOfMass())


def bounds(shape):
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    return [round(v, 7) for v in box.Get()]


from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.TopTools import TopTools_ListOfShape


def difference(a, b):
    args, tools = TopTools_ListOfShape(), TopTools_ListOfShape()
    args.Append(a)
    tools.Append(b)
    op = BRepAlgoAPI_Cut()
    op.SetNonDestructive(True)
    op.SetArguments(args)
    op.SetTools(tools)
    op.Build()
    if not op.IsDone() or op.Shape().IsNull():
        raise ValueError("布尔运算失败")
    residual = op.Shape()
    if not BRepCheck_Analyzer(residual).IsValid():
        raise ValueError("差集拓扑无效")
    lumps = []
    for solid in children(residual, TopAbs_SOLID):
        volume, center = props(solid)
        if volume < 0:
            raise ValueError("差集有负体积")
        lumps.append(dict(volume=volume, center=center, bounds=bounds(solid)))
    return dict(
        volume=sum(x["volume"] for x in lumps), pieces=sorted(lumps, key=lambda x: -x["volume"])
    )


def compare(index, candidate, output):
    source = BASE / index / "source.brep"
    ref = load_brep(source)
    test = load_step(candidate)
    original = list(children(ref, TopAbs_SOLID))
    new = list(children(test, TopAbs_SOLID))
    result = dict(source=sha(source), candidate=sha(candidate), bodies=[], status="待复核")
    if len(original) != len(new) or not original:
        result["status"] = "实体数不一致"
        dump(output, result)
        return
    before = [props(body) for body in original]
    after = [props(body) for body in new]

    def score(order):
        return sum(
            math.dist(before[i][1], after[j][1]) + abs(before[i][0] - after[j][0]) ** (1 / 3)
            for i, j in enumerate(order)
        )

    mapping = min(itertools.permutations(range(len(new))), key=score)
    for i, j in enumerate(mapping):
        a, b = original[i], new[j]
        record = dict(
            reference=i + 1, test=j + 1, original_volume=before[i][0], test_volume=after[j][0]
        )
        result["bodies"].append(record)
        try:
            for part in (a, b):
                if not BRepCheck_Analyzer(part).IsValid() or props(part)[0] <= 0:
                    raise ValueError("输入实体无效")
            record["missing"] = difference(a, b)
            record["extra"] = difference(b, a)
            m, e = record["missing"]["volume"], record["extra"]["volume"]
            record["balance_mm3"] = abs(before[i][0] - after[j][0] - m + e)
            if record["balance_mm3"] > max(1e-5, 1e-6 * before[i][0]):
                raise ValueError("体积守恒残差超出数值复算界限")
            if m or e:
                record["issue"] = "存在差集"
        except Exception as exc:
            record["issue"] = str(exc)
        print(
            index,
            i + 1,
            record.get("issue", "待特征核对"),
            [record.get(k, {}).get("volume") for k in ("missing", "extra")],
            flush=True,
        )
    if any(r.get("issue") for r in result["bodies"]):
        result["status"] = "未通过"
    else:
        result["status"] = "逐体互减无残体，剖面及编辑另判"
    dump(output, result)


from OCP.BRepAlgoAPI import BRepAlgoAPI_Section
from OCP.ShapeAnalysis import ShapeAnalysis_FreeBounds
from OCP.TopTools import TopTools_HSequenceOfShape
from OCP.gp import gp_Pln, gp_Pnt, gp_Dir
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
from OCP.BRep import BRep_Tool
from OCP.GCPnts import GCPnts_QuasiUniformDeflection
from shapely.geometry import MultiLineString, Polygon
from shapely import hausdorff_distance
from shapely.validation import explain_validity


def shoulder_section(body, z, lines):
    """Use the two cylindrical supports to evaluate the four shoulder generators."""
    cylinders = {}
    for face in children(body, TopAbs_FACE):
        surface = BRepAdaptor_Surface(TopoDS.Face_s(face))
        box = bounds(face)
        if surface.GetType().name != "GeomAbs_Cylinder" or not box[2] < z < box[5]:
            continue
        cyl = surface.Cylinder()
        x, y, h = cyl.Location().Coord()
        side = 1 if box[0] > 0 else -1
        radius = cyl.Radius()
        if abs(radius - 49.5) < 1e-6:
            assert abs(cyl.Axis().Direction().X()) > 0.999999
            cylinders[side, "shoulder"] = (y, h, radius)
        if radius > 1000:
            assert abs(cyl.Axis().Direction().Z()) > 0.999999
            cylinders[side, "inside" if radius > 1040 else "outside"] = (abs(x), y, radius)
    segments = []
    for side in (-1, 1):
        y, h, r = cylinders[side, "shoulder"]
        for sign in (-1, 1):
            level = y + sign * np.sqrt(r * r - (z - h) ** 2)
            row = []
            for role in ("inside", "outside"):
                cx, cy, rw = cylinders[side, role]
                row.append((side * (cx - np.sqrt(rw * rw - (level - cy) ** 2)), level))
            segments.append(np.array(row))
    raw = [s for s in lines if 680 < s[0, 1] < 699 and np.ptp(s[:, 1]) < 1e-6]
    paths = [s for s in lines if not (680 < s[0, 1] < 699 and np.ptp(s[:, 1]) < 1e-6)]
    offsets = []
    for segment in segments:
        for point in segment:
            candidates = [
                (np.linalg.norm(curve[k] - point), i, k)
                for i, curve in enumerate(paths)
                for k in (0, -1)
            ]
            distance, i, k = min(candidates)
            assert distance < 0.01 and sorted(candidates)[1][0] > 0.1
            offsets.append(float(distance))
            paths[i][k] = point
    paths.extend(segments)
    area = []
    gaps = []
    while paths:
        chain = paths.pop().copy()
        while np.linalg.norm(chain[0] - chain[-1]) > 1e-3:
            distance, i, k = min(
                (np.linalg.norm(curve[k] - chain[-1]), i, k)
                for i, curve in enumerate(paths)
                for k in (0, -1)
            )
            assert distance < 1e-3, distance
            gaps.append(float(distance))
            curve = paths.pop(i)
            oriented = curve if k == 0 else curve[::-1]
            chain[-1] = (chain[-1] + oriented[0]) / 2
            chain = np.vstack([chain, oriented[1:]])
        gaps.append(float(np.linalg.norm(chain[0] - chain[-1])))
        chain[0] = chain[-1] = (chain[-1] + chain[0]) / 2
        polygon = Polygon(chain)
        assert polygon.is_valid, explain_validity(polygon)
        area.append(polygon.area)
    diagnostic = dict(
        raw_generators=len(raw),
        analytic_generators=[s.tolist() for s in segments],
        max_trim_endpoint_offset=max(offsets),
        max_other_gap=max(gaps),
    )
    return (
        sorted(area),
        MultiLineString([s for s in lines if not any(s is a for a in raw)] + segments),
        diagnostic,
    )


def cap_section(body, plane, chord):
    """At the lower boss use a bounded planar common. Check both connected lands."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from OCP.TopAbs import TopAbs_WIRE

    assert max(map(abs, bounds(body))) < 90
    patch = BRepBuilderAPI_MakeFace(plane, -100.0, 100.0, -100.0, 100.0).Face()
    op = BRepAlgoAPI_Common(body, patch)
    assert op.IsDone() and BRepCheck_Analyzer(op.Shape()).IsValid()
    lands = list(children(op.Shape(), TopAbs_FACE))
    assert len(lands) == 2
    areas = []
    paths = []
    for face in lands:
        wires = list(children(face, TopAbs_WIRE))
        assert len(wires) == 1 and BRep_Tool.IsClosed_s(wires[0])
        areas.append(abs(props(face, 2)[0]))
        for edge in children(face, TopAbs_EDGE):
            curve = BRepAdaptor_Curve(TopoDS.Edge_s(edge))
            sample = GCPnts_QuasiUniformDeflection(curve, chord)
            assert sample.IsDone() and sample.NbPoints() >= 2
            paths.append([sample.Value(i).Coord()[::2] for i in range(1, sample.NbPoints() + 1)])
    return (
        sorted(areas),
        MultiLineString(paths),
        dict(method="bounded planar common", axes="XZ", lands=len(lands)),
    )


def intersect(body, origin, normal, chord, cap_boss=False):
    plane = gp_Pln(gp_Pnt(*origin), gp_Dir(*normal))
    if cap_boss:
        return cap_section(body, plane, chord)
    operation = BRepAlgoAPI_Section(body, plane, False)
    operation.Approximation(True)
    operation.Build()
    assert operation.IsDone()
    edges = TopTools_HSequenceOfShape()
    wires = TopTools_HSequenceOfShape()
    basis = np.array([plane.XAxis().Direction().Coord(), plane.YAxis().Direction().Coord()])
    lines = []
    for edge in children(operation.Shape(), TopAbs_EDGE):
        edges.Append(edge)
        curve = BRepAdaptor_Curve(TopoDS.Edge_s(edge))
        sample = GCPnts_QuasiUniformDeflection(curve, chord)
        assert sample.IsDone()
        pts = [sample.Value(i).Coord() for i in range(1, sample.NbPoints() + 1)]
        if len(pts) > 1:
            lines.append(np.asarray(pts) @ basis.T)
    if normal == (0, 0, 1) and 18.8 < origin[2] < 19.2 and props(body)[1][2] > 0:
        return shoulder_section(body, origin[2], lines)
    ShapeAnalysis_FreeBounds.ConnectEdgesToWires_s(edges, 1e-6, False, wires)
    areas = []
    for i in range(1, wires.Length() + 1):
        wire = TopoDS.Wire_s(wires.Value(i))
        assert BRep_Tool.IsClosed_s(wire), ("open", origin, normal, i)
        face = BRepBuilderAPI_MakeFace(plane, wire, True).Face()
        assert BRepCheck_Analyzer(face).IsValid()
        areas.append(abs(props(face, 2)[0]))
    return sorted(areas), MultiLineString(lines), None


def verify(number, directory, stem):
    plan_file = BASE / ("caps-plan.json" if number.endswith("-caps") else "plan.json")
    plan = read(plan_file)[number]
    path = directory / (stem + ".step")
    comparison = directory / (stem + "-difference.json")
    compare(number, path, comparison)
    results = read(comparison)
    assert results["bodies"], results
    sources = list(children(load_brep(BASE / number / "source.brep"), TopAbs_SOLID))
    rebuilt = list(children(load_step(path), TopAbs_SOLID))
    rows = []
    for pair in results["bodies"]:
        a, b = sources[pair["reference"] - 1], rebuilt[pair["test"] - 1]
        for group in ("focus", "holdout"):
            for axis, levels in plan[group].items():
                normal = tuple(int(axis == k) for k in "XYZ")
                for h in levels:
                    origin = tuple(v * h for v in normal)
                    row = dict(group=group, source_body=pair["reference"], axis=axis, level=h)
                    try:
                        chord = 1e-5 if h == 19 else 1e-4
                        cap_boss = (
                            number.endswith("-caps")
                            and pair["reference"] == 2
                            and axis == "Y"
                            and h == -17.75
                        )
                        p, l, prev = intersect(a, origin, normal, chord, cap_boss)
                        q, r, now = intersect(b, origin, normal, chord, cap_boss)
                        if not p and not q and l.is_empty and r.is_empty:
                            continue
                        row.update(
                            original=p,
                            rebuilt=q,
                            source_diagnostic=prev,
                            rebuilt_diagnostic=now,
                            chord=chord,
                        )
                        assert p and len(p) == len(q), "loop count"
                        delta = max(abs(x - y) for x, y in zip(p, q))
                        distance = float(hausdorff_distance(l, r))
                        row.update(max_area_delta=delta, sampled_hausdorff=distance)
                        assert delta <= 0.01 and distance <= 0.001, "review threshold"
                    except Exception as exc:
                        row["issue"] = repr(exc)
                        print(row, flush=True)
                    rows.append(row)
    dump(
        directory / (stem + "-sections.json"),
        dict(source=results["source"], step=sha(path), plan=sha(plan_file), rows=rows),
    )
    print(number, stem, len(rows), "flags", sum("issue" in row for row in rows), flush=True)
    if any("issue" in pair for pair in results["bodies"]):
        raise SystemExit("Body review required. See the difference and section reports.")
    if not rows or any("issue" in row for row in rows):
        raise SystemExit("Section review required. See the issues in the section report.")


if __name__ == "__main__":
    number, directory, stem = sys.argv[1:]
    verify(number, Path(directory), stem)
