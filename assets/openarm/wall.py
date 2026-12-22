from pathlib import Path
import pythoncom
from native import call, opened, status, read, BASE, dump, sha, session
from edits import measure
import sys


def collect(doc):
    result = {}
    for body in doc.GetBodies2(0, False):
        if body.GetMassProperties(1.0)[2] > -0.03:
            continue
        for face in call(body.GetFaces):
            name = call(face.GetFeature).Name
            record = [
                round(call(face.GetArea) * 1e6, 6),
                [round(v * 1000, 5) for v in call(face.GetBox)],
            ]
            result.setdefault(name, []).append(record)
    return result


def study(sw, d):
    path = d / "OpenArm-01.SLDPRT"
    with opened(sw, path) as (doc, e, w):
        assert not e
        status(doc)
        prev = collect(doc)
        manager = call(doc.GetEquationMgr)
        ole = manager._oleobj_
        field = ole.GetIDsOfNames("Equation")
        assert ole.Invoke(field, 0, pythoncom.DISPATCH_PROPERTYGET, True, 0).startswith('"壳厚"')
        ole.Invoke(field, 0, pythoncom.DISPATCH_PROPERTYPUT, False, 0, '"壳厚" = 1.95mm')
        call(manager.EvaluateAll)
        status(doc)
        now = collect(doc)
        changes = {
            k: [prev.get(k, []), now.get(k, [])]
            for k in set(now) | set(prev)
            if len(prev.get(k, [])) != len(now.get(k, []))
        }
        print([(k, len(v[0]), len(v[1]), sorted(v[1])[:3]) for k, v in changes.items()])
        plan = read(BASE / "plan.json")["01"]
        nominal = {k: pair[0] for k, pair in plan["changes"].items()}
        checks = measure(doc, "01", nominal | {"壳厚": 1.95})
        dump(d / "wall-study.json", dict(model=sha(path), before_after=changes, checks=checks))


if __name__ == "__main__":
    with session(sys.argv[1]) as sw:
        study(sw, Path(sys.argv[2]).resolve())
