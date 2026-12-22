"""Optional reproduction of local definitions and original artwork from the assembly STEP."""
import sys
from pathlib import Path
from compare import BASE, read, dump, sha, load_brep, vec, props, bounds, children
from OCP.TopAbs import TopAbs_WIRE
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDataStd import TDataStd_Name
from OCP.TDF import TDF_LabelSequence
from OCP.TDocStd import TDocStd_Document
from OCP.XCAFDoc import XCAFDoc_DocumentTool

import math
import io
from collections import Counter
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepTools import BRepTools
from OCP.TopAbs import TopAbs_EDGE, TopAbs_SOLID, TopAbs_FACE
from OCP.TopoDS import TopoDS, TopoDS_Compound
from OCP.BRep import BRep_Builder
from OCP.IFSelect import IFSelect_RetDone


def face_record(shape, number):
    face = TopoDS.Face_s(shape)
    surface = BRepAdaptor_Surface(face)
    kind = surface.GetType().name[8:]
    area, centroid = props(face, 2)
    entry = dict(
        face=number,
        kind=kind,
        area=area,
        centroid=centroid,
        sense=face.Orientation().name,
        bounds=bounds(face),
    )
    if kind in ("Cylinder", "Plane", "Cone", "Sphere", "Torus"):
        geom = getattr(surface, kind)()
        entry.update(origin=vec(geom.Location()), axis=vec(geom.Position().Direction()))
        if kind in ("Cylinder", "Sphere"):
            entry["R"] = geom.Radius()
        elif kind == "Cone":
            entry.update(angle=math.degrees(geom.SemiAngle()), R=geom.RefRadius())
        elif kind == "Torus":
            entry.update(major=geom.MajorRadius(), minor=geom.MinorRadius())
        elif kind == "Plane":
            entry["d"] = sum(a * b for a, b in zip(entry["axis"], entry["origin"]))
    edges = []
    for edge in children(face, TopAbs_EDGE):
        curve = BRepAdaptor_Curve(TopoDS.Edge_s(edge))
        info = dict(
            kind=curve.GetType().name[8:],
            start=vec(curve.Value(curve.FirstParameter())),
            end=vec(curve.Value(curve.LastParameter())),
        )
        if info["kind"] == "Circle":
            circle = curve.Circle()
            info.update(
                R=circle.Radius(),
                center=vec(circle.Location()),
                axis=vec(circle.Axis().Direction()),
            )
        edges.append(info)
    entry["edges"] = edges
    return entry


def report(shape, detailed=False):
    records = []
    for solid in children(shape, TopAbs_SOLID):
        vol, center = props(solid)
        faces = list(children(solid, TopAbs_FACE))
        rec = dict(
            volume=vol,
            center=center,
            valid=BRepCheck_Analyzer(solid).IsValid(),
            bounds=bounds(solid),
            count=len(faces),
        )
        if detailed:
            rec["faces"] = [face_record(f, i) for i, f in enumerate(faces, 1)]
            rec["types"] = Counter(row["kind"] for row in rec["faces"])
        records.append(rec)
    return records


normal = (0, math.sin(math.radians(25)), math.cos(math.radians(25)))


def artwork(folder):
    body = list(children(load_brep(folder / "source.brep"), TopAbs_SOLID))[1]
    faces = list(children(body, TopAbs_FACE))
    data = read(folder / "source.json")["bodies"][1]["faces"]
    regions = []
    for face in (108, 115, 120, 126, 133, 138):
        source = faces[face - 1]
        depth = data[103]["d"] - data[face - 1]["d"]
        assert abs(depth - 1) < 1e-8
        rings = []
        for wire in children(source, TopAbs_WIRE):
            edges = []
            for edge in children(wire, TopAbs_EDGE):
                cv = BRepAdaptor_Curve(TopoDS.Edge_s(edge))
                first, last = cv.FirstParameter(), cv.LastParameter()
                if cv.GetType().name == "GeomAbs_Line":
                    poles = [cv.Value(u).Coord() for u in (first, last)]
                    knots = []
                else:
                    spline = cv.BSpline()
                    assert spline.Degree() == 3 and not spline.IsRational()
                    spline.Segment(first, last)
                    poles = [spline.Pole(i + 1).Coord() for i in range(spline.NbPoles())]
                    knots = [
                        spline.Knot(i)
                        for i in range(1, spline.NbKnots() + 1)
                        for _ in range(spline.Multiplicity(i))
                    ]
                    assert len(knots) == len(poles) + 4
                assert all(
                    abs(sum(n * x for n, x in zip(normal, p)) - data[face - 1]["d"]) < 1e-6
                    for p in poles
                )
                edges.append(
                    dict(knots=knots, poles=[[x + n for x, n in zip(p, normal)] for p in poles])
                )
            rings.append(edges)
        regions.append(dict(face=face, area=props(source, 2)[0], rings=rings))
    assert sum(len(r["rings"]) for r in regions) == 7
    volume = sum(r["area"] for r in regions)
    dump(
        folder / "mark.json",
        dict(
            source=sha(folder / "source.brep"),
            depth=1,
            normal=normal,
            regions=regions,
            volume=volume,
        ),
    )


def end_caps(shape):
    solids = list(children(shape, TopAbs_SOLID))
    assert len(solids) == 4
    rear, front = solids[:2]
    assert abs(bounds(rear)[5] - 8) < 1e-5 and abs(bounds(front)[2] + 69) < 1e-5
    builder = BRep_Builder()
    compound = TopoDS_Compound()
    builder.MakeCompound(compound)
    for body in (rear, front):
        builder.Add(compound, body)
    return compound


def extract(path, output):
    identity = sha(path)
    cases = [
        number
        for number in ("01", "06", "07", "20-caps", "21-caps")
        if read(BASE / number / "source.json")["sha256"] == identity
    ]
    assert cases, "Unknown input version"
    output.mkdir(parents=True, exist_ok=False)
    reader = STEPCAFControl_Reader()
    assert reader.ReadStream("main.step", io.BytesIO(path.read_bytes())) == IFSelect_RetDone
    doc = TDocStd_Document(TCollection_ExtendedString("BinXCAF"))
    assert reader.Transfer(doc)
    tool = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    labels = TDF_LabelSequence()
    tool.GetShapes(labels)
    labelled = {}
    for n in range(1, labels.Length() + 1):
        label = labels.Value(n)
        name = TDataStd_Name()
        if label.FindAttribute(TDataStd_Name.GetID_s(), name):
            key = name.Get().ToExtString()
            labelled[key] = tool.GetShape_s(label)
    print("Definitions", len(labelled), flush=True)
    for n in cases:
        folder = output / n
        folder.mkdir()
        reference = read(BASE / n / "source.json")
        name = reference["part"]
        shape = labelled[name]
        if n.endswith("-caps"):
            shape = end_caps(shape)
        data = report(shape, True)
        assert all(b["valid"] for b in data)
        assert [b["count"] for b in data] == [b["count"] for b in reference["bodies"]]
        stream = io.BytesIO()
        BRepTools.Write_s(shape, stream)
        (folder / "source.brep").write_bytes(stream.getvalue())
        dump(folder / "source.json", dict(part=name, file=path.name, sha256=identity, bodies=data))
        if n == "01":
            artwork(folder)
        for f in folder.iterdir():
            same = sha(f) == sha(BASE / n / f.name)
            print(
                n,
                name,
                f.name,
                "exact bytes" if same else "check version or serialization",
                sha(f),
                flush=True,
            )


if __name__ == "__main__":
    extract(Path(sys.argv[1]), Path(sys.argv[2]))
