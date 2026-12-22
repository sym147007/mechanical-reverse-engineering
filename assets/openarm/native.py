from pathlib import Path
import hashlib, json, types
from collections import Counter
from contextlib import contextmanager
import pythoncom
from win32com.client import Dispatch, VARIANT
import sketches as sk

apply_fillet_all_edges = sk.apply_fillet_all_edges

BASE = Path(__file__).resolve().parent
if not __debug__:
    raise RuntimeError("Use Python without -O. Model checks are mandatory.")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False), "utf8")
    tmp.replace(path)


def read(path):
    return json.loads(path.read_text("utf8"))


def call(value):
    return value() if isinstance(value, types.MethodType) else value


def connect(pid):
    context = pythoncom.CreateBindCtx(0)
    rot = pythoncom.GetRunningObjectTable()
    for moniker in rot:
        if moniker.GetDisplayName(context, None) == f"SolidWorks_PID_{pid}":
            sw = Dispatch(rot.GetObject(moniker).QueryInterface(pythoncom.IID_IDispatch))
            assert call(sw.GetProcessID) == int(pid)
            return sw
    raise RuntimeError("指定 SolidWorks 实例不可用")


def int_ref():
    return VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)


@contextmanager
def opened(sw, path, readonly=True):
    if call(sw.GetDocumentCount):
        raise RuntimeError("审查会话中已有打开文档")
    error, warning = int_ref(), int_ref()
    doc = sw.OpenDoc6(str(path), 1, 3 if readonly else 1, "", error, warning)
    if doc is None:
        raise RuntimeError((str(path), error.value, warning.value))
    try:
        assert call(doc.GetPathName).casefold() == str(path).casefold()
        yield doc, error.value, warning.value
    finally:
        sw.CloseDoc(call(doc.GetTitle))


def scan(doc):
    features = []
    feat = call(doc.FirstFeature)
    while feat is not None:
        kind = call(feat.GetTypeName2)
        info = {"type": kind, "name": feat.Name}
        if kind in ("ProfileFeature", "3DProfileFeature"):
            sketch = call(feat.GetSpecificFeature2)
            info["constraint"] = call(sketch.GetConstrainedStatus)
            info["segments"] = len(call(sketch.GetSketchSegments) or ())
        if kind not in ("HistoryFolder", "CommentsFolder"):
            flag = VARIANT(pythoncom.VT_BYREF | pythoncom.VT_BOOL, False)
            try:
                info["error"] = feat.GetErrorCode2(flag)
                info["warning"] = bool(flag.value)
            except pythoncom.com_error:
                info["error"] = None
        features.append(info)
        feat = call(feat.GetNextFeature)
    bodies = []
    for body in doc.GetBodies2(0, False) or ():
        mass = body.GetMassProperties(1.0)
        bodies.append(
            {
                "name": body.Name,
                "volume_mm3": mass[3] * 1e9,
                "area_mm2": mass[4] * 1e6,
                "center_mm": [x * 1000 for x in mass[:3]],
                "faces": call(body.GetFaceCount),
            }
        )
    return {"features": features, "bodies": bodies}


@contextmanager
def session(pid):
    sw = connect(pid)
    assert call(sw.GetDocumentCount) == 0
    prefs = {
        9: False,
        10: False,
        100: False,
        101: True,
        249: False,
        691: False,
        690: False,
        290: False,
        291: False,
        769: True,
    }
    original = {k: sw.GetUserPreferenceToggle(k) for k in prefs}
    sw.CommandInProgress = True
    try:
        for key, value in prefs.items():
            sw.SetUserPreferenceToggle(key, value)
        yield sw
    finally:
        for key, value in original.items():
            sw.SetUserPreferenceToggle(key, value)
        sw.CommandInProgress = False


def named(doc, feature, name):
    if feature is None:
        raise RuntimeError(name)
    feature.Name = name
    print(name, feature.Name, sk.check_all_sketches_fd(doc), flush=True)


def audit(doc, types):
    feature = call(doc.FirstFeature)
    sketches = []
    combined = Counter()
    while feature is not None:
        if call(feature.GetTypeName2) in ("ProfileFeature", "3DProfileFeature"):
            sketch = call(feature.GetSpecificFeature2)
            manager = call(sketch.RelationManager)
            counts = Counter(types[call(r.GetRelationType)] for r in manager.GetRelations(0) or ())
            combined.update(counts)
            dims = {}
            display = call(feature.GetFirstDisplayDimension)
            while display is not None:
                d = display.GetDimension2(0)
                if d.FullName.split("@")[1] == feature.Name:
                    dims[d.Name] = dict(driven_state=d.DrivenState, value_si=d.SystemValue)
                display = feature.GetNextDisplayDimension(display)
            sketches.append(
                dict(
                    name=feature.Name,
                    state=call(sketch.GetConstrainedStatus),
                    relations=counts,
                    dimensions=dims,
                    dangling=len(manager.GetRelations(1) or ()),
                    overdefined=len(manager.GetRelations(2) or ()),
                    broken=len(manager.GetRelations(6) or ()),
                )
            )
        feature = call(feature.GetNextFeature)
    return dict(
        sketches=sketches,
        relations=combined,
        body_check=[call(b.Check) for b in doc.GetBodies2(0, False)],
        equations=call(call(doc.GetEquationMgr).GetCount),
    )


def enum(path, name):
    lib = pythoncom.LoadTypeLib(str(path))
    info = next(
        lib.GetTypeInfo(i)
        for i in range(lib.GetTypeInfoCount())
        if lib.GetDocumentation(i)[0] == name
    )
    values = {}
    for k in range(info.GetTypeAttr().cVars):
        entry = info.GetVarDesc(k)
        values[entry.value] = info.GetDocumentation(entry.memid)[0]
    return values


def status(doc):
    doc.ForceRebuild3(False)
    info = scan(doc)
    faults = [
        f
        for f in info["features"]
        if f.get("error")
        or f.get("warning")
        or f.get("constraint", 3) != 3
        or "import" in f["type"].lower()
    ]
    if faults:
        raise RuntimeError(faults)
    return info


def rename(doc, name):
    feature = doc.FeatureByPositionReverse(0)
    feature.Name = name
    assert feature.Name == name
    return name
