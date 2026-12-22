# 02 示例来源与资产索引

样本来自用户本机 OpenArm 逐件逆向复核项目中的“02 相机选配胸甲工程重建”。源文件标识为 OpenArm 2.0 Options / OpenArm_2.0_Chest_Cover.STEP，原型记录命名 OpenArm_2.0_Chest_Cover_Opt。原项目将上游归属记录为 Enactic OpenArm。资产保留各自来源及上游权利归属。

此次复制保持二进制与 JSON 原样，全部文件的长度和 SHA-256 见技能根目录 `package-manifest.json`。原始 JSON 中的历史路径仅用于解释当时执行环境，当前包内定位按下表。案例结论、时间与局限见 [02 工作案例](../../references/example-02.md)。

|包内文件|原项目相对来源|用途|
|---|---|---|
|[source.step](source.step)|上游资料的 Hardware/OpenArm 2.0/Options/OpenArm_2.0_Chest_Cover.STEP|原始独立选配源|
|[source.brep](source.brep)|原型/02.brep|历史差集的实际比较输入|
|[source-faces.json](source-faces.json)|原型/02.json|源 STEP 哈希及逐面测量|
|[rebuilt.SLDPRT](rebuilt.SLDPRT)|试建/02/工程重建/02_相机选配胸甲_工程重建.SLDPRT|可编辑双壳原生零件|
|[reopened.step](reopened.step)|试建/02/工程重建/02_相机选配胸甲_工程重建.STEP|独立重开后的比较导出|
|[restored.step](restored.step)|试建/02/工程重建/恢复试验.STEP|十项试验恢复后导出|
|[native-audit.json](native-audit.json)|试建/02/工程重建/02_相机选配胸甲_工程重建.json|特征、模型哈希与原生状态|
|[sketch-constraints.json](sketch-constraints.json)|试建/02/工程重建/草图约束实测.json|草图及原生几何关系|
|[equations.json](equations.json)|试建/02/工程重建/原生方程.json|全局变量和尺寸方程|
|[one-variable-tests.json](one-variable-tests.json)|试建/02/工程重建/单参复核.json|单变量与恢复记录|
|[nominal-difference.json](nominal-difference.json)|试建/02/工程重建/差集.json|名义逐体有向差集|
|[restored-difference.json](restored-difference.json)|试建/02/工程重建/恢复差集.json|恢复逐体有向差集|
|[main-sections.json](main-sections.json)|试建/02/工程重建/剖面复核.json|49 处平面布尔原始结果|
|[independent-sections.json](independent-sections.json)|试建/02/工程重建/独立交线复核.json|独立交线、面域及分析重组|
|[skeleton-difference.json](skeleton-difference.json)|试建/02/工程重建/内骨架复核.json|改正母轮廓后的内骨架阶段对照|
|[first-coupling-failure.json](first-coupling-failure.json)|试建/02/工程重建/首轮联动诊断/差集.json|母弧不一致时的失败记录|
|[six-views.png](six-views.png)|试建/02/工程重建/六视图.png|既有六向可视化对照|

示例覆盖选定的输入、最终模型和复核记录。项目的阶段中间体、工装、配对件、完整总装和现场制造证据需在相应工程任务中取得。原生模型使用时先复制为工作件，核对当前 SolidWorks 的兼容性、配置、引用和重建状态，再执行新的验证。
