import os, math, types
import win32com.client, pythoncom

PLANE_MAP = {
    "Z": ("前视基准面", "Front Plane"),
    "Y": ("上视基准面", "Top Plane"),
    "X": ("右视基准面", "Right Plane"),
}

NULL_DISP = win32com.client.VARIANT(pythoncom.VT_DISPATCH, None)


def _g(x):
    return x() if isinstance(x, types.MethodType) else x


def new_part_doc(sw):
    tpl = sw.GetUserPreferenceStringValue(8)
    if not tpl or not os.path.exists(tpl):
        for cand in [
            r"C:\ProgramData\SOLIDWORKS\SOLIDWORKS 2024\templates\gb_part.prtdot",
            r"C:\ProgramData\SOLIDWORKS\SOLIDWORKS 2024\templates\Part.prtdot",
        ]:
            if os.path.exists(cand):
                tpl = cand
                break
    doc = sw.NewDocument(tpl, 0, 0, 0)
    sw.SetUserPreferenceToggle(10, False)
    assert doc is not None, "Check the default part template"
    try:
        doc.SetUserPreferenceToggle(198, False)
    except Exception:
        pass
    return doc


def get_origin_name(doc):
    f = _g(doc.FirstFeature)
    while f is not None:
        if _g(f.GetTypeName2) == "OriginProfileFeature":
            return f"Point1@{f.Name}"
        f = _g(f.GetNextFeature)
    return "Point1@Origin"


def check_all_sketches_fd(doc):
    f = _g(doc.FirstFeature)
    total = 0
    fd_ok = 0
    bad = []
    while f is not None:
        t = _g(f.GetTypeName2)
        if t in ("ProfileFeature", "3DProfileFeature"):
            sk = _g(f.GetSpecificFeature2)
            if sk is not None:
                st = _g(sk.GetConstrainedStatus)
                total += 1
                if st == 3:
                    fd_ok += 1
                else:
                    bad.append((f.Name, st))
        f = _g(f.GetNextFeature)
    return total, fd_ok, bad


def proj_3d_to_2d_m(axis, pt_mm):
    x, y, z = pt_mm[0] * 1e-3, pt_mm[1] * 1e-3, pt_mm[2] * 1e-3
    if axis == "Z":
        return (x, y)
    elif axis == "Y":
        return (x, -z)
    elif axis == "X":
        return (-z, y)
    raise ValueError(f"Unknown axis {axis}")


def select_std_plane(doc, axis):
    doc.ClearSelection2(True)
    for nm in PLANE_MAP[axis]:
        if doc.Extension.SelectByID2(nm, "PLANE", 0.0, 0.0, 0.0, False, 0, NULL_DISP, 0):
            return nm
    raise RuntimeError(f"Could not select standard plane for axis {axis}")


def make_or_select_plane(doc, axis, offset_mm):
    if abs(offset_mm) < 1e-4:
        select_std_plane(doc, axis)
        return None
    select_std_plane(doc, axis)
    flip = offset_mm < 0
    ctype = 8 | (256 if flip else 0)
    rp = doc.FeatureManager.InsertRefPlane(ctype, abs(offset_mm) * 1e-3, 0, 0, 0, 0)
    if rp is None:
        raise RuntimeError(f"InsertRefPlane failed for axis={axis} offset={offset_mm}")
    rp_name = rp.Name
    # Hide the helper reference plane immediately so viewport stays clean
    doc.ClearSelection2(True)
    doc.Extension.SelectByID2(rp_name, "PLANE", 0.0, 0.0, 0.0, False, 0, NULL_DISP, 0)
    try:
        doc.BlankRefGeom()
    except Exception:
        pass
    doc.ClearSelection2(True)
    doc.Extension.SelectByID2(rp_name, "PLANE", 0.0, 0.0, 0.0, False, 0, NULL_DISP, 0)
    return rp_name


def chain_edges_2d(axis, edges):
    """Order exact B-Rep loop edges into closed head-to-tail chains and full circles."""
    full_circles = []
    items = []
    for e in edges:
        et = e["t"]
        if et == "C":
            if math.dist(e["p0"], e["p1"]) < 1e-9:
                cx, cy = proj_3d_to_2d_m(axis, e["c"])
                full_circles.append({"t": "FULL_C", "c": (cx, cy), "r": e["r"] * 1e-3})
                continue
            p0 = proj_3d_to_2d_m(axis, e["p0"])
            p1 = proj_3d_to_2d_m(axis, e["p1"])
            c = proj_3d_to_2d_m(axis, e["c"])
            pm = proj_3d_to_2d_m(axis, e["pm"])
            a0 = math.atan2(p0[1] - c[1], p0[0] - c[0])
            am = math.atan2(pm[1] - c[1], pm[0] - c[0])
            a1 = math.atan2(p1[1] - c[1], p1[0] - c[0])
            d_ccw_m = (am - a0) % (2.0 * math.pi)
            d_ccw_1 = (a1 - a0) % (2.0 * math.pi)
            direction = 1 if d_ccw_m < d_ccw_1 else -1
            items.append(
                {
                    "t": "ARC",
                    "p0": p0,
                    "p1": p1,
                    "pm": pm,
                    "c": c,
                    "r": e["r"] * 1e-3,
                    "dir": direction,
                }
            )
        elif et == "L":
            p0 = proj_3d_to_2d_m(axis, e["p0"])
            p1 = proj_3d_to_2d_m(axis, e["p1"])
            if math.hypot(p1[0] - p0[0], p1[1] - p0[1]) > 1e-7:
                items.append({"t": "L", "p0": p0, "p1": p1})
        else:
            raise ValueError("Expected a line, circular arc or circle")
    # The engineering profiles already contain ordered, closed contours.
    # Reject gaps instead of modifying input coordinates.
    for i, item in enumerate(items):
        assert math.dist(item["p0"], items[i - 1]["p1"]) < 1e-10
    return full_circles, [items] if items else []


def _constrain_point_xy_to_origin(doc, pt_obj, x, y, orig_name, x_axis_cl, y_axis_cl):
    """Dimension one layout point relative to the origin or datum axes."""
    # If point IS at Origin -> single sgCOINCIDENT locks both X and Y!
    if abs(x) < 1e-6 and abs(y) < 1e-6:
        doc.ClearSelection2(True)
        pt_obj.Select4(False, NULL_DISP)
        doc.Extension.SelectByID2(orig_name, "EXTSKETCHPOINT", 0.0, 0.0, 0.0, True, 0, NULL_DISP, 0)
        doc.SketchAddConstraints("sgCOINCIDENT")
        return
    # Lock X (distance to Y-axis centerline, or coincident to Y-axis if x==0)
    doc.ClearSelection2(True)
    pt_obj.Select4(False, NULL_DISP)
    y_axis_cl.Select4(True, NULL_DISP)
    if abs(x) < 1e-6:
        doc.SketchAddConstraints("sgCOINCIDENT")
    else:
        doc.AddDimension2(x * 0.5, y + 0.004, 0.0)
    # Lock Y (distance to X-axis centerline, or coincident to X-axis if y==0)
    doc.ClearSelection2(True)
    pt_obj.Select4(False, NULL_DISP)
    x_axis_cl.Select4(True, NULL_DISP)
    if abs(y) < 1e-6:
        doc.SketchAddConstraints("sgCOINCIDENT")
    else:
        doc.AddDimension2(x + 0.004, y * 0.5, 0.0)


def _add_datum_axes(doc, orig_name):
    """Create 2 fully-defined orthogonal infinite datum centerlines through Origin (+X and +Y) for exact coordinate dimensioning."""
    sk_mgr = doc.SketchManager
    sk_mgr.AddToDB = True
    x_cl = sk_mgr.CreateCenterLine(0.0, 0.0, 0.0, 0.010, 0.0, 0.0)
    y_cl = sk_mgr.CreateCenterLine(0.0, 0.0, 0.0, 0.0, 0.010, 0.0)
    sk_mgr.AddToDB = False

    for cl, orient, tx, ty in [
        (x_cl, "sgHORIZONTAL", 0.005, -0.003),
        (y_cl, "sgVERTICAL", -0.003, 0.005),
    ]:
        doc.ClearSelection2(True)
        _g(cl.GetStartPoint2).Select4(False, NULL_DISP)
        doc.Extension.SelectByID2(orig_name, "EXTSKETCHPOINT", 0.0, 0.0, 0.0, True, 0, NULL_DISP, 0)
        doc.SketchAddConstraints("sgCOINCIDENT")
        doc.ClearSelection2(True)
        cl.Select4(False, NULL_DISP)
        doc.SketchAddConstraints(orient)
        doc.ClearSelection2(True)
        cl.Select4(False, NULL_DISP)
        doc.AddDimension2(tx, ty, 0.0)
    return x_cl, y_cl


def draw_and_fully_define_loops(doc, axis, loops_edges_list):
    """Dimension circle layouts and the equation-driven secondary cover cutouts.

    Tangency-controlled profiles use Contour. Inspect each completed sketch again
    after equation binding, reference cleanup and reopening the saved part.
    """
    sk_mgr = doc.SketchManager
    sk = _g(sk_mgr.ActiveSketch)
    orig_name = get_origin_name(doc)

    # First draw datum axes through Origin (100% FD)
    x_cl, y_cl = _add_datum_axes(doc, orig_name)

    all_circles = []
    all_chains = []
    for edges in loops_edges_list:
        fc, ch = chain_edges_2d(axis, edges)
        all_circles.extend(fc)
        all_chains.extend(ch)

    sk_mgr.AddToDB = True
    sk_mgr.DisplayWhenAdded = False

    drawn_circles = []
    for it in all_circles:
        seg = sk_mgr.CreateCircleByRadius(it["c"][0], it["c"][1], 0.0, it["r"])
        if seg is not None:
            drawn_circles.append((seg, it))

    drawn_chains = []
    used_arc_centers = []
    for chain in all_chains:
        c_segs = []
        for it in chain:
            t = it["t"]
            seg = None
            if t == "L":
                p0, p1 = it["p0"], it["p1"]
                seg = sk_mgr.CreateLine(p0[0], p0[1], 0.0, p1[0], p1[1], 0.0)
            elif t == "ARC":
                c, p0, p1, dr = it["c"], it["p0"], it["p1"], it["dir"]
                pm = it["pm"]
                # Prevent AddToDB from auto-merging centers of two symmetric concentric arcs (which creates a 1-redundant + 1-free solver singularity!):
                dup_c = any(math.hypot(c[0] - ux, c[1] - uy) < 2e-5 for ux, uy in used_arc_centers)
                if dup_c:
                    vx, vy = pm[0] - c[0], pm[1] - c[1]
                    vl = math.hypot(vx, vy)
                    pm_ex = (c[0] + it["r"] * vx / vl, c[1] + it["r"] * vy / vl) if vl > 1e-12 else pm
                    seg = sk_mgr.Create3PointArc(
                        p0[0], p0[1], 0.0, p1[0], p1[1], 0.0, pm_ex[0], pm_ex[1], 0.0
                    )
                else:
                    seg = sk_mgr.CreateArc(c[0], c[1], 0.0, p0[0], p0[1], 0.0, p1[0], p1[1], 0.0, dr)
                    if seg is None:
                        seg = sk_mgr.Create3PointArc(
                            p0[0], p0[1], 0.0, p1[0], p1[1], 0.0, pm[0], pm[1], 0.0
                        )
                used_arc_centers.append((c[0], c[1]))
            assert seg is not None
            c_segs.append((seg, it))
        if c_segs:
            drawn_chains.append(c_segs)

    sk_mgr.AddToDB = False
    sk_mgr.DisplayWhenAdded = True

    total_drawn = len(drawn_circles) + sum(len(c) for c in drawn_chains)
    if total_drawn == 0:
        return 0, -1

    # 1. Constrain every full circle: Center (X, Y) to datum axes + Diameter dim (3 DOFs -> 0 DOF!)
    for seg, it in drawn_circles:
        cx, cy = it["c"]
        r = it["r"]
        cpt = _g(seg.GetCenterPoint2)
        _constrain_point_xy_to_origin(doc, cpt, cx, cy, orig_name, x_cl, y_cl)
        doc.ClearSelection2(True)
        seg.Select4(False, NULL_DISP)
        doc.AddDimension2(cx + r + 0.003, cy + r + 0.003, 0.0)

    # 2. Constrain every closed chain mathematically:
    #    Step A: Weld consecutive endpoints (sgCOINCIDENT) if not already identical point
    #    Step B: Supply the named dimensions referenced by the layout equations.
    #    Step C: Supply radii or dimension semicircle centers.
    for c_segs in drawn_chains:
        n = len(c_segs)
        # Check if closed loop
        is_closed = (
            n >= 2
            and math.hypot(
                c_segs[-1][1]["p1"][0] - c_segs[0][1]["p0"][0],
                c_segs[-1][1]["p1"][1] - c_segs[0][1]["p0"][1],
            )
            < 1e-3
        )

        # Helper: SolidWorks CreateArc(dir=-1) swaps internal StartPoint2/EndPoint2 -> always match by actual (X,Y)!
        def _pt_near(seg, xy):
            ps = _g(seg.GetStartPoint2)
            pe = _g(seg.GetEndPoint2)
            if ps is None:
                return pe
            if pe is None:
                return ps
            ds = math.hypot(_g(ps.X) - xy[0], _g(ps.Y) - xy[1])
            de = math.hypot(_g(pe.X) - xy[0], _g(pe.Y) - xy[1])
            return ps if ds <= de else pe

        # Weld joints
        n_joints = n if is_closed else (n - 1)
        for i in range(n_joints):
            s1, it1 = c_segs[i]
            s2, it2 = c_segs[(i + 1) % n]
            p_end = _pt_near(s1, it1["p1"])
            p_nxt = _pt_near(s2, it2["p0"])
            if p_end is not None and p_nxt is not None:
                # Check if already same point
                if _g(p_end.GetID) != _g(p_nxt.GetID):
                    doc.ClearSelection2(True)
                    p_end.Select4(False, NULL_DISP)
                    p_nxt.Select4(True, NULL_DISP)
                    doc.SketchAddConstraints("sgCOINCIDENT")

        # Lock every vertex (start point of each segment, plus final end point if open)
        for i, (seg, it) in enumerate(c_segs):
            p_start = _pt_near(seg, it["p0"])
            if p_start is not None:
                _constrain_point_xy_to_origin(
                    doc, p_start, it["p0"][0], it["p0"][1], orig_name, x_cl, y_cl
                )
        if not is_closed and n > 0:
            p_last = _pt_near(c_segs[-1][0], c_segs[-1][1]["p1"])
            if p_last is not None:
                _constrain_point_xy_to_origin(
                    doc, p_last, c_segs[-1][1]["p1"][0], c_segs[-1][1]["p1"][1], orig_name, x_cl, y_cl
                )

        # Lock every ARC's 1 remaining DOF (Radius) — for exact 180-deg semicircles, lock Center X or Y!
        for seg, it in c_segs:
            if it["t"] == "ARC":
                chord = math.hypot(it["p1"][0] - it["p0"][0], it["p1"][1] - it["p0"][1])
                if abs(chord - 2.0 * it["r"]) < 5e-5:
                    # Exact 180-deg semicircle: constrain center point along perpendicular to chord (or try Radius first)
                    cpt = _g(seg.GetCenterPoint2)
                    if cpt is not None:
                        cx, cy = it["c"]
                        # Pick whichever axis is more perpendicular to the chord vector (dx, dy)
                        dx = abs(it["p1"][0] - it["p0"][0])
                        dy = abs(it["p1"][1] - it["p0"][1])
                        if dx >= dy:
                            # Chord is mostly horizontal -> lock Center Y to x_cl
                            doc.ClearSelection2(True)
                            cpt.Select4(False, NULL_DISP)
                            x_cl.Select4(True, NULL_DISP)
                            if abs(cy) < 1e-6:
                                doc.SketchAddConstraints("sgCOINCIDENT")
                            else:
                                doc.AddDimension2(cx + 0.003, cy * 0.5, 0.0)
                        else:
                            # Chord is mostly vertical -> lock Center X to y_cl
                            doc.ClearSelection2(True)
                            cpt.Select4(False, NULL_DISP)
                            y_cl.Select4(True, NULL_DISP)
                            if abs(cx) < 1e-6:
                                doc.SketchAddConstraints("sgCOINCIDENT")
                            else:
                                doc.AddDimension2(cx * 0.5, cy + 0.003, 0.0)
                        if _g(sk.GetConstrainedStatus) in (4, 5):
                            doc.EditUndo2(1)
                    continue
                doc.ClearSelection2(True)
                seg.Select4(False, NULL_DISP)
                doc.AddDimension2(it["pm"][0] + 0.003, it["pm"][1] + 0.003, 0.0)
                if _g(sk.GetConstrainedStatus) in (4, 5):
                    doc.EditUndo2(1)
    st = _g(sk.GetConstrainedStatus)
    if st == 2:
        # Target ONLY genuinely blue (Color==16711680) arcs: lock center along perpendicular to chord (1 DOF)!
        for c_segs in drawn_chains:
            for seg, it in c_segs:
                if _g(sk.GetConstrainedStatus) == 3:
                    break
                if it["t"] == "ARC" and _g(seg.Color) == 16711680:
                    cpt = _g(seg.GetCenterPoint2)
                    if cpt is not None:
                        cx, cy = it["c"]
                        dx = abs(it["p1"][0] - it["p0"][0])
                        dy = abs(it["p1"][1] - it["p0"][1])
                        doc.ClearSelection2(True)
                        cpt.Select4(False, NULL_DISP)
                        if dx >= dy:
                            x_cl.Select4(True, NULL_DISP)
                            if abs(cy) < 1e-6:
                                doc.SketchAddConstraints("sgCOINCIDENT")
                            else:
                                doc.AddDimension2(cx + 0.003, cy * 0.5, 0.0)
                        else:
                            y_cl.Select4(True, NULL_DISP)
                            if abs(cx) < 1e-6:
                                doc.SketchAddConstraints("sgCOINCIDENT")
                            else:
                                doc.AddDimension2(cx * 0.5, cy + 0.003, 0.0)
                        if _g(sk.GetConstrainedStatus) in (4, 5):
                            doc.EditUndo2(1)
        st = _g(sk.GetConstrainedStatus)
    doc.ClearSelection2(True)
    return total_drawn, st


def select_last_sketch(doc):
    f = _g(doc.FirstFeature)
    last_sk = None
    while f is not None:
        if _g(f.GetTypeName2) == "ProfileFeature":
            last_sk = f
        f = _g(f.GetNextFeature)
    if last_sk is not None:
        doc.ClearSelection2(True)
        doc.Extension.SelectByID2(last_sk.Name, "SKETCH", 0.0, 0.0, 0.0, False, 0, NULL_DISP, 0)
    return last_sk


def apply_fillet_all_edges(doc, radius_mm, filter_fn=None):
    """Apply native SolidWorks Constant-Radius Fillet (FeatureFillet3) to all matching solid edges!"""
    bodies = _g(doc.GetBodies2(0, True))
    if not bodies:
        return False
    doc.ClearSelection2(True)
    sel_cnt = 0
    for b in bodies:
        edges = _g(b.GetEdges)
        if not edges:
            continue
        for ed in edges:
            if filter_fn is not None:
                try:
                    sv = _g(ed.GetStartVertex)
                    ev = _g(ed.GetEndVertex)
                    if sv is None or ev is None:
                        continue
                    p0 = [x * 1000.0 for x in _g(sv.GetPoint)]
                    p1 = [x * 1000.0 for x in _g(ev.GetPoint)]
                    if not filter_fn(p0, p1):
                        continue
                except Exception:
                    continue
            try:
                ent = (
                    win32com.client.CastTo(ed, "IEntity")
                    if hasattr(win32com.client, "CastTo")
                    else ed
                )
                ent.Select4(True, NULL_DISP)
                sel_cnt += 1
            except Exception:
                try:
                    ed.Select4(True, NULL_DISP)
                    sel_cnt += 1
                except Exception:
                    pass
    if sel_cnt == 0:
        return False
    # Options=195 (Propagate + UniformRadius + OverflowDefault), FType=0 (Simple), R=radius_mm*1e-3
    radii = win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, [0.0])
    setback = win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, [0.0])
    feat = doc.FeatureManager.FeatureFillet3(
        195, radius_mm * 1e-3, 0.0, 0, 0, 0, 0, radii, radii, radii, setback, radii, radii, radii
    )
    doc.ClearSelection2(True)
    return feat is not None


def make_oblique_plane_from_normal_origin(doc, normal, origin_mm):
    """
    Create an exact SolidWorks RefPlane with unit normal (nx, ny, nz) passing through origin_mm
    in ONE shot using Perp-to-Line + Coincident-to-Point (marks 0 and 1)!
    Supports any plane where one normal component is ~0 (Z-rotated, X-rotated, or Y-rotated).
    Helper 2D sketch is 100% Fully Defined (status == 3) and hidden.
    """
    nx, ny, nz = normal
    L = math.sqrt(nx * nx + ny * ny + nz * nz)
    nx, ny, nz = nx / L, ny / L, nz / L
    ox, oy, oz = origin_mm[0], origin_mm[1], origin_mm[2]

    # Pick which standard plane contains the normal vector!
    if abs(nz) < 1e-3:
        sk_axis = "Z"  # Front Plane: sk_x=+X, sk_y=+Y
        p0_2d = (ox * 1e-3, oy * 1e-3)
        p1_2d = ((ox + 20.0 * nx) * 1e-3, (oy + 20.0 * ny) * 1e-3)
        p0_3d = (ox * 1e-3, oy * 1e-3, 0.0)
    elif abs(nx) < 1e-3:
        sk_axis = "X"  # Right Plane: sk_x=-Z, sk_y=+Y
        p0_2d = (-oz * 1e-3, oy * 1e-3)
        p1_2d = (-(oz + 20.0 * nz) * 1e-3, (oy + 20.0 * ny) * 1e-3)
        p0_3d = (0.0, oy * 1e-3, oz * 1e-3)
    else:
        sk_axis = "Y"  # Top Plane: sk_x=+X, sk_y=-Z
        p0_2d = (ox * 1e-3, -oz * 1e-3)
        p1_2d = ((ox + 20.0 * nx) * 1e-3, -(oz + 20.0 * nz) * 1e-3)
        p0_3d = (ox * 1e-3, 0.0, oz * 1e-3)

    select_std_plane(doc, sk_axis)
    doc.SketchManager.InsertSketch(True)
    sk_mgr = doc.SketchManager
    orig_name = get_origin_name(doc)
    x_cl, y_cl = _add_datum_axes(doc, orig_name)
    sk_mgr.AddToDB = True
    ln = sk_mgr.CreateCenterLine(p0_2d[0], p0_2d[1], 0.0, p1_2d[0], p1_2d[1], 0.0)
    sk_mgr.AddToDB = False
    _constrain_point_xy_to_origin(
        doc, _g(ln.GetStartPoint2), p0_2d[0], p0_2d[1], orig_name, x_cl, y_cl
    )
    _constrain_point_xy_to_origin(doc, _g(ln.GetEndPoint2), p1_2d[0], p1_2d[1], orig_name, x_cl, y_cl)
    ln_nm = _g(ln.GetName)
    doc.SketchManager.InsertSketch(True)
    sk_feat = select_last_sketch(doc)
    sk_nm = sk_feat.Name

    # Create exact Perpendicular plane at p0_3d using Marks (0, 1)!
    doc.ClearSelection2(True)
    ok1 = doc.Extension.SelectByID2(
        f"{ln_nm}@{sk_nm}", "EXTSKETCHSEGMENT", 0, 0, 0, False, 0, NULL_DISP, 0
    )
    ok2 = doc.Extension.SelectByID2(
        "", "EXTSKETCHPOINT", p0_3d[0], p0_3d[1], p0_3d[2], True, 1, NULL_DISP, 0
    )
    rp = doc.FeatureManager.InsertRefPlane(2, 0.0, 4, 0.0, 0, 0)
    if rp is None:
        raise RuntimeError(f"Perp RefPlane failed ok=({ok1},{ok2}) normal={normal}")
    rp_nm = rp.Name

    # Hide helper sketch & plane
    doc.ClearSelection2(True)
    doc.Extension.SelectByID2(sk_nm, "SKETCH", 0, 0, 0, False, 0, NULL_DISP, 0)
    try:
        doc.BlankSketch()
    except Exception:
        pass
    doc.ClearSelection2(True)
    doc.Extension.SelectByID2(rp_nm, "PLANE", 0, 0, 0, False, 0, NULL_DISP, 0)
    try:
        doc.BlankRefGeom()
    except Exception:
        pass
    return rp_nm, (nx, ny, nz)
