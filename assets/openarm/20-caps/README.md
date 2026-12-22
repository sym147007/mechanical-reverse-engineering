# OpenArm 20 末端端盖

**验收对象为 `end-efector_cover_4310` 的 B1 与 B2。** B1 的轴线位于 X=−18，B2 整体以 X=0 为中心。打开中心筋草图可以看到直线、相切弧和镜向约束。 每个下载文件内有两个独立实体。上下主壳另行复核。[原生零件](OpenArm-20-caps.SLDPRT) · [重开 STEP](reopened.step) · [源 BRep](source.brep) · [逐面数据](source.json)

![20 末端端盖与原生特征树](solidworks.png)

|B1 电机圆盖|B2 跑道端盖|
|---|---|
|![B1 内侧](solidworks-back.png)|![B2 内侧](solidworks-front.png)|

|柱间加强筋草图|端盖外侧与孔口|
|---|---|
|![相切筋](solidworks-web.png)|![沉孔外侧](solidworks-outer.png)|

## 实测结果

|源实体|源体积 mm³|重开体积 mm³|逐体缺料 / 多料 mm³|有效截面|最大采样距离 mm|最大单环面积差 mm²|
|---|---:|---:|---:|---:|---:|---:|
|B1|7992.5275939|7992.5275973|0 / 0|13|0.00000031|0.000001835|
|B2|10700.1374420|10700.1374502|0 / 0|12|0.00009992|0.000000014|

名义与恢复两轮均通过 25 个有效体截面。每轮逐体互减无残体，积分差在预设数值复查线内。10 张草图均为完全定义。12 组编辑合计 120 项几何复量。实际材料、公差与首件质量仍待验证。[原生审查](audit.json) · [方程映射](equations.json) · [改参恢复](edits.json) · [名义互减](reopened-difference.json) · [名义剖面](reopened-sections.json)

工艺评审按实测手性分别定位。核查 B1 环腔和出线口，B2 双孔、薄筋及开口。具体尺寸、刀具包络、工序和首件检查见[完整推导与复现命令](../caps.md)。[轴向检查](access.json) · [恢复审查](restored-audit.json) · [恢复导出](restored.step) · [恢复互减](restored-difference.json) · [恢复剖面](restored-sections.json)
