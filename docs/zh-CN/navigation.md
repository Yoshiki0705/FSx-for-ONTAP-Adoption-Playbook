# 导航指南

---

## 结论

入口有三个。**如果是初次访问，请从[从自己的环境查找](#从自己的环境查找)开始。** 选择配置特征即可确定阅读顺序。

若按项目进展查找，使用 `playbooks/`；若从关注点查找，使用 `domains/`。两条路径都会到达同一批笔记。当存在多个选项而难以决定时，请从 `reference/decision-trees/` 开始。

---

## 从哪里开始读

```mermaid
graph TD
    Q{想了解什么} --> A[判断能否迁移]
    Q --> B[了解某个阶段的推进方法]
    Q --> C[调研某个技术关注点]
    Q --> D[与其他选项比较]
    Q --> E[阅读类似情况的案例]

    A --> A1[reference/decision-trees/]
    B --> B1[playbooks/01-assess … 06-optimize]
    C --> C1[domains/]
    D --> D1[reference/comparison/]
    E --> E1[case-studies/]
```

---

## 从自己的环境查找

上面的分支从"想了解什么"开始。若想按**"以我的配置该读哪里"**查找，请使用此表。左侧是自身环境的特征，右侧是阅读顺序。

| 自身环境的特征 | 先读 | 再读 |
|---|---|---|
| 迁移源是 ONTAP（本地 / 其他云） | [迁移方式决策树](../ja/reference/decision-trees/migration-method.md) (日本語) | [评估](../en/playbooks/01-assess/) → [设计](../en/playbooks/02-design/) (English) |
| 迁移源是 Windows 文件服务器（要求保留 SMB / NTFS ACL） | [迁移方式决策树](../ja/reference/decision-trees/migration-method.md) (日本語) | [多协议与身份](../en/domains/multiprotocol-identity/) (English) |
| 迁移源是非 ONTAP 的 NAS | [迁移方式决策树](../ja/reference/decision-trees/migration-method.md) (日本語) | [评估](../en/playbooks/01-assess/) (English) |
| 对同一份数据同时使用 NFS 和 SMB | [安全样式决定权限评估模型](../en/domains/multiprotocol-identity/notes/security-style-and-permission-evaluation.md) (English) | [安全与治理](../en/domains/security-governance/) (English) |
| **想让已在提供 SMB 的卷也能从 NFS 访问** | [给已在提供 SMB 的卷加上 NFS 不需要克隆](../en/domains/multiprotocol-identity/notes/adding-a-protocol-does-not-need-a-clone.md) (English) | [安全样式决定权限评估模型](../en/domains/multiprotocol-identity/notes/security-style-and-permission-evaluation.md) (English) |
| **想从 NFS 侧确认权限，或查明拒绝的原因** | [NFS 侧看到的权限表现与实际结果不一致](../en/domains/multiprotocol-identity/notes/nfs-side-view-does-not-explain-ntfs-denials.md) (English) | [安全样式决定权限评估模型](../en/domains/multiprotocol-identity/notes/security-style-and-permission-evaluation.md) (English) |
| 以 Active Directory 集成为前提 | [多协议与身份](../en/domains/multiprotocol-identity/) (English) | [设计](../en/playbooks/02-design/) (English) |
| 想设计 SMB 用户管理与审计 | [SMB 用户管理与审计决策树](../en/reference/decision-trees/smb-identity-and-audit.md) (English) | [多协议与身份](../en/domains/multiprotocol-identity/) (English) |
| SMB 突然无法提供服务 | [无法提供 SMB 的 SVM](../en/domains/multiprotocol-identity/notes/smb-service-lost-on-cifs-server-delete.md) (English) | [SMB 用户管理与审计决策树](../en/reference/decision-trees/smb-identity-and-audit.md) (English) |
| 想启用审计日志 / 想清理本地用户 | [审计目标耗尽会中断访问](../en/domains/security-governance/notes/audit-log-space-and-client-access.md) (English) | [不存在最后登录属性](../en/domains/multiprotocol-identity/notes/local-user-inventory-without-last-logon.md) (English) |
| 全新构建（无迁移源） | [设计](../en/playbooks/02-design/) (English) | [构建](../en/playbooks/04-build/) → [运维](../en/playbooks/05-operate/) (English) |
| **拿不准 Amazon EFS 是否够用还是需要 FSx for ONTAP** | [选择哪种 AWS 文件存储的决策树](../ja/reference/decision-trees/file-storage-selection.md) (日本語) | [文件存储选项比较](../ja/reference/comparison/file-storage-options.md) (日本語) |
| **通过 iSCSI / NVMe-oF 提供块存储** | [块协议与布局决策树](../ja/reference/decision-trees/block-protocol-and-layout.md) (日本語) | [块存储](../en/domains/block-storage/) (English) |
| **拿不准该用块存储还是 Amazon EBS 就够** | [块存储选项比较](../ja/reference/comparison/block-storage-options.md) (日本語) | [共享块改变设计的条件](../en/domains/block-storage/notes/when-shared-block-changes-the-design.md) (English) |
| **想与现有 Amazon EBS 构成的费用作比较** | [EBS 不再更便宜的分界不是台数而是同一份数据的副本数](../en/domains/block-storage/notes/when-ebs-stops-being-the-cheaper-answer.md) (English) | [30 分钟跑起块存储的步骤](../en/domains/block-storage/quickstart.md) (English) |
| **想在不影响生产的前提下用文件或 S3 API 分析块（LUN）上的数据** | [LUN 的内容不会出现在文件协议上](../en/domains/block-storage/notes/lun-contents-do-not-reach-file-protocols.md) (English) | [把块数据搬成文件的路径比较](../ja/reference/comparison/block-to-file-routes.md) (日本語) |
| **想把卷迁到另一个 SVM / 想确认 FlexClone 能否迁移** | [`volume rehost` 改变的只是所属 SVM，内容不变](../en/domains/block-storage/notes/volume-rehost-changes-ownership-not-contents.md) (English) | [把块数据搬成文件的路径比较](../ja/reference/comparison/block-to-file-routes.md) (日本語) |
| **实测吞吐低于预期** | [判定手上的吞吐数值究竟测了什么](../ja/reference/decision-trees/measured-throughput-triage.md) (日本語) | [提升吞吐的手段比较](../ja/reference/comparison/throughput-levers.md) (日本語) |
| 已在运行，希望优化性能 | [性能](../en/domains/performance/) (English) | [优化](../en/playbooks/06-optimize/) (English) |
| 已在运行，希望重新审视成本 | [成本](../en/domains/cost/) (English) | [优化](../en/playbooks/06-optimize/) (English) |
| **迁移源无法使用非活动数据报告（IDR），但需要估算迁移目标的 SSD 容量和分层比例** | [FSx for ONTAP 的 IDR 只报告 none 策略的卷，以及源端无法测量时的估算方法](../ja/playbooks/01-assess/notes/tiering-ratio-sizing-without-source-idr.md) (日本語) | [分层策略比较](../ja/reference/comparison/tiering-policies.md) (日本語) |
| **希望决定如何搭建监控** | [监控路径决策树](../ja/reference/decision-trees/observability-route.md) (日本語) | [可观测性](../en/domains/observability/) (English) |
| **想从自己所属行业出发，弄清该决定什么** | [行业资源图 — 阅读顺序](../ja/reference/industry-resource-map.md#業種から入ったときの読む順序) (日本語) | [行业索引](../ja/reference/industry-resource-map.md#業種別索引) (日本語) |
| **想从自己的工作负载出发，决定先读哪些笔记** | [按工作负载的入口地图](../en/reference/workload-entry-map.md) (English) | [按工作负载的入口](../en/reference/workload-entry-map.md#entry-points-by-workload) (English) |
| **想将已在使用的产品与 FSx for ONTAP 组合** | [按课题划分的 ISV / SaaS 解决方案图](../en/reference/isv-solution-map.md) (English) | [未满足收录标准的候选](../en/reference/isv-solution-map.md#candidates-that-did-not-meet-the-bar) (English) |
| 想确认设计是否触及上限值 | [上限值与配额](../ja/reference/limits/) | [设计](../en/playbooks/02-design/) (English) |
| 想通过 S3 API 或分析平台访问 | [FSx for ONTAP S3 AP 的前提条件](../ja/domains/data-utilization/notes/s3-access-point-constraints.md) (日本語) | [访问点策略的写法](../en/domains/security-governance/notes/access-point-authorization-layers.md) (English) |
| **想在不关心归档数据位置与资源的情况下运维（Archiveless）** | [用途与集成对象说明（归档处理）](../ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md) (日本語), [导入文件的所有者、ACL 与审计（导入处理）](../en/domains/security-governance/notes/access-point-authorization-layers.md#owner-acl-and-audit-for-files-created-by-ingest-copyobject) | [archive-verify-delete（可复用代码）](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/tree/main/solutions/data-lifecycle/archive-verify-delete) |
| **想把访问频率低的文件移到 S3 Glacier 类存储，并从卷中移除** | [移到 S3 Glacier 类并移除的用途与集成对象](../ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md) (日本語) | [移到归档类存储的机制比较](../ja/reference/comparison/archive-tiering-library-options.md) (日本語) |
| **想把 S3 数据导入卷，并确认文件从目标目录获得哪些权限** | [导入文件的所有者、ACL 与审计](../en/domains/security-governance/notes/access-point-authorization-layers.md#owner-acl-and-audit-for-files-created-by-ingest-copyobject) (English) | [移到 S3 Glacier 类并移除的用途与集成对象](../ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md) (日本語) |
| 想存放 AI / ML 训练数据并按实验分支 | [训练数据集版本与实验分支的约束](../ja/domains/data-utilization/notes/dataset-versions-and-experiment-branches.md) (日本語) | [分发实验分支时要约束的三个对象](../ja/domains/security-governance/notes/self-service-without-storage-admin.md) (日本語) |

关于上述链接，有两点需要了解。

| 标记 | 应有的预期 |
|---|---|
| **(日本語)** / **(English)** | 尚无中文版。深入的材料仅存在于日语和英语中。URL、命令和产品术语与语言无关 |
| `reference/` 链接，无标记 | 日语和英语并列于同一文件中，可直接阅读 |

欢迎通过 [Issue](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/issues) 提出翻译请求。

**无论哪一行，都不要将读到的内容直接应用于生产环境。** 请确认每条笔记的 `evidence` 等级，并走完[投入生产环境前的确认](evidence-policy.md#投入生产环境前的确认)步骤。

---

## 生命周期轴 — `playbooks/`

沿项目进展的入口。上一阶段的产出即下一阶段的输入。链接指向英语版。

| # | 模块 | 主要产出 | 再读 |
|---|---|---|---|
| 01 | [评估](../en/playbooks/01-assess/) | 现状清单、约束列表 | 02 设计 |
| 02 | [设计](../en/playbooks/02-design/) | 配置决策、确定不可逆项 | 03 迁移 |
| 03 | [迁移](../en/playbooks/03-migrate/) | 迁移计划、切换步骤、回滚步骤 | 04 构建 |
| 04 | [构建](../en/playbooks/04-build/) | IaC、自动化、构建后验证 | 05 运维 |
| 05 | [运维](../en/playbooks/05-operate/) | 监控设计、Runbook | 06 优化 |
| 06 | [优化](../en/playbooks/06-optimize/) | 性能与成本的改善结果 | — |

---

## 主题轴 — `domains/`

从关注点查找的入口。贯穿各生命周期阶段被引用。链接指向英语版。

| 模块 | 典型问题 |
|---|---|
| [数据保护](../en/domains/data-protection/) | 如何设计 Snapshot / 是否真的能恢复 |
| [数据利用](../en/domains/data-utilization/) | 能否在不增加副本的前提下用于分析和 AI |
| [安全与治理](../en/domains/security-governance/) | 如何设计加密、审计与权限 |
| [性能](../en/domains/performance/) | 吞吐量在哪里决定、在哪里被共享 |
| [成本](../en/domains/cost/) | 估算与实测为何出现偏差 |
| [多协议与身份](../en/domains/multiprotocol-identity/) | NFS 与 SMB 的权限为何不一致 |
| [块存储](../en/domains/block-storage/) | 以 iSCSI / NVMe-oF 提供 LUN 时，哪些条件已经先被决定 |
| [可观测性](../en/domains/observability/) | 通过哪条路径监控 / 数据可以存放在哪里 |

---

## 横向参考 — `reference/`

日语与英语并列于同一文件中。

| 目录 | 使用场景 |
|---|---|
| [决策树](../ja/reference/decision-trees/) | 存在多个选项，需要决定选哪一个 |
| [比较矩阵](../ja/reference/comparison/) | 需要梳理与其他选项之间的取舍 |
| [上限值与配额](../ja/reference/limits/) | 需要确认设计不会触及上限 |
| [术语表](../ja/reference/glossary/) | 需要确认 ONTAP / AWS 术语的定义 |

## 实践工作坊的实施 — `workshop-studio/`

| 目录 | 使用场景 |
|---|---|
| [`workshop-studio/`](../ja/workshop-studio/) | 将 AWS Workshop Studio 公开研讨会压缩到活动实际时长内所需的实测耗时与模块取舍 (日本語) |

---

## 案例 — `case-studies/`

[Case Studies](../en/case-studies/) 将技术支持现场获得的知识作为**一般化的教训**收录。其中不包含任何企业名称、组织名称、真实标识符，也不包含可识别组织的配置。

案例按以下格式撰写。

| 章节 | 内容 |
|---|---|
| 情况 | 仅行业与规模区间（例如：制造业 / 数百 TB 规模） |
| 课题 | 问题出在哪里 |
| 考虑过的选项 | 未采纳的方案及其原因 |
| 判断 | 选择了什么，基于什么理由 |
| 结果 | 实际发生了什么（包括与预期不符之处） |
| 可一般化的教训 | 可迁移到其他环境的部分 |

---

## 如何解读知识的可信度

每条笔记的 frontmatter 都带有 `evidence` 等级。**未确认该等级前请勿引用。**

| 等级 | 一句话说明 |
|---|---|
| `verified` | 作者已在所述环境中复现 |
| `documented` | 官方文档中有记载 |
| `field-observation` | 仅观测过一次，未确认可复现。不可一般化 |
| `hypothesis` | 未经验证的推断 |

详情请参阅[知识分类政策](evidence-policy.md)。

---

## 常见误解

| 误解 | 实际情况 |
|---|---|
| `playbooks/` 与 `domains/` 持有不同的信息 | 它们从两个轴引用同一批笔记。不是重复，而是多条通路 |
| 数值可以直接用于自己的环境 | 数值与其测量环境成对。条件不同就需要重新验证 |
| 案例中会写明具体配置 | 已刻意抽象化。不会写入可识别组织的信息 |
| 上限值始终是最新的 | `reference/limits/` 的条目附有验证日期。日期较旧的项目请重新确认 |

---

## 相关文档

- [知识分类政策](evidence-policy.md)
- [CONTRIBUTING.md](../../CONTRIBUTING.md) — 写作规约
- [AGENTS.md](../../AGENTS.md) — 面向 AI 代理的规约
- [llms.txt](../../llms.txt) — 面向 LLM 的仓库地图

---

<!-- lang-switcher:start -->
🌐 [日本語](../ja/navigation.md) | [English](../en/navigation.md) | [한국어](../ko/navigation.md) | [简体中文](navigation.md) | [繁體中文](../zh-TW/navigation.md) | [Français](../fr/navigation.md) | [Deutsch](../de/navigation.md) | [Español](../es/navigation.md) | [🏠 仓库首页](README.md)
<!-- lang-switcher:end -->
