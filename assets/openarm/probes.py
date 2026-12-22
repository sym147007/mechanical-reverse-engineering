from compare import (
    BASE,
    Path,
    sha,
    dump,
    load_step,
    load_brep,
    children,
    props,
    TopAbs_SOLID,
    gp_Dir,
    gp_Pnt,
)
from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
from OCP.gp import gp_Lin
import sys


def probe(body, x, k, start, stop):
    inter = IntCurvesFace_ShapeIntersector()
    inter.Load(body, 1e-7)
    delta = 0.025
    normal = gp_Dir(0, 1 - k, k)
    for index in range(round((stop - start) / delta)):
        level = start + (index + 0.5) * delta
        line = gp_Lin(gp_Pnt(x, level * k, level * (1 - k)), normal)
        inter.Perform(line, -200.0, 800.0)
        assert inter.IsDone()
        hits = sorted(inter.WParameter(i + 1) for i in range(inter.NbPnt()))
        yield level, hits


def inspect(directory, stem):
    path = directory / (stem + ".step")
    source = BASE / "01/source.brep"
    groups = [
        sorted(children(item, TopAbs_SOLID), key=lambda b: props(b)[1][2])
        for item in (load_brep(source), load_step(path))
    ]
    rows = []
    for i, (a, b) in enumerate(zip(*groups), 1):
        for k, start, stop in [(1, 600, 770), (0, -130, 50)]:
            stats = dict(
                body=i,
                ray_axis="Z" if k else "Y",
                start=start,
                stop=stop,
                step=0.025,
                x=71.413,
                wrong_count=0,
                odd_count=0,
                active=0,
                max_error=0.0,
                samples=0,
                area=[0.0, 0.0],
            )
            for (v, l), (_, r) in zip(
                probe(a, 71.413, k, start, stop), probe(b, 71.413, k, start, stop)
            ):
                stats["samples"] += 1
                if not l and not r:
                    continue
                stats["active"] += 1
                if len(l) != len(r):
                    stats["wrong_count"] += 1
                    continue
                if len(l) % 2:
                    stats["odd_count"] += 1
                    stats.setdefault("odd_intersections", []).append(
                        dict(level=v, source=l, candidate=r)
                    )
                    continue
                delta = max(abs(u - v) for u, v in zip(l, r))
                if delta > stats["max_error"]:
                    stats.update(max_error=delta, worst_level=v, original=l, candidate=r)
                for j, hits in enumerate([l, r]):
                    stats["area"][j] += 0.025 * sum(hi - lo for lo, hi in zip(hits[::2], hits[1::2]))
            stats["area_delta"] = abs(stats["area"][0] - stats["area"][1])
            rows.append(stats)
            print(
                i,
                k,
                stats["wrong_count"],
                stats["odd_count"],
                stats["max_error"],
                stats["area_delta"],
                flush=True,
            )
    dump(
        directory / (stem + "-rays.json"), dict(original=sha(source), candidate=sha(path), rows=rows)
    )


if __name__ == "__main__":
    inspect(Path(sys.argv[1]), sys.argv[2])
