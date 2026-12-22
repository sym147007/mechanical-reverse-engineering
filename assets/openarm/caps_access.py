"""Test axial access to the finished cap interfaces, separately from stock and fixtures."""
import sys
import math
from pathlib import Path
from compare import BASE, TopAbs_SOLID, children, load_step, load_brep, props, sha, dump
from compare import BRepCheck_Analyzer
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common


def check(body, base, direction, radius, start, end):
    p = [x + start * d for x, d in zip(base, direction)]
    tool = BRepPrimAPI_MakeCylinder(
        gp_Ax2(gp_Pnt(*p), gp_Dir(*direction)), radius, end - start
    ).Shape()
    op = BRepAlgoAPI_Common(body, tool)
    assert op.IsDone() and BRepCheck_Analyzer(op.Shape()).IsValid()
    volume = sum(props(piece)[0] for piece in children(op.Shape(), TopAbs_SOLID))
    return dict(radius=radius, interval=[start, end], intersection_mm3=volume)


def verify(number, path):
    assert number in ("20-caps", "21-caps")
    source_path = BASE / number / "source.brep"
    reference = list(children(load_brep(source_path), TopAbs_SOLID))
    candidate = list(children(load_step(path), TopAbs_SOLID))
    assert len(reference) == 2 and len(candidate) == 2
    hand = 1 if number == "20-caps" else -1
    offset = 0 if hand == 1 else -1.6
    rows = []

    def sweep(body, role, origin, direction, parts):
        segments = [check(body, origin, direction, r, a, b) for r, a, b in parts]
        rows.append(
            dict(
                version=version, feature=role, origin=origin, direction=direction, segments=segments
            )
        )

    for version, bodies in [("source", reference), ("reopened", candidate)]:
        body, front = sorted(bodies, key=lambda item: props(item)[0])
        # Circle of tool centres between R14.75 and R26.5. Twelve approach stations only.
        for i in range(12):
            angle = math.radians(30 * i)
            x = offset + hand * (-18 + 20.625 * math.cos(angle))
            y = 20.625 * math.sin(angle)
            sweep(body, "B1 环腔", [x, y, 6], [0, 0, -1], [(4, 0, 22), (10, 22, 72)])
        for y in (-17.75, 17.75):
            sweep(front, "B2 通孔", [offset, y, -57.5], [0, 0, -1], [(1.6, 0, 28), (8, 28, 80)])
            sweep(front, "B2 沉孔", [offset, y, -60.5], [0, 0, -1], [(3, 0, 24), (8, 24, 80)])
    dump(
        path.with_name("access.json"),
        dict(source=sha(source_path), candidate=sha(path), tests=rows),
    )
    assert all(t["intersection_mm3"] == 0 for r in rows for t in r["segments"])
    print(number, len(rows), "clear")


if __name__ == "__main__":
    verify(sys.argv[1], Path(sys.argv[2]))
