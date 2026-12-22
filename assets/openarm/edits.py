"""Read native analytic faces after edits. Rebuild and restore on a private copy."""
import math
import sys
import shutil
from pathlib import Path
import pythoncom
from native import sha, read, dump, call, opened, session, status
from build import inspect, export_step, plan_file


def measure(doc, number, values):
    cylinders = []
    planes = []
    for body in doc.GetBodies2(0, False):
        assert call(body.Check) == 1
        for face in call(body.GetFaces):
            surface = call(face.GetSurface)
            if call(surface.IsCylinder):
                x, y, z, u, v, w, r = call(surface.CylinderParams)
                cylinders.append((x * 1000, y * 1000, z * 1000, u, v, w, r * 1000))
            elif call(surface.IsPlane):
                u, v, w, x, y, z = call(surface.PlaneParams)
                planes.append((u, v, w, x * 1000, y * 1000, z * 1000))
    checks = []

    def check(label, expected, choices):
        actual = min(choices, key=lambda v: math.dist(v, expected))
        checks.append(
            dict(feature=label, expected=expected, actual=actual, error=math.dist(expected, actual))
        )

    def plane(axis, value):
        check(
            "XYZ"[axis] + "面", [value], [[p[axis + 3]] for p in planes if abs(p[axis]) > 0.99999999]
        )

    def hole(label, x, y, r):
        check(label, [x, y, r], [[p[0], p[1], p[6]] for p in cylinders if abs(p[5]) > 0.99999999])

    if number in ("20-caps", "21-caps"):
        hand = 1 if number.startswith("20") else -1

        def x_at(x):
            return x if hand == 1 else -1.6 - x

        ring = values["B1_Ring_R_Out"]
        hole("定位环外壁", x_at(-18), 0, ring)
        hole("定位环内壁", x_at(-18), 0, ring - 2)
        for sign in (-1, 1):
            plane(0, x_at(sign * values["B2_Web_T"] / 2))
        for sign in [-1, 1]:
            y = sign * values["Boss_Front_Y"]
            hole("柱座", x_at(0), y, 5)
            hole("通孔", x_at(0), y, values["R_M3_Clear"])
            hole("沉孔", x_at(0), y, values["R_M3_Cbore"])
    elif number == "01":
        from cover import posts

        for side in (-1, 1):
            for x, y in posts:
                hole("前盲孔", side * x, y, values["前柱盲孔直径"] / 2)
                hole("后通孔", side * x, y, 1.7)
            plane(0, side * values["中心筋厚"] / 2)
            plane(0, side * values["隔板净宽"] / 2)
        cross = [[p[1], p[2], p[6]] for p in cylinders if abs(p[3]) > 0.99999999]
        check("肩口", [689, -30, values["肩口直径"] / 2], cross)
        for z in (-5, -75):
            check("拱内壁", [686.9534337344, z, 40 - values["壳厚"]], cross)
    else:
        if number == "06":
            from flange import cx, cy, theta, shoulder_radius

            pitch = values["轴向孔距圆"] / 2
            angles = [theta + math.radians(v) for v in (90, 210, 330)]
            r = values["定位口半径"]
            h = values["平边高"]
            hole("定位口", cx, cy, r)
            hole("台肩", cx, cy, shoulder_radius)
            corner = r - math.sqrt(r * r - h * h)
            for side in (-1, 1):
                u, v = side * (r - corner), h - corner
                hole(
                    "平边过渡",
                    cx + u * math.cos(theta) - v * math.sin(theta),
                    cy + u * math.sin(theta) + v * math.cos(theta),
                    corner,
                )
            for z in (0, 2, 3.5, values["总厚"]):
                plane(2, z)
            check(
                "侧钻高度及半径",
                [(values["总厚"] + 2) / 2, 1.25],
                [[p[2], p[6]] for p in cylinders if abs(p[5]) < 1e-7],
            )
        else:
            cx, cy = 0, values["臂长"]
            pitch = values["分布圆直径"] / 2
            angles = [math.radians(v) for v in range(30, 360, 60)]
            hole("中心孔", cx, cy, 7.5)
            hole("铰端通孔", 0, 0, 1.65)
            for z in (0, 0.8, values["沉深"], values["板厚"], values["板厚"] + 2):
                plane(2, z)
        for angle in angles:
            x, y = cx + pitch * math.cos(angle), cy + pitch * math.sin(angle)
            hole("安装通孔", x, y, values["通孔直径"] / 2)
            hole("沉座", x, y, 3.25)
    return checks


def jobs(plan):
    for key, (v, step) in plan["changes"].items():
        for sign in (1, -1):
            yield {key: round(v + sign * step, 8)}
    yield plan["interaction"]
    yield plan["edge"]


def run(sw, number, directory):
    original = directory / f"OpenArm-{number}.SLDPRT"
    assert sha(original) == read(directory / "audit.json")["model"]
    trial = directory / "trial.SLDPRT"
    assert not trial.exists()
    shutil.copyfile(original, trial)
    plan = read(plan_file(number))[number]
    nominal = {key: pair[0] for key, pair in plan["changes"].items()}
    results = dict(model=sha(original), plan=sha(plan_file(number)), tests=[])

    def bodies(doc):
        return sorted(status(doc)["bodies"], key=lambda b: b["center_mm"][2])

    with opened(sw, trial, False) as (doc, error, warning):
        assert not error
        manager = call(doc.GetEquationMgr)
        ole = manager._oleobj_
        field = ole.GetIDsOfNames("Equation")
        rows = [
            ole.Invoke(field, 0, pythoncom.DISPATCH_PROPERTYGET, True, i)
            for i in range(call(manager.GetCount))
        ]
        indices = {text.split('"')[1]: i for i, text in enumerate(rows)}

        def change(inputs, restore=False):
            for key, value in inputs.items():
                i = indices[key]
                text = rows[i] if restore else f'"{key}" = {value}mm'
                ole.Invoke(field, 0, pythoncom.DISPATCH_PROPERTYPUT, False, i, text)
            call(manager.EvaluateAll)
            return bodies(doc)

        base = bodies(doc)
        results["baseline"] = base
        results["nominal_checks"] = measure(doc, number, nominal)
        assert max(p["error"] for p in results["nominal_checks"]) < 1e-5, [
            x for x in results["nominal_checks"] if x["error"] >= 1e-5
        ]
        for inputs in jobs(plan):
            row = dict(inputs=inputs)
            results["tests"].append(row)
            try:
                current = change(inputs)
                row["bodies"] = current
                assert [b["faces"] for b in current] == [b["faces"] for b in base], "topology"
                row["checks"] = measure(doc, number, nominal | inputs)
                assert max(p["error"] for p in row["checks"]) < 1e-5, "analytic face mismatch"
            except Exception as exc:
                row["issue"] = repr(exc)
            restored = change(inputs, True)
            assert [b["faces"] for b in restored] == [b["faces"] for b in base]
            row["restoration_delta_mm3"] = [
                b["volume_mm3"] - a["volume_mm3"] for a, b in zip(base, restored)
            ]
            dump(directory / "edits.json", results)
            print(number, inputs, row.get("issue", "OK"), row["restoration_delta_mm3"], flush=True)
        assert doc.SaveAs3(str(trial), 0, 2) == 0
    with opened(sw, trial) as (doc, error, warning):
        assert not error
        data = inspect(sw, doc, number)
        data.update(error=error, warning=warning, checks=measure(doc, number, nominal))
        assert max(p["error"] for p in data["checks"]) < 1e-5
        export_step(doc, directory / "restored.step")
        data.update(step=sha(directory / "restored.step"), model=sha(trial))
        dump(directory / "restored-audit.json", data)
    assert not any("issue" in r for r in results["tests"])


if __name__ == "__main__":
    pid, root, *numbers = sys.argv[1:]
    with session(pid) as sw:
        for n in numbers:
            run(sw, n, Path(root).resolve() / n)
