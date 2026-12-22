# OpenArm 2.0 · 从原型到原生零件

本目录收录 2026 年 12 月 22 日按 02 工程师式建模规范重建的 01、06、07 和 20、21 两套端盖。每个目录的说明记录了输入、竞争解释、约束、特征、工序、试验与遗留问题。[02 基准案例](../../references/example-02.md) · [完整工作流](../../README.md#完整工作流程与验收要求) · [预先登记的复核规则](plan.md) · [剖位与试验值](plan.json)

|零件|打开原生文件|核对重开导出|原生审查|编辑与恢复|
|---|---|---|---|---|
|[20 端盖 B1、B2](20-caps/README.md)|[SLDPRT](20-caps/OpenArm-20-caps.SLDPRT)|[STEP](20-caps/reopened.step)|[10 张草图](20-caps/audit.json)|[12 组改参](20-caps/edits.json) · [恢复 STEP](20-caps/restored.step)|
|[21 镜向端盖 B1、B2](21-caps/README.md)|[SLDPRT](21-caps/OpenArm-21-caps.SLDPRT)|[STEP](21-caps/reopened.step)|[10 张草图](21-caps/audit.json)|[12 组改参](21-caps/edits.json) · [恢复 STEP](21-caps/restored.step)|
|[01 标准胸甲](01/README.md)|[SLDPRT](01/OpenArm-01.SLDPRT)|[STEP](01/reopened.step)|[22 张草图](01/audit.json)|[12 组改参](01/edits.json) · [恢复 STEP](01/restored.step)|
|[06 腕部偏置法兰](06/README.md)|[SLDPRT](06/OpenArm-06.SLDPRT)|[STEP](06/reopened.step)|[9 张草图](06/audit.json)|[12 组改参](06/edits.json) · [恢复 STEP](06/restored.step)|
|[07 腕部驱动摇臂](07/README.md)|[SLDPRT](07/OpenArm-07.SLDPRT)|[STEP](07/reopened.step)|[8 张草图](07/audit.json)|[12 组改参](07/edits.json) · [恢复 STEP](07/restored.step)|

20、21 使用独立的[复现步骤、工艺与验收记录](caps.md)和[试验输入](caps-plan.json)。下文的首批三件指 01、06、07。提取总装时也会生成 `20-caps`、`21-caps` 两个子集，各自只有两个实体。

## 复查旧件和源文件

从最近候选中选择两瓣薄壳、偏置回转件和双轴薄板件，覆盖三种设计关系。三个旧候选的 `prior-review.json` 摘录其文件哈希、当时的原生特征统计和逐体互减，原生件、导出和源 BRep 已与旧报告核对。旧版的空差集没有解释改值能力，01 还大量依赖工具实体。新版从空白零件开始，采用默认配置、原零件坐标、毫米和右手系。实例在总装中的位姿另作装配问题。

三件都取自 Enactic `Hardware/OpenArm 2.0/OpenArm_2.0.STEP`，SHA-256 为 `0f97a5fb308d5b09353aa67bbd32d7c08e55dc5629bcbe20c12f71c82ef13c94`。通过 STEPCAF 读入总装，从 110 个具名定义中提取 `chest_cover`、`J7_A` 和 `J7_E`。每件的 `source.brep` 为实际比较输入，`source.json` 包含面号、曲面、法向、边界与质量属性。重新提取的三个 BRep、三个逐面 JSON 及标识曲线共七个文件与原记录逐字节一致。原装配请从上游 CAD 分发获取。[Enactic 原始项目](https://github.com/enactic/openarm) · [硬件与 CAD](https://github.com/enactic/openarm_hardware) · [上游下载目录](https://drive.google.com/drive/folders/14RM-fIPml0HTMnt2zcTXjNxJj9s2R_mG?usp=sharing)

在 SolidWorks 内可直接打开 `.SLDPRT`，展开“方程式”，从单件说明指定的全局变量开始。试改先另存副本。回滚到母体可看清草图求解关系，再逐级恢复孔、筋、镜像和阵列。`原生方程.json` 用于查找对应尺寸。每个版本的 `audit.json` 和 `restored-audit.json` 由 API 重新读取特征错误、警告、实体检查、求解状态、关系类型及尺寸状态。长度型 `value_si` 用米，角度用弧度。截图取自实际 SolidWorks 窗口，裁去右侧任务窗格。展示内腔时暂时隐藏前壳，成品仍有两个实体。

## 按步骤复算

实测环境为 Windows、SolidWorks 2024 SP0.1 中文界面与默认 GB 零件模板、Python 3.10.9、pywin32 311、OCP 7.9.3.1、NumPy 1.26.4、Shapely 2.1.2。脚本以 Python 断言执行检查，使用普通模式。运行命令的工作目录为本文件所在目录，输出放在发布包以外的新目录。复算 STEP 和 BRep 可以独立于 SolidWorks 执行。

### 1. 从总装提取或使用包内输入

[extract.py](extract.py) 先查总装版本，再读局部几何、写出 BRep 和逐面证据，按源参数区间读取标识的样条数据。下面以 PowerShell 和个人文档目录举例，按本机位置修改总装路径。

```powershell
$out = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'OpenArm-review-01'
python -B -X utf8 extract.py 'D:\CAD\OpenArm_2.0.STEP' "$out\source"
```

`build.py` 使用已随包提供的输入和本次推导。若只复算发布件，直接执行第 4 步，先将 `01`、`06`、`07` 目录复制到 `$out`。对新版上游文件应重新确认零件定义、面号、孔轴和几何计划。这些案例脚本体现已经作出的工程判断，新形状需要重新推导。

### 2. 从空白文档生成

启动一个独立、空白的 SolidWorks 会话。通过第一行命令找到该实例的数字 ID，填入 `$swProcess`。脚本从运行对象表按实例连接，临时设置草图捕捉、尺寸输入等选项，退出时恢复。程序拒绝覆盖已存在的建模目录。运行时保持专用会话空闲。使用其他模板或版本时需核对基准面名、方程尺寸顺序及 API 返回值。

```powershell
Get-Process SLDWORKS | Select-Object Id,MainWindowTitle
$swProcess = Read-Host 'SolidWorks PID'
python -B -X utf8 build.py $swProcess 07 "$out\07"
python -B -X utf8 build.py $swProcess 06 "$out\06"
python -B -X utf8 build.py $swProcess 01 "$out\01"
```

[build.py](build.py) 保存、关闭、重开和导出，STEP 头的作者统一写为 `OpenArm reconstruction`。[native.py](native.py) 扫描特征和关系，[sketches.py](sketches.py) 提供基准、尺寸和圆角操作。[cover.py](cover.py) 包含公切轮廓、柱和筋、镜像及分体；[wrist.py](wrist.py) 包含开口沉槽、分度和方程实现；[flange.py](flange.py) 与 [rocker.py](rocker.py) 分别定义两件的建模顺序。先理解约束的工程依据，再选用相应函数。

### 3. 单参、组合和扩大试验

```powershell
python -B -X utf8 edits.py $swProcess $out 07 06 01
python -B -X utf8 wall.py $swProcess "$out\01"
```

[edits.py](edits.py) 从刚保存的 SLDPRT 建 `trial.SLDPRT` 副本，逐项修改原生方程。每次从名义值出发，读取实体几何而非只检查输入框，逐次恢复。最后保存副本、关闭、重开并导出。试验副本的哈希保存在恢复审计中，随包交付其 STEP。`wall.py` 额外检查后筋减薄时的面归属。首次失败的历史记录与当前结果区分保存。参数试验覆盖选定位置与组合，未定义全域可编辑极限。

### 4. 名义和恢复两次独立比较

```powershell
foreach ($n in '07','06','01') {
    foreach ($stage in 'reopened','restored') {
        python -B -X utf8 compare.py $n "$out\$n" $stage
    }
}
foreach ($stage in 'reopened','restored') {
    python -B -X utf8 probes.py "$out\01" $stage
    python -B -X utf8 boundary.py "$out\01" $stage
}
```

[compare.py](compare.py) 按体积和质心匹配实体，检查拓扑和正体积，逐体计算两个方向的实体差集与体积守恒。剖面以相同坐标截交，计算闭环、排序面积差和全截线的采样 Hausdorff 距离。面积排序只做数值筛查。两个空剖面跳过，单边缺环或超线返回失败。01 的 X=71.413 会产生复查提示和非零退出码，保留 `issue` 记录。[probes.py](probes.py) 以两组正交射线复算。[boundary.py](boundary.py) 以 0.1 mm 目标间距和端点采样，对每点在对方包围盒近邻的真实裁剪面上求最短距离。记录见[01 仲裁](01/README.md#验收范围)。

### 5. 从几何到工艺评审

单件说明将原型面、尺寸角色、功能、工艺和检测放在同一张表。将选定材料、批量、实刀或模具参数、夹具、误差预算和试验件数据补入[工艺记录](../templates/manufacturing-release.md)。几何样本尚待真实产品图样、装配和生产条件验证。三件均处于设计评审阶段。保形加工与另行改形的量产设计应分版本管理。
