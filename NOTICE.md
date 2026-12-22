# Source and modification notice · 来源与修改记录

SPDX-License-Identifier: CERN-OHL-S-2.0

**OpenArm Hardware**  
Copyright 2025 Enactic, Inc.  
[Upstream hardware and CAD distribution](https://github.com/enactic/openarm_hardware/tree/eefc9fa5509562e5e4d630db9a52027afdbc6af1) · [OpenArm 2.0 CAD](https://drive.google.com/drive/folders/14RM-fIPml0HTMnt2zcTXjNxJj9s2R_mG?usp=sharing) · [Assembly documentation](https://docs.openarm.dev/hardware/openarm-2.0/general/)

**Mechanical Reverse Engineering · 机械零件工程逆向**  
Source Location: https://github.com/sym147007/mechanical-reverse-engineering

2026-12-14 — The project reconstructed the OpenArm 2.0 optional camera chest cover as a native two-body SOLIDWORKS part from the Options STEP. Changes include a new parametric feature history, shared interface dimensions, tangent profiles and editable equations. The original STEP is preserved as `assets/example-02/source.step`. The reconstructed design is supplied in its editable form as `assets/example-02/rebuilt.SLDPRT`, with `reopened.step` and `restored.step` for comparison in other CAD systems. See the [case study](references/example-02.md) for interfaces, assembly order, changes and verification limits.

2026-12-22 — sym147007 packaged this reconstruction with the workflow, templates, evidence checker, diagrams and review records as a public skill. This publication distributes the combined work under the [CERN Open Hardware Licence Version 2 – Strongly Reciprocal](LICENSE.txt). Retain this notice and the licence with redistributed source. The warranty disclaimer and liability terms appear in section 6 of the licence.

2026 年 12 月 14 日，项目以 Enactic 的 OpenArm 2.0 相机选配胸甲 STEP 为依据，重新建立双实体参数化特征树、共享接口尺寸和相切轮廓。2026 年 12 月 22 日，sym147007 将原始 STEP、可编辑零件、中性格式、复核数据与工程逆向工作流一并发布。来源和文件对应关系见[示例资产索引](assets/example-02/provenance.md)。

2026-12-22 — Version 1.1.0 documents SolidWorks handoff criteria, STEP and STL inference, and the scope of the single OpenArm case. It adds a face-level calculation and a geometry record template. [Enactic OpenArm](https://github.com/enactic/openarm) · [OpenArm Hardware](https://github.com/enactic/openarm_hardware)

2026-12-22 — Version 1.1.1 publishes the full twelve-stage workflow, decision criteria, handoff requirements and measured scope of the OpenArm 02 case directly in the repository README.

2026-12-22 — Version 1.2.0 adds native SOLIDWORKS reconstructions of `chest_cover`, `J7_A` and `J7_E` derived from Enactic OpenArm 2.0. The [case directory](assets/openarm/README.md) contains the extracted source geometry, editable parts, STEP exports, assembly extraction and modelling scripts, edit trials, section records and manufacturing analyses. The screenshots show local SOLIDWORKS sessions. Artwork on the chest covers comes from the upstream design. The three new cases use the main assembly, while 02 uses the optional camera STEP. [Source and licence](LICENSE.txt)

2026-12-22 — Version 1.3.0 adds the B1 motor cap and B2 stadium cap from each of Enactic’s `end-efector_cover_4310` and `end-efector_cover_4310_mir` definitions. The [cap study](assets/openarm/caps.md) covers the extracted two-body subsets, editable SOLIDWORKS feature history, native screenshots, dimensional reasoning, manufacturing review and verification. These files cover only the end caps. The original authorship and project licence above apply.
