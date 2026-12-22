"""Native end-effector caps B1 and B2. All offsets and dimensions are in mm."""
import math
import pythoncom
from win32com.client import VARIANT
from native import sk, call, dump

NULL_DISP = sk.NULL_DISP
MM = 0.001
GLOBALS = {
    "Wall": 2.0,
    "Gear_Pitch_Half": 18.0,
    "R_Stadium_Out": 25.5,
    "R_Motor_Out": 28.5,
    "Z_Front_Cap": -69.0,
    "Z_Split_Front": -57.5,
    "Z_Rear_Max": 8.0,
    "Boss_Front_Y": 17.75,
    "R_M3_Clear": 1.6,
    "R_M3_Cbore": 3.0,
    "B1_Ring_R_Out": 14.75,
    "B1_Slot_W": 25.0,
    "B1_Ear_Tip_V": 30.667728,
    "B2_Boss_R": 5.0,
    "B2_Web_T": 1.6,
    "B2_Notch_X": 10.0,
}


def make_sd(doc, mark=0):
    sm = call(doc.SelectionManager)
    sd = call(sm.CreateSelectData)
    sd.Mark = mark
    return sd


def select_plane(doc, name):
    doc.ClearSelection2(True)
    ok = doc.Extension.SelectByID2(name, "PLANE", 0, 0, 0, False, 0, NULL_DISP, 0)
    assert ok, f"Failed to select plane {name}"


def make_offset_plane(doc, base_names, dist_mm, name):
    """Create a named RefPlane offset from one of base_names by signed dist_mm."""
    doc.ClearSelection2(True)
    ok = False
    for bn in base_names:
        if doc.Extension.SelectByID2(bn, "PLANE", 0, 0, 0, False, 0, NULL_DISP, 0):
            ok = True
            break
    assert ok, f"Base plane not found among {base_names}"
    const1 = 8 | (256 if dist_mm < 0 else 0)
    ft = doc.FeatureManager.InsertRefPlane(const1, abs(dist_mm) * MM, 0, 0, 0, 0)
    assert ft is not None, f"InsertRefPlane failed for {name}"
    ft.Name = name
    doc.ClearSelection2(True)
    return ft


def get_origin_xy_axes(doc):
    """Add horizontal/vertical infinite construction axes through sketch origin (fully constrained!)."""
    return sk._add_datum_axes(doc, sk.get_origin_name(doc))


def add_rel(doc, kind, *objs):
    doc.ClearSelection2(True)
    for i, o in enumerate(objs):
        assert o.Select4(i > 0, NULL_DISP), f"Select4 failed for {kind} idx={i}"
    doc.SketchAddConstraints(kind)
    doc.ClearSelection2(True)


def add_dim(
    doc,
    objs,
    tx_mm,
    ty_mm,
    expected_mm=None,
    is_angle_deg=None,
    eq_map=None,
    sk_name=None,
    expr=None,
):
    doc.ClearSelection2(True)
    for i, o in enumerate(objs):
        assert o.Select4(i > 0, NULL_DISP), f"Select4 failed for dim idx={i}"
    disp = doc.AddDimension2(tx_mm * MM, ty_mm * MM, 0.0)
    assert disp is not None, f"AddDimension2 failed at ({tx_mm},{ty_mm})"
    dim = disp.GetDimension2(0)
    if expected_mm is not None and is_angle_deg is None:
        val = dim.SystemValue * 1000.0
        assert (
            abs(val - expected_mm) < 2.0
        ), f"Dim {dim.Name}@{sk_name} got {val:.6f} expected {expected_mm:.6f}"
        if abs(val - expected_mm) > 1e-6:
            dim.SystemValue = expected_mm * MM
    if is_angle_deg is not None:
        val = math.degrees(dim.SystemValue)
        target_ang = (
            is_angle_deg
            if abs(val - is_angle_deg) <= abs(val - (180.0 - is_angle_deg))
            else (180.0 - is_angle_deg)
        )
        assert (
            abs(val - target_ang) < 2.0
        ), f"Ang {dim.Name}@{sk_name} got {val:.4f} expected {is_angle_deg:.4f}"
        if abs(val - target_ang) > 1e-5:
            dim.SystemValue = math.radians(target_ang)
    if expr is not None and eq_map is not None and sk_name is not None:
        if (
            is_angle_deg is not None
            and abs(target_ang - (180.0 - is_angle_deg)) < 1e-3
            and abs(is_angle_deg - 90.0) > 1e-3
        ):
            eq_map[f"{dim.Name}@{sk_name}"] = f"180 - ({expr})"
        else:
            eq_map[f"{dim.Name}@{sk_name}"] = expr
    doc.ClearSelection2(True)
    return dim


def get_body_by_name(doc, name):
    for b in call(doc.GetBodies2(0, False)) or ():
        if call(b.Name) == name:
            return b
    raise KeyError(
        f"Body {name} not found; have {[call(b.Name) for b in (call(doc.GetBodies2(0, False)) or ())]}"
    )


def select_body_faces(doc, body_name, pred, mark=0, append=False):
    if not append:
        doc.ClearSelection2(True)
    sd = make_sd(doc, mark)
    b = get_body_by_name(doc, body_name)
    cnt = 0
    for fa in call(b.GetFaces) or ():
        if pred(fa):
            assert fa.Select4(append or cnt > 0, sd)
            cnt += 1
    return cnt


def select_body_edges(doc, body_name, pred, mark=0, append=False):
    if not append:
        doc.ClearSelection2(True)
    sd = make_sd(doc, mark)
    b = get_body_by_name(doc, body_name)
    cnt = 0
    for ed in call(b.GetEdges) or ():
        if pred(ed):
            assert ed.Select4(append or cnt > 0, sd)
            cnt += 1
    return cnt


def extrude_boss(
    doc,
    depth_mm,
    name,
    flip=False,
    merge=True,
    target_body=None,
    depth2_mm=0.0,
    d1_type=0,
    d2_type=0,
):
    """Native FeatureExtrusion2 with optional body scope (no MoveCopyBody!). Returns created/updated body name."""
    before = set(body_names(doc))
    if target_body is not None and merge:
        doc.ClearSelection2(True)
        last_sk = sk.select_last_sketch(doc)
        assert last_sk.Select2(False, 0)
        sd = make_sd(doc, 8)
        b = get_body_by_name(doc, target_body)
        assert b.Select2(True, sd)
    else:
        sk.select_last_sketch(doc)
    ft = doc.FeatureManager.FeatureExtrusion2(
        depth2_mm == 0.0,
        False,
        flip,
        d1_type,
        d2_type,
        depth_mm * MM,
        depth2_mm * MM,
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
        merge,
        False,
        True,
        0,
        0.0,
        False,
    )
    assert ft is not None, f"Extrude boss failed: {name}"
    ft.Name = name
    doc.ClearSelection2(True)
    after = body_names(doc)
    if name in after:
        return name
    diff = [x for x in after if x not in before]
    return diff[0] if diff else target_body


def body_names(doc):
    return [call(b.Name) for b in (call(doc.GetBodies2(0, False)) or ())]


def extrude_boss_scoped(doc, depth_mm, name, target_body, flip=False, depth2_mm=0.0):
    before = set(body_names(doc))
    doc.ClearSelection2(True)
    last_sk = sk.select_last_sketch(doc)
    assert last_sk.Select2(False, 0)
    sd = make_sd(doc, 8)
    assert get_body_by_name(doc, target_body).Select2(True, sd)
    ft = doc.FeatureManager.FeatureExtrusion2(
        depth2_mm == 0.0,
        False,
        flip,
        0,
        0,
        depth_mm * MM,
        depth2_mm * MM,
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
        False,
        0,
        0.0,
        False,
    )
    assert ft is not None, f"Scoped extrude boss failed: {name}"
    ft.Name = name
    doc.ClearSelection2(True)
    after = body_names(doc)
    return (
        name
        if name in after
        else (target_body if target_body in after else [x for x in after if x not in before][0])
    )


def extrude_cut_scoped(
    doc, depth_mm, name, target_body, flip=False, flip_side_to_cut=False, d1_type=0
):
    before = set(body_names(doc))
    doc.ClearSelection2(True)
    last_sk = sk.select_last_sketch(doc)
    assert last_sk.Select2(False, 0)
    sd = make_sd(doc, 8)
    assert get_body_by_name(doc, target_body).Select2(True, sd)
    ft = doc.FeatureManager.FeatureCut4(
        True,
        flip_side_to_cut,
        flip,
        d1_type,
        0,
        depth_mm * MM,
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
        False,
        True,
        False,
        True,
        True,
        False,
        0,
        0.0,
        False,
        False,
    )
    assert ft is not None, f"Scoped extrude cut failed: {name}"
    ft.Name = name
    doc.ClearSelection2(True)
    after = body_names(doc)
    return (
        name
        if name in after
        else (target_body if target_body in after else [x for x in after if x not in before][0])
    )


def apply_fillet(doc, radius_mm, name, opts=195):
    before = set(body_names(doc))
    radii = VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, [0.0])
    ft = doc.FeatureManager.FeatureFillet3(
        opts, radius_mm * MM, 0.0, 0, 0, 0, 0, radii, radii, radii, radii, radii, radii, radii
    )
    assert ft is not None, f"Fillet failed: {name} (R={radius_mm})"
    ft.Name = name
    doc.ClearSelection2(True)
    after = body_names(doc)
    return name if name in after else [x for x in after if x not in before][0]


def finish_sketch(doc, name):
    doc.ClearSelection2(True)
    sk_obj = call(doc.SketchManager.ActiveSketch)
    st = call(sk_obj.GetConstrainedStatus)
    if st != 3:
        segs = call(sk_obj.GetSketchSegments) or ()
        blues = []
        for idx, sg in enumerate(segs):
            if call(sg.Color) == 16711680:
                blues.append((idx, call(sg.GetType), call(sg.ConstructionGeometry)))
        print(f"  [SK DIAG] {name}: state={st} blue_segs={blues}", flush=True)
    doc.SketchManager.InsertSketch(True)
    ft = sk.select_last_sketch(doc)
    ft.Name = name
    assert st == 3, f"Sketch {name} NOT fully defined (state={st})!"
    return ft


def is_plane_face(fa, axis_idx, coord_mm, tol=0.05):
    s = call(fa.GetSurface)
    if not s or not call(s.IsPlane):
        return False
    pp = call(s.PlaneParams)
    return abs(abs(pp[axis_idx]) - 1.0) < 1e-3 and abs(pp[3 + axis_idx] * 1000.0 - coord_mm) < tol


def is_circle_edge(ed, axis_idx, coord_mm, r_mm=None, tol=0.05):
    crv = call(ed.GetCurve)
    if not crv or not call(crv.IsCircle):
        return False
    cp = call(crv.CircleParams)
    if abs(abs(cp[3 + axis_idx]) - 1.0) > 1e-2:
        return False
    if abs(cp[axis_idx] * 1000.0 - coord_mm) > tol:
        return False
    if r_mm is not None and abs(cp[6] * 1000.0 - r_mm) > tol:
        return False
    return True


def build_b1(doc, eq_map):
    select_plane(doc, "前视基准面")
    doc.SketchManager.InsertSketch(True)
    h_ax, v_ax = get_origin_xy_axes(doc)
    c1 = doc.SketchManager.CreateCircleByRadius(-18.0 * MM, 0.0, 0.0, 28.5 * MM)
    cp = call(c1.GetCenterPoint2)
    add_rel(doc, "sgCOINCIDENT", cp, h_ax)
    add_dim(
        doc,
        [cp, v_ax],
        -9.0,
        10.0,
        18.0,
        eq_map=eq_map,
        sk_name="B1_母体草图",
        expr='"Gear_Pitch_Half"',
    )
    add_dim(
        doc, [c1], -46.0, 25.0, 57.0, eq_map=eq_map, sk_name="B1_母体草图", expr='2 * "R_Motor_Out"'
    )
    finish_sketch(doc, "B1_母体草图")
    b1_name = extrude_boss(doc, 8.0, "B1_电机端盖母体", flip=False, merge=False)
    eq_map["D1@B1_电机端盖母体"] = '"Z_Rear_Max"'

    cnt = select_body_edges(doc, b1_name, lambda e: is_circle_edge(e, 2, 8.0, 28.5))
    assert cnt == 1, f"B1 top rim edges={cnt}"
    b1_name = apply_fillet(doc, 1.0, "B1_顶缘倒圆R1")

    before_sh = set(body_names(doc))
    cnt = select_body_faces(doc, b1_name, lambda f: is_plane_face(f, 2, 0.0), mark=1)
    assert cnt == 1
    doc.InsertFeatureShell(2.0 * MM, False)
    ft_sh = call(doc.Extension.GetLastFeatureAdded)
    ft_sh.Name = "B1_内腔抽壳"
    eq_map["D1@B1_内腔抽壳"] = '"Wall"'
    doc.ClearSelection2(True)
    after_sh = body_names(doc)
    b1_name = "B1_内腔抽壳" if "B1_内腔抽壳" in after_sh else [x for x in after_sh if x not in before_sh][0]

    cnt = select_body_edges(
        doc, b1_name, lambda e: is_circle_edge(e, 2, 0.0, 28.5) or is_circle_edge(e, 2, 0.0, 26.5)
    )
    assert cnt == 2, f"Expected 2 full circles on B1 Z=0, got {cnt}"
    b1_name = apply_fillet(doc, 0.3, "B1_底口导向倒圆R0_3")

    select_plane(doc, "前视基准面")
    doc.SketchManager.InsertSketch(True)
    h_ax, v_ax = get_origin_xy_axes(doc)
    co = doc.SketchManager.CreateCircleByRadius(-18.0 * MM, 0.0, 0.0, 14.75 * MM)
    ci = doc.SketchManager.CreateCircleByRadius(-18.0 * MM, 0.0, 0.0, 12.75 * MM)
    cpo = call(co.GetCenterPoint2)
    add_rel(doc, "sgCOINCIDENT", cpo, h_ax)
    add_rel(doc, "sgCONCENTRIC", co, ci)
    add_dim(
        doc,
        [cpo, v_ax],
        -9.0,
        8.0,
        18.0,
        eq_map=eq_map,
        sk_name="B1_加强环草图",
        expr='"Gear_Pitch_Half"',
    )
    add_dim(
        doc, [co], -35.0, 14.0, 29.5, eq_map=eq_map, sk_name="B1_加强环草图", expr='2 * "B1_Ring_R_Out"'
    )
    add_dim(
        doc,
        [ci],
        -33.0,
        -14.0,
        25.5,
        eq_map=eq_map,
        sk_name="B1_加强环草图",
        expr='2 * ("B1_Ring_R_Out" - "Wall")',
    )
    finish_sketch(doc, "B1_加强环草图")
    b1_name = extrude_boss_scoped(doc, 6.0, "B1_中心定位加强环", b1_name, flip=False)
    eq_map["D1@B1_中心定位加强环"] = '"Z_Rear_Max" - "Wall"'

    s2 = math.sqrt(0.5)
    # Local axes follow the 45 degree cable exit. The ear roots overlap the wall at its mid-radius.
    def uv2xy(u, v):
        return (-18.0 + (u + v) * s2, (u - v) * s2)

    select_plane(doc, "前视基准面")
    doc.SketchManager.InsertSketch(True)
    h_ax, v_ax = get_origin_xy_axes(doc)
    p_c0 = (-18.0, 0.0)
    p_c1 = uv2xy(0.0, 35.0)
    cl = doc.SketchManager.CreateCenterLine(
        p_c0[0] * MM, p_c0[1] * MM, 0.0, p_c1[0] * MM, p_c1[1] * MM, 0.0
    )
    cl_p0 = call(cl.GetStartPoint2)
    add_rel(doc, "sgCOINCIDENT", cl_p0, h_ax)
    add_dim(
        doc,
        [cl_p0, v_ax],
        -9.0,
        8.0,
        18.0,
        eq_map=eq_map,
        sk_name="B1_45度双耳草图",
        expr='"Gear_Pitch_Half"',
    )
    add_dim(doc, [cl, h_ax], 2.0, -4.0, 45.0, is_angle_deg=45.0)
    add_dim(doc, [cl], -6.0, -16.0, 35.0)

    v_tip = 30.667728
    r_in = 27.5
    v_in12 = math.sqrt(r_in**2 - 12.5**2)
    v_in14 = math.sqrt(r_in**2 - 14.5**2)
    ear_segs = {}
    doc.SketchManager.AddToDB = True
    try:
        for side, ua, ub in (("R", 12.5, 14.5), ("L", -12.5, -14.5)):
            pa_in = uv2xy(ua, v_in12)
            pb_in = uv2xy(ub, v_in14)
            pa_tip = uv2xy(ua, v_tip)
            pb_tip = uv2xy(ub, v_tip)
            pm_in = uv2xy(0.5 * (ua + ub), math.sqrt(r_in**2 - (0.5 * (ua + ub)) ** 2))
            la = doc.SketchManager.CreateLine(
                pa_in[0] * MM, pa_in[1] * MM, 0, pa_tip[0] * MM, pa_tip[1] * MM, 0
            )
            lt = doc.SketchManager.CreateLine(
                pa_tip[0] * MM, pa_tip[1] * MM, 0, pb_tip[0] * MM, pb_tip[1] * MM, 0
            )
            lb = doc.SketchManager.CreateLine(
                pb_tip[0] * MM, pb_tip[1] * MM, 0, pb_in[0] * MM, pb_in[1] * MM, 0
            )
            ar = doc.SketchManager.Create3PointArc(
                pb_in[0] * MM,
                pb_in[1] * MM,
                0,
                pa_in[0] * MM,
                pa_in[1] * MM,
                0,
                pm_in[0] * MM,
                pm_in[1] * MM,
                0,
            )
            ear_segs[side] = (la, lt, lb, ar)
    finally:
        doc.SketchManager.AddToDB = False

    for side in ("R", "L"):
        la, lt, lb, ar = ear_segs[side]
        add_rel(doc, "sgCOINCIDENT", call(la.GetEndPoint2), call(lt.GetStartPoint2))
        add_rel(doc, "sgCOINCIDENT", call(lt.GetEndPoint2), call(lb.GetStartPoint2))
        a_pts = [call(ar.GetStartPoint2), call(ar.GetEndPoint2)]
        pb_pt = call(lb.GetEndPoint2)
        pa_pt = call(la.GetStartPoint2)
        a_pts.sort(key=lambda p: math.hypot(p.X - pb_pt.X, p.Y - pb_pt.Y))
        add_rel(doc, "sgCOINCIDENT", a_pts[0], pb_pt)
        add_rel(doc, "sgCOINCIDENT", a_pts[1], pa_pt)
        add_rel(doc, "sgPARALLEL", la, cl)
        add_rel(doc, "sgPARALLEL", lb, cl)
        add_rel(doc, "sgPERPENDICULAR", lt, cl)
    laR, ltR, lbR, arR = ear_segs["R"]
    laL, ltL, lbL, arL = ear_segs["L"]
    add_rel(doc, "sgCOINCIDENT", call(arR.GetCenterPoint2), cl_p0)
    add_rel(doc, "sgCORADIAL", arR, arL)
    add_rel(doc, "sgCOLINEAR", ltR, ltL)
    add_rel(doc, "sgSYMMETRIC", call(laR.GetEndPoint2), call(laL.GetEndPoint2), cl)
    add_rel(doc, "sgSYMMETRIC", call(lbR.GetStartPoint2), call(lbL.GetStartPoint2), cl)
    add_dim(
        doc, [laR, laL], 3.0, -21.0, 25.0, eq_map=eq_map, sk_name="B1_45度双耳草图", expr='"B1_Slot_W"'
    )
    add_dim(doc, [laR, lbR], 15.0, -9.0, 2.0, eq_map=eq_map, sk_name="B1_45度双耳草图", expr='"Wall"')
    add_dim(
        doc,
        [cl_p0, ltR],
        14.0,
        -20.0,
        v_tip,
        eq_map=eq_map,
        sk_name="B1_45度双耳草图",
        expr='"B1_Ear_Tip_V"',
    )
    add_dim(
        doc,
        [arR],
        -5.0,
        -18.0,
        27.5,
        eq_map=eq_map,
        sk_name="B1_45度双耳草图",
        expr='"R_Motor_Out" - "Wall" / 2',
    )
    finish_sketch(doc, "B1_45度双耳草图")
    b1_name = extrude_boss_scoped(doc, 6.0, "B1_45度双耳板", b1_name, flip=False)
    eq_map["D1@B1_45度双耳板"] = '"Z_Rear_Max" - "Wall"'

    select_plane(doc, "前视基准面")
    doc.SketchManager.InsertSketch(True)
    h_ax, v_ax = get_origin_xy_axes(doc)
    p_c0 = (-18.0, 0.0)
    p_c1 = uv2xy(0.0, 35.0)
    cl = doc.SketchManager.CreateCenterLine(
        p_c0[0] * MM, p_c0[1] * MM, 0.0, p_c1[0] * MM, p_c1[1] * MM, 0.0
    )
    cl_p0 = call(cl.GetStartPoint2)
    add_rel(doc, "sgCOINCIDENT", cl_p0, h_ax)
    add_dim(
        doc,
        [cl_p0, v_ax],
        -9.0,
        8.0,
        18.0,
        eq_map=eq_map,
        sk_name="B1_45度缺口草图",
        expr='"Gear_Pitch_Half"',
    )
    add_dim(doc, [cl, h_ax], 2.0, -4.0, 45.0, is_angle_deg=45.0)
    add_dim(doc, [cl], -6.0, -16.0, 35.0)
    p1, p2, p3, p4 = uv2xy(-12.5, 20.0), uv2xy(12.5, 20.0), uv2xy(12.5, 32.0), uv2xy(-12.5, 32.0)
    doc.SketchManager.AddToDB = True
    try:
        l1 = doc.SketchManager.CreateLine(p1[0] * MM, p1[1] * MM, 0, p2[0] * MM, p2[1] * MM, 0)
        l2 = doc.SketchManager.CreateLine(p2[0] * MM, p2[1] * MM, 0, p3[0] * MM, p3[1] * MM, 0)
        l3 = doc.SketchManager.CreateLine(p3[0] * MM, p3[1] * MM, 0, p4[0] * MM, p4[1] * MM, 0)
        l4 = doc.SketchManager.CreateLine(p4[0] * MM, p4[1] * MM, 0, p1[0] * MM, p1[1] * MM, 0)
    finally:
        doc.SketchManager.AddToDB = False
    for a, b in ((l1, l2), (l2, l3), (l3, l4), (l4, l1)):
        add_rel(doc, "sgCOINCIDENT", call(a.GetEndPoint2), call(b.GetStartPoint2))
    add_rel(doc, "sgPARALLEL", l2, cl)
    add_rel(doc, "sgPARALLEL", l4, cl)
    add_rel(doc, "sgPERPENDICULAR", l1, cl)
    add_rel(doc, "sgPERPENDICULAR", l3, cl)
    add_rel(doc, "sgSYMMETRIC", call(l2.GetStartPoint2), call(l4.GetEndPoint2), cl)
    add_dim(
        doc, [l2, l4], 5.0, -25.0, 25.0, eq_map=eq_map, sk_name="B1_45度缺口草图", expr='"B1_Slot_W"'
    )
    add_dim(doc, [cl_p0, l1], -2.0, -14.0, 20.0)
    add_dim(doc, [cl_p0, l3], 12.0, -26.0, 32.0)
    finish_sketch(doc, "B1_45度缺口草图")
    b1_name = extrude_cut_scoped(doc, 6.0, "B1_45度出线缺口", b1_name, flip=True)
    eq_map["D1@B1_45度出线缺口"] = '"Z_Rear_Max" - "Wall"'

    def is_ear_root_edge(ed):
        crv = call(ed.GetCurve)
        if not crv or not call(crv.IsLine):
            return False
        sv, ev = call(ed.GetStartVertex), call(ed.GetEndVertex)
        if not sv or not ev:
            return False
        p0, p1 = [x * 1000 for x in call(sv.GetPoint)], [x * 1000 for x in call(ev.GetPoint)]
        if abs(p0[0] - p1[0]) > 0.05 or abs(p0[1] - p1[1]) > 0.05:
            return False
        if abs(abs(p0[2] - p1[2]) - 5.7) > 0.45:
            return False
        r = math.hypot(p0[0] + 18.0, p0[1])
        return abs(r - 28.5) < 0.25

    cnt = select_body_edges(doc, b1_name, is_ear_root_edge)
    assert cnt == 2, f"Expected 2 B1 ear root edges, got {cnt}"
    b1_name = apply_fillet(doc, 0.5, "B1_耳根倒圆R0_5")
    return b1_name


def build_b2(doc, eq_map):
    make_offset_plane(doc, ("前视基准面", "Front Plane"), -69.0, "前端基准面_Z-69")
    make_offset_plane(doc, ("前视基准面", "Front Plane"), -57.5, "前分壳面_Z-57_5")
    eq_map["D1@前端基准面_Z-69"] = 'abs("Z_Front_Cap")'
    eq_map["D1@前分壳面_Z-57_5"] = 'abs("Z_Split_Front")'

    select_plane(doc, "前端基准面_Z-69")
    doc.SketchManager.InsertSketch(True)
    h_ax, v_ax = get_origin_xy_axes(doc)
    doc.SketchManager.AddToDB = True
    try:
        l_top = doc.SketchManager.CreateLine(-18.0 * MM, 25.5 * MM, 0, 18.0 * MM, 25.5 * MM, 0)
        a_r = doc.SketchManager.Create3PointArc(
            18.0 * MM, 25.5 * MM, 0, 18.0 * MM, -25.5 * MM, 0, 43.5 * MM, 0.0, 0
        )
        l_bot = doc.SketchManager.CreateLine(18.0 * MM, -25.5 * MM, 0, -18.0 * MM, -25.5 * MM, 0)
        a_l = doc.SketchManager.Create3PointArc(
            -18.0 * MM, -25.5 * MM, 0, -18.0 * MM, 25.5 * MM, 0, -43.5 * MM, 0.0, 0
        )
    finally:
        doc.SketchManager.AddToDB = False
    for a, b in ((l_top, a_r), (a_r, l_bot), (l_bot, a_l), (a_l, l_top)):
        ap = [call(a.GetStartPoint2), call(a.GetEndPoint2)]
        bp = [call(b.GetStartPoint2), call(b.GetEndPoint2)]
        best = min(
            ((p, q) for p in ap for q in bp),
            key=lambda pq: math.hypot(pq[0].X - pq[1].X, pq[0].Y - pq[1].Y),
        )
        add_rel(doc, "sgCOINCIDENT", best[0], best[1])
        add_rel(doc, "sgTANGENT", a, b)
    add_rel(doc, "sgHORIZONTAL2D", l_top)
    add_rel(doc, "sgHORIZONTAL2D", l_bot)
    cr, cl_pt = call(a_r.GetCenterPoint2), call(a_l.GetCenterPoint2)
    add_rel(doc, "sgCOINCIDENT", cr, h_ax)
    add_rel(doc, "sgCOINCIDENT", cl_pt, h_ax)
    add_rel(doc, "sgSYMMETRIC", cr, cl_pt, v_ax)
    add_rel(doc, "sgSAMELENGTH", a_r, a_l)
    add_dim(
        doc,
        [cr, v_ax],
        9.0,
        10.0,
        18.0,
        eq_map=eq_map,
        sk_name="B2_跑道母体草图",
        expr='"Gear_Pitch_Half"',
    )
    add_dim(
        doc, [a_r], 46.0, 15.0, 25.5, eq_map=eq_map, sk_name="B2_跑道母体草图", expr='"R_Stadium_Out"'
    )
    finish_sketch(doc, "B2_跑道母体草图")
    b2_name = extrude_boss(doc, 11.5, "B2_前端跑道母体", flip=False, merge=False)
    eq_map["D1@B2_前端跑道母体"] = '"Z_Split_Front" - "Z_Front_Cap"'

    def is_z_edge(ed, z_mm):
        sv, ev = call(ed.GetStartVertex), call(ed.GetEndVertex)
        if sv and ev:
            p0, p1 = call(sv.GetPoint), call(ev.GetPoint)
            return abs(p0[2] * 1000 - z_mm) < 0.05 and abs(p1[2] * 1000 - z_mm) < 0.05
        return is_circle_edge(ed, 2, z_mm)

    cnt = select_body_edges(doc, b2_name, lambda e: is_z_edge(e, -69.0))
    assert cnt == 4, f"Expected 4 perimeter edges on B2 Z=-69, got {cnt}"
    b2_name = apply_fillet(doc, 1.5, "B2_前缘外倒圆R1_5")

    before_sh = set(body_names(doc))
    cnt = select_body_faces(doc, b2_name, lambda f: is_plane_face(f, 2, -57.5), mark=1)
    assert cnt == 1
    doc.InsertFeatureShell(2.0 * MM, False)
    ft_sh = call(doc.Extension.GetLastFeatureAdded)
    ft_sh.Name = "B2_内腔抽壳"
    eq_map["D1@B2_内腔抽壳"] = '"Wall"'
    doc.ClearSelection2(True)
    after_sh = body_names(doc)
    b2_name = "B2_内腔抽壳" if "B2_内腔抽壳" in after_sh else [x for x in after_sh if x not in before_sh][0]

    select_plane(doc, "前分壳面_Z-57_5")
    doc.SketchManager.InsertSketch(True)
    h_ax, v_ax = get_origin_xy_axes(doc)
    xc = math.sqrt(5.5**2 - 5.25**2)  # 1.63935963
    xt, yt = xc * (5.0 / 5.5), 17.75 + 5.25 * (5.0 / 5.5)
    for sgn, tag in ((1.0, "T"), (-1.0, "B")):
        doc.SketchManager.AddToDB = True
        try:
            l_w = doc.SketchManager.CreateLine(
                -xc * MM, sgn * 23.5 * MM, 0, xc * MM, sgn * 23.5 * MM, 0
            )
            a_r = doc.SketchManager.Create3PointArc(
                xc * MM,
                sgn * 23.5 * MM,
                0,
                xt * MM,
                sgn * yt * MM,
                0,
                (xc - 0.35) * MM,
                sgn * (23.0 - 0.15) * MM,
                0,
            )
            a_b = doc.SketchManager.Create3PointArc(
                xt * MM, sgn * yt * MM, 0, -xt * MM, sgn * yt * MM, 0, 0.0, sgn * 12.75 * MM, 0
            )
            a_l = doc.SketchManager.Create3PointArc(
                -xt * MM,
                sgn * yt * MM,
                0,
                -xc * MM,
                sgn * 23.5 * MM,
                0,
                (-xc + 0.35) * MM,
                sgn * (23.0 - 0.15) * MM,
                0,
            )
        finally:
            doc.SketchManager.AddToDB = False
        for a, b in ((l_w, a_r), (a_r, a_b), (a_b, a_l), (a_l, l_w)):
            ap = [call(a.GetStartPoint2), call(a.GetEndPoint2)]
            bp = [call(b.GetStartPoint2), call(b.GetEndPoint2)]
            best = min(
                ((p, q) for p in ap for q in bp),
                key=lambda pq: math.hypot(pq[0].X - pq[1].X, pq[0].Y - pq[1].Y),
            )
            add_rel(doc, "sgCOINCIDENT", best[0], best[1])
            add_rel(doc, "sgTANGENT", a, b)
        add_rel(doc, "sgHORIZONTAL2D", l_w)
        add_rel(doc, "sgCOINCIDENT", call(a_b.GetCenterPoint2), v_ax)
        add_rel(doc, "sgSAMELENGTH", a_r, a_l)
        add_rel(doc, "sgSYMMETRIC", call(a_r.GetCenterPoint2), call(a_l.GetCenterPoint2), v_ax)
        add_dim(
            doc,
            [l_w, h_ax],
            12.0,
            sgn * 20.0,
            23.5,
            eq_map=eq_map,
            sk_name="B2_安装柱草图",
            expr='"R_Stadium_Out" - "Wall"',
        )
        add_dim(
            doc,
            [call(a_b.GetCenterPoint2), h_ax],
            -10.0,
            sgn * 15.0,
            17.75,
            eq_map=eq_map,
            sk_name="B2_安装柱草图",
            expr='"Boss_Front_Y"',
        )
        add_dim(
            doc, [a_b], 8.0, sgn * 13.0, 5.0, eq_map=eq_map, sk_name="B2_安装柱草图", expr='"B2_Boss_R"'
        )
        add_dim(doc, [a_r], 5.0, sgn * 22.0, 0.5)
    finish_sketch(doc, "B2_安装柱草图")
    b2_name = extrude_boss_scoped(doc, 9.5, "B2_上下安装柱", b2_name, flip=True)
    eq_map["D1@B2_上下安装柱"] = '"Z_Split_Front" - "Z_Front_Cap" - "Wall"'

    make_offset_plane(doc, ("前端基准面_Z-69",), 7.0, "B2_中心筋顶面_Z-62")
    eq_map["D1@B2_中心筋顶面_Z-62"] = '"Wall" + 5'
    select_plane(doc, "B2_中心筋顶面_Z-62")
    doc.SketchManager.InsertSketch(True)
    h_ax, v_ax = get_origin_xy_axes(doc)
    # Initial points only. The four blends solve from tangent and equal radius relations.
    yc_f = 17.75 - math.sqrt(5.5**2 - 1.3**2)  # 12.405844
    xf_t = 1.3 * (5.0 / 5.5)
    yf_t = 17.75 - (17.75 - yc_f) * (5.0 / 5.5)
    doc.SketchManager.AddToDB = True
    try:
        a_top = doc.SketchManager.Create3PointArc(
            -xf_t * MM, yf_t * MM, 0, xf_t * MM, yf_t * MM, 0, 0.0, 12.75 * MM, 0
        )
        a_tr = doc.SketchManager.Create3PointArc(
            xf_t * MM, yf_t * MM, 0, 0.8 * MM, yc_f * MM, 0, 0.9 * MM, (yc_f + 0.3) * MM, 0
        )
        l_r = doc.SketchManager.CreateLine(0.8 * MM, yc_f * MM, 0, 0.8 * MM, -yc_f * MM, 0)
        a_br = doc.SketchManager.Create3PointArc(
            0.8 * MM, -yc_f * MM, 0, xf_t * MM, -yf_t * MM, 0, 0.9 * MM, -(yc_f + 0.3) * MM, 0
        )
        a_bot = doc.SketchManager.Create3PointArc(
            xf_t * MM, -yf_t * MM, 0, -xf_t * MM, -yf_t * MM, 0, 0.0, -12.75 * MM, 0
        )
        a_bl = doc.SketchManager.Create3PointArc(
            -xf_t * MM, -yf_t * MM, 0, -0.8 * MM, -yc_f * MM, 0, -0.9 * MM, -(yc_f + 0.3) * MM, 0
        )
        l_l = doc.SketchManager.CreateLine(-0.8 * MM, -yc_f * MM, 0, -0.8 * MM, yc_f * MM, 0)
        a_tl = doc.SketchManager.Create3PointArc(
            -0.8 * MM, yc_f * MM, 0, -xf_t * MM, yf_t * MM, 0, -0.9 * MM, (yc_f + 0.3) * MM, 0
        )
    finally:
        doc.SketchManager.AddToDB = False
    ring = [a_top, a_tr, l_r, a_br, a_bot, a_bl, l_l, a_tl]
    for i in range(len(ring)):
        a, b = ring[i], ring[(i + 1) % len(ring)]
        ap = [call(a.GetStartPoint2), call(a.GetEndPoint2)]
        bp = [call(b.GetStartPoint2), call(b.GetEndPoint2)]
        best = min(
            ((p, q) for p in ap for q in bp),
            key=lambda pq: math.hypot(pq[0].X - pq[1].X, pq[0].Y - pq[1].Y),
        )
        add_rel(doc, "sgCOINCIDENT", best[0], best[1])
        add_rel(doc, "sgTANGENT", a, b)
    add_rel(doc, "sgVERTICAL2D", l_r)
    add_rel(doc, "sgVERTICAL2D", l_l)
    add_rel(doc, "sgSYMMETRIC", call(l_r.GetStartPoint2), call(l_l.GetEndPoint2), v_ax)
    add_rel(doc, "sgCOINCIDENT", call(a_top.GetCenterPoint2), v_ax)
    add_rel(doc, "sgCOINCIDENT", call(a_bot.GetCenterPoint2), v_ax)
    add_rel(doc, "sgSAMELENGTH", a_top, a_bot)
    add_rel(doc, "sgSAMELENGTH", a_tr, a_tl)
    add_rel(doc, "sgSAMELENGTH", a_tr, a_br)
    add_rel(doc, "sgSAMELENGTH", a_tr, a_bl)
    add_dim(doc, [l_r, l_l], 0.0, 2.0, 1.6, eq_map=eq_map, sk_name="B2_中心加强筋草图", expr='"B2_Web_T"')
    add_dim(
        doc,
        [call(a_top.GetCenterPoint2), h_ax],
        8.0,
        15.0,
        17.75,
        eq_map=eq_map,
        sk_name="B2_中心加强筋草图",
        expr='"Boss_Front_Y"',
    )
    add_dim(
        doc,
        [call(a_bot.GetCenterPoint2), h_ax],
        8.0,
        -15.0,
        17.75,
        eq_map=eq_map,
        sk_name="B2_中心加强筋草图",
        expr='"Boss_Front_Y"',
    )
    add_dim(doc, [a_top], -6.0, 12.0, 5.0, eq_map=eq_map, sk_name="B2_中心加强筋草图", expr='"B2_Boss_R"')
    add_dim(doc, [a_tr], 5.0, 12.5, 0.5)
    finish_sketch(doc, "B2_中心加强筋草图")
    b2_name = extrude_boss_scoped(doc, 5.0, "B2_中心加强筋", b2_name, flip=True)

    select_plane(doc, "前端基准面_Z-69")
    doc.SketchManager.InsertSketch(True)
    h_ax, v_ax = get_origin_xy_axes(doc)
    ct = doc.SketchManager.CreateCircleByRadius(0.0, 17.75 * MM, 0.0, 3.0 * MM)
    cb = doc.SketchManager.CreateCircleByRadius(0.0, -17.75 * MM, 0.0, 3.0 * MM)
    add_rel(doc, "sgCOINCIDENT", call(ct.GetCenterPoint2), v_ax)
    add_rel(doc, "sgCOINCIDENT", call(cb.GetCenterPoint2), v_ax)
    add_rel(doc, "sgSYMMETRIC", call(ct.GetCenterPoint2), call(cb.GetCenterPoint2), h_ax)
    add_rel(doc, "sgSAMELENGTH", ct, cb)
    add_dim(
        doc,
        [call(ct.GetCenterPoint2), h_ax],
        8.0,
        12.0,
        17.75,
        eq_map=eq_map,
        sk_name="B2_M3沉孔草图",
        expr='"Boss_Front_Y"',
    )
    add_dim(doc, [ct], 7.0, 20.0, 6.0, eq_map=eq_map, sk_name="B2_M3沉孔草图", expr='2 * "R_M3_Cbore"')
    finish_sketch(doc, "B2_M3沉孔草图")
    b2_name = extrude_cut_scoped(doc, 8.5, "B2_M3沉孔", b2_name, flip=True)

    select_plane(doc, "前端基准面_Z-69")
    doc.SketchManager.InsertSketch(True)
    h_ax, v_ax = get_origin_xy_axes(doc)
    ct = doc.SketchManager.CreateCircleByRadius(0.0, 17.75 * MM, 0.0, 1.6 * MM)
    cb = doc.SketchManager.CreateCircleByRadius(0.0, -17.75 * MM, 0.0, 1.6 * MM)
    add_rel(doc, "sgCOINCIDENT", call(ct.GetCenterPoint2), v_ax)
    add_rel(doc, "sgCOINCIDENT", call(cb.GetCenterPoint2), v_ax)
    add_rel(doc, "sgSYMMETRIC", call(ct.GetCenterPoint2), call(cb.GetCenterPoint2), h_ax)
    add_rel(doc, "sgSAMELENGTH", ct, cb)
    add_dim(
        doc,
        [call(ct.GetCenterPoint2), h_ax],
        8.0,
        12.0,
        17.75,
        eq_map=eq_map,
        sk_name="B2_M3通孔草图",
        expr='"Boss_Front_Y"',
    )
    add_dim(doc, [ct], 6.0, 19.0, 3.2, eq_map=eq_map, sk_name="B2_M3通孔草图", expr='2 * "R_M3_Clear"')
    finish_sketch(doc, "B2_M3通孔草图")
    b2_name = extrude_cut_scoped(doc, 12.0, "B2_M3通孔", b2_name, flip=True)

    cnt = select_body_edges(doc, b2_name, lambda e: is_circle_edge(e, 2, -69.0, 3.0))
    assert cnt == 2, f"Expected 2 B2 counterbore mouth edges, got {cnt}"
    b2_name = apply_fillet(doc, 1.0, "B2_沉孔口倒圆R1")

    select_plane(doc, "前分壳面_Z-57_5")
    doc.SketchManager.InsertSketch(True)
    h_ax, v_ax = get_origin_xy_axes(doc)
    c50, s50 = math.cos(math.radians(50.0)), math.sin(math.radians(50.0))
    for sgn in (1.0, -1.0):
        pts = [
            (sgn * 10.0, 30.0),
            (sgn * 10.0, 18.0),
            (sgn * 18.0, 0.0),
            (sgn * (18.0 + 32.0 * c50), -32.0 * s50),
            (sgn * 50.0, -32.0 * s50),
            (sgn * 50.0, 30.0),
        ]
        segs = []
        doc.SketchManager.AddToDB = True
        try:
            for i in range(len(pts)):
                a, b = pts[i], pts[(i + 1) % len(pts)]
                segs.append(
                    doc.SketchManager.CreateLine(a[0] * MM, a[1] * MM, 0, b[0] * MM, b[1] * MM, 0)
                )
        finally:
            doc.SketchManager.AddToDB = False
        for i in range(len(segs)):
            add_rel(
                doc,
                "sgCOINCIDENT",
                call(segs[i].GetEndPoint2),
                call(segs[(i + 1) % len(segs)].GetStartPoint2),
            )
        add_rel(doc, "sgVERTICAL2D", segs[0])
        add_rel(doc, "sgHORIZONTAL2D", segs[3])
        add_rel(doc, "sgVERTICAL2D", segs[4])
        add_rel(doc, "sgHORIZONTAL2D", segs[5])
        p_cen = call(segs[1].GetEndPoint2)
        add_rel(doc, "sgCOINCIDENT", p_cen, h_ax)
        add_dim(
            doc,
            [segs[0], v_ax],
            sgn * 5.0,
            26.0,
            10.0,
            eq_map=eq_map,
            sk_name="B2_齿腔切口草图",
            expr='"B2_Notch_X"',
        )
        add_dim(doc, [call(segs[0].GetEndPoint2), h_ax], sgn * 8.0, 10.0, 18.0)
        add_dim(
            doc,
            [p_cen, v_ax],
            sgn * 9.0,
            -5.0,
            18.0,
            eq_map=eq_map,
            sk_name="B2_齿腔切口草图",
            expr='"Gear_Pitch_Half"',
        )
        add_dim(doc, [segs[2], h_ax], sgn * 26.0, -8.0, 50.0, is_angle_deg=50.0)
        add_dim(doc, [segs[3], h_ax], sgn * 46.0, -12.0, 32.0 * s50)
        add_dim(doc, [segs[4], v_ax], sgn * 28.0, 28.0, 50.0)
        add_dim(doc, [segs[5], h_ax], sgn * 30.0, 32.0, 30.0)
    finish_sketch(doc, "B2_齿腔切口草图")
    b2_name = extrude_cut_scoped(doc, 9.0, "B2_齿腔避让切口", b2_name, flip=False)

    def is_b2_notch_floor_edge(ed):
        crv = call(ed.GetCurve)
        if not crv or not call(crv.IsLine):
            return False
        sv, ev = call(ed.GetStartVertex), call(ed.GetEndVertex)
        if not sv or not ev:
            return False
        p0, p1 = [x * 1000 for x in call(sv.GetPoint)], [x * 1000 for x in call(ev.GetPoint)]
        if abs(p0[2] + 66.5) > 0.05 or abs(p1[2] + 66.5) > 0.05:
            return False
        L = math.hypot(p0[0] - p1[0], p0[1] - p1[1])
        return abs(L - 2.0) < 0.25

    cnt = select_body_edges(doc, b2_name, is_b2_notch_floor_edge)
    assert cnt == 4, f"Expected 4 B2 notch floor edges, got {cnt}"
    b2_name = apply_fillet(doc, 2.0, "B2_切口底圆角R2")
    return b2_name


def write_equations(doc, globals_dict, eq_map):
    em = call(doc.GetEquationMgr)
    for i in range(call(em.GetCount) - 1, -1, -1):
        em.Delete(i)
    for k, v in globals_dict.items():
        idx = em.Add2(-1, f'"{k}" = {v}', False)
        assert idx >= 0, f"Failed adding global {k}={v}"
    for dim_name, expr in eq_map.items():
        idx = em.Add2(-1, f'"{dim_name}" = {expr}', False)
        assert idx >= 0, f"Failed adding equation {dim_name} = {expr}"
    call(em.EvaluateAll)
    doc.ForceRebuild3(False)


def mirror(doc):
    originals = body_names(doc)
    plane = sk.make_or_select_plane(doc, "X", -0.8)
    datum = doc.FeatureByName(plane)
    datum.Name = "左右手基准_X负0点8"
    assert datum.Select2(False, 2)
    for name in originals:
        assert get_body_by_name(doc, name).Select2(True, make_sd(doc, 256))
    feature = doc.FeatureManager.InsertMirrorFeature2(True, False, False, False, 0)
    assert feature and len(body_names(doc)) == 2 * len(originals)
    feature.Name = "按装配中面镜像"
    doc.ClearSelection2(True)
    for name in originals:
        assert get_body_by_name(doc, name).Select2(True, make_sd(doc))
    delete = doc.FeatureManager.InsertDeleteBody2(False)
    assert delete and len(body_names(doc)) == len(originals)
    delete.Name = "仅保留镜向件"
    doc.ClearSelection2(True)


def hide_datums(doc):
    feat = call(doc.FirstFeature)
    while feat is not None:
        if call(feat.GetTypeName2) in ("RefPlane", "RefAxis") and feat.Select2(False, 0):
            call(doc.BlankRefGeom)
        feat = call(feat.GetNextFeature)
    doc.ClearSelection2(True)


def build(doc, directory, mirrored=False):
    equations = {}
    view = call(doc.ActiveView)
    view.EnableGraphicsUpdate = False
    doc.FeatureManager.EnableFeatureTree = False
    try:
        build_b1(doc, equations)
        build_b2(doc, equations)
        write_equations(doc, GLOBALS, equations)
        if mirrored:
            mirror(doc)
        hide_datums(doc)
    finally:
        doc.FeatureManager.EnableFeatureTree = True
        view.EnableGraphicsUpdate = True
    dump(directory / "equations.json", GLOBALS | equations)
