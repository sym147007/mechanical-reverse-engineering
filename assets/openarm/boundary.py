"""Additional check at X=71.413. Compare intersection samples against trimmed faces directly."""
from pathlib import Path
import sys
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.GCPnts import GCPnts_UniformAbscissa
from compare import (
    BASE,
    load_brep,
    load_step,
    children,
    TopAbs_SOLID,
    TopAbs_FACE,
    TopAbs_EDGE,
    props,
    bounds,
    BRepAdaptor_Curve,
    TopoDS,
    gp_Pln,
    gp_Pnt,
    gp_Dir,
    BRepAlgoAPI_Section,
    sha,
    dump,
)


def distances(a, b):
    plane = gp_Pln(gp_Pnt(71.413, 0, 0), gp_Dir(1, 0, 0))
    section = BRepAlgoAPI_Section(a, plane, False)
    section.Approximation(True)
    section.Build()
    assert section.IsDone()
    faces = [(bounds(f), f) for f in children(b, TopAbs_FACE)]
    largest = -1
    samples = 0
    for edge in children(section.Shape(), TopAbs_EDGE):
        curve = BRepAdaptor_Curve(TopoDS.Edge_s(edge))
        grid = GCPnts_UniformAbscissa(curve, 0.10)
        params = [curve.FirstParameter(), curve.LastParameter()]
        if grid.IsDone():
            params.extend(grid.Parameter(i + 1) for i in range(grid.NbPoints()))
        for t in set(params):
            p = curve.Value(t)
            point = p.Coord()
            vertex = BRepBuilderAPI_MakeVertex(p).Vertex()
            candidates = []
            for i, (box, face) in enumerate(faces, 1):
                if all(box[j] - 0.01 <= point[j] <= box[j + 3] + 0.01 for j in range(3)):
                    op = BRepExtrema_DistShapeShape(vertex, face)
                    assert op.IsDone()
                    candidates.append((op.Value(), i, op.PointOnShape2(1).Coord()))
            delta, face_id, other = min(candidates)
            samples += 1
            if delta > largest:
                largest = delta
                result = dict(maximum=largest, at=point, to=other, target_face=face_id)
    assert samples
    return dict(samples=samples, **result)


def run(directory, stem):
    source = BASE / "01/source.brep"
    path = directory / (stem + ".step")
    rows = []

    def bodies(shape):
        return sorted(children(shape, TopAbs_SOLID), key=lambda x: props(x)[1][2])

    for i, (a, b) in enumerate(zip(bodies(load_brep(source)), bodies(load_step(path))), 1):
        record = dict(
            body=i, source_to_candidate=distances(a, b), candidate_to_source=distances(b, a)
        )
        print(record, flush=True)
        rows.append(record)
    dump(
        directory / (stem + "-boundary.json"),
        dict(source=sha(source), step=sha(path), x=71.413, rows=rows),
    )


if __name__ == "__main__":
    run(Path(sys.argv[1]), sys.argv[2])
