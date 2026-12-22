# 机械零件工程逆向 · Mechanical Reverse Engineering

**从 STEP、STL 或实物追溯零件的功能、尺寸和制造工艺，在 SOLIDWORKS 中重建工程师能直接接手的参数化模型。**

A reusable Codex skill for reconstructing mechanical parts in SOLIDWORKS. Trace dimensions to evidence, test design intent through edits, and assess industrial manufacturing routes. The detailed engineering guides and templates are in Chinese.

[下载 v1.1.0 · Download](https://github.com/sym147007/mechanical-reverse-engineering/releases/download/v1.1.0/mechanical-reverse-engineering-v1.1.0.zip) · [STEP 与 STL 反推](references/geometry-inference.md) · [建模标准](references/solidworks.md) · [02 案例](references/example-02.md) · [English quick start](#english-quick-start)

> **应用范围**　截至 v1.1.0，OpenArm 逐件逆向项目中，只有 **02 相机选配胸甲** 采用了本页展示的机械工程师式原生建模方案。其余零件暂未采用这套完整方案。下文的特征树、改值试验和几何结果均限于 02。案例输入为 STEP，STL 部分提供通用操作方法和独立计算示例。

原型来自 Enactic 开源的 OpenArm 2.0。可以从主项目进入硬件仓库，在 v2 CAD 的 `Hardware / OpenArm 2.0 / Options` 下找到 `OpenArm_2.0_Chest_Cover.STEP`。本项目提供独立重建、推导记录和验证数据。[OpenArm 主项目](https://github.com/enactic/openarm) · [官方硬件与 CAD](https://github.com/enactic/openarm_hardware) · [头部相机装配说明](https://docs.openarm.dev/hardware/openarm-2.0/general/)

## 这套 Skill 能帮工程师判断什么

|工程问题|工作流如何处理|02 中能复查的结果|
|---|---|---|
|两个同轴孔应共享哪些参数？|将属于同一孔段的分面归组，用裁剪区间和孔底区分孔型。两孔共享轴线，各自控制直径与终止条件。|后壳 Ø3.4 穿过 2 mm 台厚，前壳 Ø2.58 盲深 8 mm。[从面号复算](references/geometry-inference.md#02-底角孔逐面复算)|
|改一处尺寸，谁应该跟着变？|先写出变化量和应保持项，再到原生文件分别改值、量测和恢复。|移动顶部轴时两壳的柱、孔和沉槽一起移动。放大前盲孔时后壳保持稳定。[改值记录](assets/example-02/one-variable-tests.json)|
|发现缺料应改哪一笔？|按成形顺序回滚，对照母轮廓、相切、偏置与终止面。|后筋少料 18.012245 mm³，回到后筋母轮廓修正平顶收尾。[上游纠正](references/example-02.md#两次上游纠正)|
|模型几何相符，能否批量制造？|为每组功能面列出工序、刀模、基准、量检具、反证和首件要求。|深腔 R2 的刀柄避让和注塑侧抽仍待实证。[制造审查](references/manufacturing.md)|

## SOLIDWORKS 建模交付标准

工程师打开 `.SLDPRT` 后，应能从功能名找到草图和主尺寸，沿父子关系解释生成过程，并在关闭生成脚本后直接改型。

1. **先定基准和母体。** 对 02，先画纵剖公切轮廓做中面对称拉伸凸台，再用侧向收腰轮廓反侧贯穿切除。外缘 R7.5 后向内抽壳 2 mm，接着生成隔板、筋与开口，在真实接合面分壳。
2. **每张草图完全定义。** 独立量有尺寸和来源，从属切点由相切、重合、同心、对称或原生方程求解。禁止整图固定、锁死从属坐标和用无来源的微调值贴合原型。
3. **按功能组织特征。** 贴壁柱先解真实截面，再拉伸至内壁并镜像。孔、柱、座和槽使用共享布局。检查每个切除的方向、深度和作用体。逐柱复制整壳再反复组合的方案须回查截面与终止条件。
4. **让下一位工程师验证。** 检查特征树、尺寸来源、关键剖面、预留剖面、改值与恢复结果。发现差异时改正最早有证据的错误父项，禁止沿残片一刀一刀修补。

02 从上一候选的 62 个造型及实体操作调整为 34 个，独立移动或复制实体由 16 次降到 0，组合实体由 19 次降到 0。保留 1 次分割、3 次镜像。新模型有 25 张完全定义草图、72 个相切关系和 276 条方程管理器条目。方程简化仍是维护审查项。其他形态的零件依据其功能选用旋转、扫掠、放样、钣金或有工程依据的多实体构造。[详细建模与退回条件](references/solidworks.md) · [原生特征记录](assets/example-02/native-audit.json)

## 从一个编辑任务看建模质量

OpenArm 02 相机选配胸甲有一对颈槽。总开宽为 60 mm，单侧槽宽为 5 mm，槽内壁距中心面 `60/2 − 5 = 25 mm`。如果同时把开宽增加 0.2 mm、槽宽增加 0.1 mm，内壁恰好留在原位。这次联动会漏掉内壁失去约束的故障。

案例把两个参数分别修改。只改开宽，内壁移到 25.1 mm。只改槽宽，内壁移到 24.9 mm。试验结束后恢复原值，保存、关闭、独立重开，再把前后两壳分别与原型互减。[单参试验记录](assets/example-02/one-variable-tests.json) · [恢复差集](assets/example-02/restored-difference.json)

![02 胸甲六向对照，每组左侧为 Enactic STEP，右侧为重建导出。Six orthographic views, original on the left and reconstruction on the right.](assets/example-02/six-views.png)

## 安装与调用

1. 下载上方发布包。解压后把 `mechanical-reverse-engineering` 文件夹放入当前环境的技能目录。项目内可用 `.agents/skills/mechanical-reverse-engineering/`。确认 `SKILL.md` 位于该文件夹第一层。
2. 在能发现该技能的会话中提供源文件和适用的图纸、配对件或装配信息。进行原生建模和改值时，需有可操作的 SOLIDWORKS 环境。
3. 用明确的零件范围和交付目标调用技能。

```text
使用 $mechanical-reverse-engineering 逆向这件壳体。按装配接口反推尺寸，
比较保形 CNC 和注塑路线。建模前登记主剖与留出剖面，重建原生 SLDPRT。
逐体对照，验证改参和恢复重开，列出制造放行还缺哪些证据。
```

## 工程要求与交付物

|工程问题|执行依据|可直接复制的记录|
|---|---|---|
|如何识别格式、提取面与网格、推导母几何和尺寸？|[STEP 与 STL 反推实务](references/geometry-inference.md)|[输入与几何推断记录](assets/templates/geometry-record.md)|
|原型版本、装配基准与尺寸来源如何确定？|[完整工作流](references/workflow.md)|[逐件工程记录](assets/templates/part-record.md)|
|孔、柱、座如何共享轴线，如何让草图完全定义？|[原生建模规范](references/solidworks.md)|[02 的特征和方程](assets/example-02/provenance.md)|
|差集、剖面、积分互相矛盾时如何定位错误？|[验证与异常仲裁](references/verification.md)|[剖面和改值计划](assets/templates/validation-plan.md)|
|工艺受阻时如何换路线，何时具备放行依据？|[传统工业制造与放行](references/manufacturing.md)|[工序与放行记录](assets/templates/manufacturing-release.md)|

采购件仅用于确定接口。制造目标采用 CNC、注塑、压铸等传统工业路线，排除增材制造。发现局部残差时回查第一个有证据的错误父特征，禁止按差集碎片逐块修补。保形复刻与需要改形的量产设计各自保留版本。

## 02 样件的验证范围

可直接审查 [Enactic 原始 STEP](assets/example-02/source.step)、[原生双实体 SLDPRT](assets/example-02/rebuilt.SLDPRT)、[重开 STEP](assets/example-02/reopened.step) 和 [独立交线数据](assets/example-02/independent-sections.json)。

该版有 25 张完全定义草图。十项单参改值及恢复已执行。重开与恢复两轮逐体双向差集均为空。原始比较器保留“待复核”状态，案例记录了体积积分差、肩口近切截面漏环及独立解析复算的端点位移。负向和组合改值、整机装入路径、传统工艺验证及首件放行仍待实证。[案例详解](references/example-02.md)

## English quick start

**Case coverage.** Only part 02, the optional camera chest cover, has been rebuilt using the full engineer-oriented feature strategy in this OpenArm project. Other parts have yet to adopt it. The worked CAD case uses STEP. The STL guide uses a separate numerical example. [Enactic OpenArm](https://github.com/enactic/openarm) · [Original hardware](https://github.com/enactic/openarm_hardware)

The skill connects source faces and mesh regions to driving dimensions, editable sketches, manufacturing operations and verification. The case shows how to share an axis across two covers while keeping hole diameters independent, trace missing material to a parent sketch and check changes that can cancel each other out.

Extract the release ZIP into a skill directory such as `.agents/skills/` in your project. The entry point is `mechanical-reverse-engineering/SKILL.md`. Provide a part, its revision, and any mating components or drawings. Native modeling and edit tests require access to SOLIDWORKS. The included Python utility checks file identity. The agent performs the engineering workflow using available CAD tools.

```text
Use $mechanical-reverse-engineering on this part. Trace each driving dimension
to its source, compare industrial process routes, and plan independent sections
before modeling. Build an editable SOLIDWORKS part, test parameter changes,
then reopen and compare each body. Report evidence gaps for production release.
```

The OpenArm case includes the original STEP, editable reconstruction and measured results. It covers ten one-variable edits. Combined and negative changes, the full installation path and production qualification remain open.

## 校验发布包 · Verify the release

在刚解压的技能目录中运行以下命令。Python 3.10+，仅使用标准库。验证器按清单检查缺失、新增和变化的文件。请使用解压目录，Git 工作区的 `.git` 会被计为额外文件。

Run in the freshly extracted release directory using Python 3.10+.

```sh
python -X utf8 scripts/evidence_manifest.py verify --root . --manifest package-manifest.json
```

## 许可与来源 · License and attribution

本项目整体按 CERN-OHL-S-2.0 发布。OpenArm 硬件原设计来自 Enactic, Inc.，重建过程与修改日期已记录。[许可全文](LICENSE.txt) · [署名及修改记录](NOTICE.md) · [上游硬件项目](https://github.com/enactic/openarm_hardware)
