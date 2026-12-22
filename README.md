# 机械零件工程逆向 · Mechanical Reverse Engineering

**从 STEP、STL 或实物追溯零件的功能、尺寸和制造工艺，在 SOLIDWORKS 中重建工程师能直接接手的参数化模型。**

A reusable Codex skill for reconstructing mechanical parts in SOLIDWORKS. Trace dimensions to evidence, test design intent through edits, and assess industrial manufacturing routes. The detailed engineering guides and templates are in Chinese.

[下载 v1.0.0 · Download](https://github.com/sym147007/mechanical-reverse-engineering/releases/download/v1.0.0/mechanical-reverse-engineering-v1.0.0.zip) · [工作流](references/workflow.md) · [02 案例](references/example-02.md) · [English quick start](#english-quick-start)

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
|原型版本、装配基准与尺寸来源如何确定？|[完整工作流](references/workflow.md)|[逐件工程记录](assets/templates/part-record.md)|
|孔、柱、座如何共享轴线，如何让草图完全定义？|[原生建模规范](references/solidworks.md)|[02 的特征和方程](assets/example-02/provenance.md)|
|差集、剖面、积分互相矛盾时如何定位错误？|[验证与异常仲裁](references/verification.md)|[剖面和改值计划](assets/templates/validation-plan.md)|
|工艺受阻时如何换路线，何时具备放行依据？|[传统工业制造与放行](references/manufacturing.md)|[工序与放行记录](assets/templates/manufacturing-release.md)|

采购件仅用于确定接口。制造目标采用 CNC、注塑、压铸等传统工业路线，排除增材制造。发现局部残差时回查第一个有证据的错误父特征，禁止按差集碎片逐块修补。保形复刻与需要改形的量产设计各自保留版本。

## 02 样件的验证范围

可直接审查 [Enactic 原始 STEP](assets/example-02/source.step)、[原生双实体 SLDPRT](assets/example-02/rebuilt.SLDPRT)、[重开 STEP](assets/example-02/reopened.step) 和 [独立交线数据](assets/example-02/independent-sections.json)。

该版有 25 张完全定义草图。十项单参改值及恢复已执行。重开与恢复两轮逐体双向差集均为空。原始比较器保留“待复核”状态，案例记录了体积积分差、肩口近切截面漏环及独立解析复算的端点位移。负向和组合改值、整机装入路径、传统工艺验证及首件放行仍待实证。[案例详解](references/example-02.md)

## English quick start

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
