"""J7_E. One tangent blank, six drilled stations, five open seats."""
import math
from native import sk
from cover import line, Contour, bindings, boss
from wrist import circle, axis, repeat, radial_slot, round_edges, link


def plate(doc):
    sk.select_std_plane(doc, "Z")
    y = 33 - math.sqrt(17.5**2 - 5**2)
    a, b, c, d = (-5, 0, 0), (5, 0, 0), (5, y, 0), (-5, y, 0)
    eye = dict(t="C", r=5, p0=a, p1=b, pm=(0, -5, 0))
    disk = dict(t="C", r=17.5, p0=c, p1=d, pm=(0, 50.5, 0))
    sketch = Contour(doc, "Z", "双轴相切母轮廓", [eye, line(b, c), disk, line(d, a)])
    for i in (1, 3):
        sketch.relate("sgVERTICAL2D", sketch.segments[i])
        sketch.relate("sgTANGENT", sketch.segments[0], sketch.segments[i])
    sketch.center(0)
    sketch.radius(0, '"臂宽"/2')
    sketch.center(2, None, '"臂长"')
    sketch.radius(2, '"法兰直径"/2')
    sketch.finish()
    boss(doc, "摇臂基板", 3.6, 0)
    round_edges(doc, "臂根过渡", 2, lambda a, b: 14 < a[1] < 18, 2)


def build(doc, directory):
    bindings.clear()
    plate(doc)
    circle(doc, "铰端轴座", (0, 0), 7.5, 2, boss=True, start=3.6)
    circle(doc, "法兰定位孔", (0, 33), 15, 4, through=True)
    datum = axis(doc, "法兰分度轴", 7.5)
    hole = circle(doc, "安装通孔", (0, 19.5), 3.4, 4, through=True)
    repeat(doc, "六孔等分", datum, [hole], 6)
    circle(doc, "臂根封闭沉孔", (0, 19.5), 6.5, 2.1)
    slot = radial_slot(
        doc,
        (0, 33),
        -math.pi / 6,
        13.5,
        21,
        2.1,
        (None, '"臂长"'),
        ('"分布圆直径"*sqr(3)/4', '"臂长"-"分布圆直径"/4'),
    )
    repeat(doc, "五处开口分度", datum, [slot], 5, reverse=True)
    round_edges(
        doc,
        "槽口过渡",
        1,
        lambda a, b: abs(abs(a[2] - b[2]) - 2.1) < 1e-6
        and abs(math.hypot(a[0], a[1] - 33) - 17.5) < 1e-6,
        10,
    )
    circle(doc, "铰端背沉台", (0, 0), 6, 0.8)
    circle(doc, "铰端通孔", (0, 0), 3.3, 6, through=True)
    variables = {
        "臂长": 33,
        "板厚": 3.6,
        "分布圆直径": 27,
        "沉孔直径": 6.5,
        "通孔直径": 3.4,
        "沉深": 2.1,
        "臂宽": 10,
        "座高": 2,
        "法兰直径": 35,
    }
    root = '"臂长"-"分布圆直径"/2'
    link(
        doc,
        variables,
        {
            "D1@摇臂基板": '"板厚"',
            "D1@铰端轴座起始面": '"板厚"',
            "D1@铰端轴座": '"座高"',
            "D3@法兰定位孔定位": '"臂长"',
            "D3@安装通孔定位": root,
            "D4@安装通孔定位": '"通孔直径"',
            "D3@臂根封闭沉孔定位": root,
            "D4@臂根封闭沉孔定位": '"沉孔直径"',
            "D1@臂根封闭沉孔": '"沉深"',
            "D1@开放沉槽": '"沉深"',
        },
        directory,
    )
