"""Build a new part in a dedicated, empty SOLIDWORKS instance."""
import sys
from pathlib import Path
from native import call, session, sk, status, opened, audit, enum, sha, dump, BASE


def plan_file(number):
    return BASE / ("caps-plan.json" if number.endswith("-caps") else "plan.json")


def inspect(sw, doc, number):
    info = status(doc)
    library = Path(call(sw.GetExecutablePath)) / "swconst.tlb"
    data = audit(doc, enum(library, "swConstraintType_e"))
    assert data["body_check"] == [1] * {
        "01": 2,
        "20-caps": 2,
        "21-caps": 2,
    }.get(number, 1)
    assert all(
        s["state"] == 3 and not any(s[k] for k in ("broken", "dangling", "overdefined"))
        for s in data["sketches"]
    )
    assert not any(f["type"] in ("MoveCopyBody", "CombineBodies") for f in info["features"])
    return dict(
        **info,
        **data,
        revision=call(sw.RevisionNumber),
        configuration=doc.ConfigurationManager.ActiveConfiguration.Name,
    )


def build(sw, number, output):
    if number == "01":
        import cover as design
    elif number in ("20-caps", "21-caps"):
        import caps as design
    elif number == "06":
        import flange as design
    elif number == "07":
        import rocker as design
    else:
        raise ValueError(number)
    output.mkdir(parents=True, exist_ok=False)
    path = output / f"OpenArm-{number}.SLDPRT"
    doc = sk.new_part_doc(sw)
    try:
        if number.endswith("-caps"):
            design.build(doc, output, mirrored=number.startswith("21"))
        else:
            design.build(doc, output)
        status(doc)
        doc.ShowNamedView2("", 7)
        call(doc.ViewZoomtofit2)
        assert doc.SaveAs3(str(path), 0, 2) == 0
    finally:
        sw.CloseDoc(call(doc.GetTitle))
    reopen(sw, number, output)


def export_step(doc, step):
    assert doc.SaveAs3(str(step), 0, 2) == 0
    anonymize(step)


def anonymize(step):
    import re

    header, body = step.read_bytes().split(b"ENDSEC;", 1)
    header, n = re.subn(
        rb"(FILE_NAME\s*\(\s*'[^']*'\s*,\s*'[^']*'\s*,\s*\(\s*)'[^']*'",
        rb"\1'OpenArm reconstruction'",
        header,
    )
    assert n == 1
    step.write_bytes(header + b"ENDSEC;" + body)


def reopen(sw, number, output):
    path = output / f"OpenArm-{number}.SLDPRT"
    step = output / "reopened.step"
    with opened(sw, path) as (doc, error, warning):
        assert not error
        data = inspect(sw, doc, number)
        export_step(doc, step)
        data.update(
            error=error,
            warning=warning,
            model=sha(path),
            step=sha(step),
            plan=sha(plan_file(number)),
        )
        dump(output / "audit.json", data)
        print(data["relations"], data["bodies"])


if __name__ == "__main__":
    pid, number, out = sys.argv[1:]
    with session(pid) as sw:
        build(sw, number, Path(out).resolve())
