# Amazon FSx for NetApp ONTAP — Adoption Playbook

这是一套知识集，用于判断是否采用 FSx for ONTAP，以及如何配置、迁移和运维。每条知识都会写明测量所用的环境和证据等级（[知识分类政策](evidence-policy.md)）。

## 目标读者

- 判断是否采用 FSx for ONTAP 以及如何配置的架构师
- 规划迁移、构建和投产的实施人员
- 投产后管理性能、保护、安全与成本的运维人员

## 不包含的范围

本仓库不代替以下工作或判断：

- 制定合同条件或办理签约
- 解释许可条款
- 提供价格或正式报价
- 从 SaaS 文件共享服务迁移的操作步骤
- 针对具体环境的采用或采购决策
- 最终的法律、合规或监管判断

本仓库涵盖基于公开资料的判断依据，以及构建者的观察和设计观点。观察和观点与文档化的事实分开撰写。

## 翻译状态

![docs](https://img.shields.io/badge/docs-lint%20passing-brightgreen) ![i18n](https://img.shields.io/badge/i18n-Tier%201%3A%208%20languages-blue) ![license](https://img.shields.io/badge/license-MIT-blue) ![region](https://img.shields.io/badge/verified-ap--northeast--1-blue)

Tier 1 首次访问指南提供 8 种语言。Tier 2 模块枢纽提供日语与 English。`notes/` 和 `checklists/` 正文以日语为主，部分已有 English 译文。技术准确性以日语版为准。

## 投产前确认

- [投产前评审](../ja/playbooks/04-build/checklists/pre-production-review.md) (日本語) — 不可逆设置与投产前应实际验证的项目
- [静态加密自动启用，传输中加密的条件因方式而异](../ja/domains/security-governance/notes/what-the-platform-gives-and-what-stays-yours.md) (日本語) — 传输中加密与审计的责任边界

## 开始使用

| 你想做的事 | 指南 | 预计时间 |
|---|---|---|
| 判断 FSx for ONTAP 是否适合该工作负载 | [选择 AWS 文件存储服务](../ja/reference/decision-trees/file-storage-selection.md) (日本語) | 10 分钟 |
| 了解如何浏览本仓库 | [导航指南](navigation.md) | 3 分钟 |
| 了解如何判读知识的可信度 | [知识分类政策](evidence-policy.md) | 5 分钟 |

<details>
<summary><strong>更多入口</strong></summary>

| 情况 | 入口 |
|---|---|
| 选择迁移方式 | [迁移方式决策树](../ja/reference/decision-trees/migration-method.md) (日本語) |
| 查看上限值与配额 | [上限值与配额](../ja/reference/limits/) |
| 比较选项的权衡 | [比较矩阵](../ja/reference/comparison/) (日本語) |
| 从行业开始 | [行业资源地图](../ja/reference/industry-resource-map.md#業種から入ったときの読む順序) (日本語) |
| 从工作负载开始 | [按工作负载的入口地图](../en/reference/workload-entry-map.md) (English) |
| 查找性能实测结果在哪个仓库的哪份文档中 | [性能实测位置地图](../en/reference/performance-evidence-map.md) (English) |
| 贡献知识 | [CONTRIBUTING.md](../../CONTRIBUTING.md) |

</details>

> **阅读方式**：文件存储决策树的设计是，一旦判断 FSx for ONTAP 不适合，即可停止阅读。
> 各模块 README 列出该模块回答的问题及相应笔记。尚无答案的问题标记为 `_未追加_`（日语，意为“尚未添加”）。

<details>
<summary><strong>按症状查找与现有内容</strong></summary>

### 从症状入手的方法

**当起点是正在发生的事情而非想做的事情时使用。** 完整内容见[决策树索引](../ja/reference/decision-trees/) (日本語) 和 [比较索引](../ja/reference/comparison/) (日本語)。

| 正在发生的事情 | 前往 |
|---|---|
| **账单高于预期** | [cost-higher-than-expected.md](../ja/reference/decision-trees/cost-higher-than-expected.md) (日本語) — 首个分支是按预留计费还是按消耗计费 |
| **吞吐量上不去** | [measured-throughput-triage.md](../ja/reference/decision-trees/measured-throughput-triage.md) (日本語) — 命中了四处上限中的哪一个 |
| **想改配置但不知顺序** | [what-to-change-and-in-what-order.md](../ja/reference/decision-trees/what-to-change-and-in-what-order.md) (日本語) — 按可回退的顺序，而非按效果大小 |
| **模板成功了但配置没完成** | [where-a-setting-is-created.md](../ja/reference/decision-trees/where-a-setting-is-created.md) (日本語) — AWS API 能创建的与只存在于 ONTAP 侧的 |
| **经 S3 接入点的请求被拒绝** | [access-point-authorization.md](../ja/reference/decision-trees/access-point-authorization.md) (日本語) — 从症状反推被哪一层拒绝 |
| **想限制访问但手段太多** | [access-restriction-options.md](../ja/reference/comparison/access-restriction-options.md) (日本語) — 这些手段并不处于同一层 |
| **盘点得到的值无法用于判断** | [inventory-sources.md](../ja/reference/comparison/inventory-sources.md) (日本語) — 由配置信息生成的清单与实际不一致 |
| **尚未决定如何触及 ONTAP 侧配置** | [ontap-configuration-routes.md](../ja/reference/comparison/ontap-configuration-routes.md) (日本語) — 任何路径都会脱离模板管理 |
| **想降低卷的使用量（把访问频率低的文件迁到 S3 Glacier 系列）** | [Archiveless：把文件迁到 S3 Glacier 系列的归档处理的用途与对接对象](../ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md) (日本語)。从 S3 导入的处理参见[导入文件的所有者、ACL 与审计](../en/domains/security-governance/notes/access-point-authorization-layers.md#owner-acl-and-audit-for-files-created-by-ingest-copyobject) (English)。被移除的文件无法再从原路径打开，因此只适合可以等待恢复的数据 |

---

### 目前可阅读的资料

每篇资料均为「1 个文件 = 1 个议题」，并且必定包含**一次信息的出处**与**在自己环境中确认的步骤**。
正文目前为日语。完整列表连同各自的问题一并整理在各模块的 README 中 —— [生命周期](../ja/playbooks/) / [主题](../ja/domains/) / [参考](../ja/reference/)。

</details>

---

<details>
<summary><strong>🗺️ 双轴导航（点击展开）</strong></summary>

### 生命周期轴 — `playbooks/`

从"我现在处于哪个阶段"出发的入口。

| # | 模块 | 所解答的问题 |
|---|---|---|
| 01 | [`01-assess/`](../en/playbooks/01-assess/) | 现有 NAS 上有什么，什么会成为迁移的约束 |
| 02 | [`02-design/`](../en/playbooks/02-design/) | 选择哪种配置、容量、吞吐量与保护方式 |
| 03 | [`03-migrate/`](../en/playbooks/03-migrate/) | 采用哪种方式、如何切换、如何回滚 |
| 04 | [`04-build/`](../en/playbooks/04-build/) | 如何组织 IaC、自动化与可复现的构建 |
| 05 | [`05-operate/`](../en/playbooks/05-operate/) | 如何运转监控、容量、故障响应与变更管理 |
| 06 | [`06-optimize/`](../en/playbooks/06-optimize/) | 性能与成本要调优到什么程度 |

### 主题轴 — `domains/`

从"我要研究这个议题"出发的入口。跨生命周期被引用。

| 模块 | 所解答的问题 |
|---|---|
| [`data-protection/`](../en/domains/data-protection/) | Snapshot / SnapMirror / SnapLock / 备份与勒索软件应对 |
| [`data-utilization/`](../en/domains/data-utilization/) | 分析、AI/RAG、经由 S3 API 的数据利用 |
| [`security-governance/`](../en/domains/security-governance/) | 加密、审计、权限设计、合规议题的思考方式 |
| [`performance/`](../en/domains/performance/) | 吞吐量设计、延迟、缓存、共享带宽 |
| [`cost/`](../en/domains/cost/) | 容量、分层，以及估算与实测之间的差异 |
| [`multiprotocol-identity/`](../en/domains/multiprotocol-identity/) | NFS / SMB 共存、Active Directory 集成、ID 映射 |
| [`block-storage/`](../en/domains/block-storage/) | iSCSI / NVMe-oF、LUN 布局、多路径、容量计算方式 |
| [`observability/`](../en/domains/observability/) | 监控路径的选择、Harvest / Prometheus、数据存放地 |
| [`client-access/`](../en/domains/client-access/) | 从 Windows / WSL2 / Mac 终端的到达路径、挂载、终端侧凭证 |

### 横向参考 — `reference/`

| 目录 | 内容 |
|---|---|
| [`decision-trees/`](../ja/reference/decision-trees/) | 选择流程图（迁移方式、保护方式、协议） |
| [`comparison/`](../ja/reference/comparison/) | 选项比较矩阵（对称地列出权衡） |
| [`limits/`](../ja/reference/limits/) | 上限与配额，附出处与验证日期 |
| [`glossary/`](../ja/reference/glossary/) | ONTAP / AWS 术语定义 |

### 实践工作坊的实施 — `workshop-studio/`

| 目录 | 内容 |
|---|---|
| [`workshop-studio/`](../ja/workshop-studio/) | 将 AWS Workshop Studio 公开研讨会压缩到活动实际时长内所需的实测耗时与模块取舍 (日本語) |

</details>

<details>
<summary><strong>📁 模块的通用结构（如何扩展）</strong></summary>

`playbooks/` 与 `domains/` 下的每个模块都拥有**相同的内部结构**。新增模块时请复制 `_template/`。

```text
docs/<lang>/{playbooks,domains}/<module>/
├── README.md          # 模块枢纽
├── notes/             # 知识的最小单位。1 个文件 = 1 个议题
│   └── <slug>.md      # 必须包含 YAML frontmatter
└── checklists/        # 现场使用的检查清单
    └── <slug>.md
```

`notes/` 下的每个文件都以 YAML frontmatter 携带元数据，目的是让 AI 代理与网络爬虫能够将其作为结构来解析。

```yaml
---
title: SnapMirror 初始同步吞吐量偏低时的排查
lifecycle: [migrate]          # playbooks 轴的标签
domains: [performance]        # domains 轴的标签
evidence: verified            # verified | documented | field-observation | hypothesis
verified_on: 2026-08-06       # evidence: verified 时必填
ontap_version: 9.17.1P7D1     # 验证时的版本（如适用）
region: ap-northeast-1        # 验证区域（如适用）
lang: zh-CN
---
```

`evidence` 的四个级别用于让读者判断"该记述可以信赖到什么程度"。详情参见[知识分级政策](evidence-policy.md)。

</details>

<details>
<summary><strong>📚 案例的处理方式（匿名化政策）</strong></summary>

`case-studies/` 收录技术支持现场获得的经验，但**绝不包含任何不可公开的信息**。

| 不收录的内容 | 改写为 |
|---|---|
| 企业名、组织名、部门名 | 行业与规模区间（例：制造业 / 数百 TB 规模） |
| 具体主机名、IP、账户 ID | 占位符（`10.0.x.x`、`123456789012`） |
| 原样的架构图 | 抽象到能传达议题的程度 |
| 负责人姓名、评审者姓名 | 基于角色的表述（例：从存储运维的视角） |
| 支持案例编号、内部工单 ID | "已向厂商确认（跟踪中）" |

案例以**一般化的教训**来撰写：问题是什么、如何判断、结果如何。模板位于 [`case-studies/_template/`](../ja/case-studies/_template/)。公开前检查已通过 `make audit` 自动化。

</details>

<details>
<summary><strong>🌐 多语言政策（8 种语言）</strong></summary>

为兼顾翻译成本与时效性，划分为**三个层级**。

| 层级 | 范围 | 语言 |
|---|---|---|
| Tier 1 | 根 `README`、`docs/<lang>/` 的主要指南 | 全部 8 种语言 |
| Tier 2 | 各模块的 `README` | 日本語 + English |
| Tier 3 | `notes/`、`checklists/` 的单个文件 | 日本語（English 可选） |

支持语言：日本語 / English / 한국어 / 简体中文 / 繁體中文 / Français / Deutsch / Español

Tier 1 由 CI 检查**章节结构与数量在各语言间是否一致**（`make i18n-check`）。不翻译的内容：文件路径、命令、徽章 URL、锚点 ID、产品名与技术术语（ONTAP、SnapMirror、FlexCache、SnapLock、S3 Access Point 等）。

</details>

<details>
<summary><strong>🤖 面向 AI 代理 / 爬虫</strong></summary>

本仓库同时面向人类读者与机器读者。

| 文件 | 用途 |
|---|---|
| [`llms.txt`](../../llms.txt) | 面向 LLM 的仓库整体地图（遵循 [llmstxt.org](https://llmstxt.org/)） |
| [`AGENTS.md`](../../AGENTS.md) | 面向编码代理的规约、禁止事项与验证步骤 |
| `notes/*.md` 的 frontmatter | 机器可读的元数据（生命周期 / 主题 / 证据级别 / 验证日期） |
| [`reference/limits/`](../ja/reference/limits/) | 将上限值与出处、验证日期一并结构化 |

**给引用方的提醒**：标记为 `evidence: hypothesis` 或 `field-observation` 的笔记并非已验证的事实。请务必确认 frontmatter 中的 `evidence`。

</details>

<details>
<summary><strong>🔧 贡献与本地验证</strong></summary>

```bash
make help          # 列出可用目标
make lint          # Markdown lint + frontmatter 模式校验
make i18n-check    # Tier 1 文档的跨语言一致性检查
make audit         # 公开前检查（命名 / 中立性 / 个人信息 / 内部 ID）
make links         # 链接失效检查
make all           # 以上全部
```

欢迎提交 Issue / Pull Request。撰写规约见 [CONTRIBUTING.md](../../CONTRIBUTING.md)，知识分级标准见[知识分级政策](evidence-policy.md)。

</details>

---

## 相关仓库

本仓库是 **Hub**，下表中的仓库是 **Spoke**（相关仓库）。**Hub 记录选择哪种配置、哪些操作不可逆、各数值是在什么条件下测得的。Spoke 持有模板、脚本、测量原始数据和部署步骤。** 同一事实放在两处，其中一处会过时，因此这样分工。

**决定使用 FSx for ONTAP 并进入实际构建阶段后，请阅读 Spoke。** 构建之前想确认该配置是否合适时，请回到 Hub。下表根据你的情况指向相应的 Spoke。

**请在部署前阅读所跳转的代码，并固定提交。** 各 Spoke 各自更新，Hub 不保证其内容。Hub 的链接指向默认分支（`main`），因此阅读时与部署时的内容可能不同。请亲自阅读模板和 Lambda 代码，确定要部署的提交，并获取同一提交。Spoke 的模板会以你部署所在账户的权限创建资源（可能包含 IAM 角色）。部署前请确认将创建什么。使用容器镜像的 Spoke，请按其步骤确认镜像的来源。

**Hub 只检查所引用的主张是否仍在被引用处。** Hub 从 Spoke 引用的主张列在[引用索引](../ja/reference/cross-repo-index.md) (日本語)中，检查能代表所引语句的字符串是否仍在被引用的文件里。被引用代码是否安全、正确、可部署，不在检查范围内。

| 你的情况 | 应阅读的 Spoke | Spoke 中有什么 |
|---|---|---|
| **正本在 Amazon S3，以读取为主** | [S3-Burst-on-ONTAP-Files](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files) | 判断是否采用该配置的决策树、Hub 中性能相关内容主要引用的**文件协议实测值**，以及块（iSCSI / NVMe/TCP）和 S3 Access Points 的实测值（[引用索引](../ja/reference/cross-repo-index.md) (日本語)） |
| **通过 S3 接入点提供数据并以无服务器方式处理** | [FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns) | 处理模式的实现、文件系统的运维模式，以及经由 S3 Access Points 的延迟实测值。模式数量以其 README 为准。Archiveless（把文件迁到 S3 Glacier 系列、检查副本并经批准后删除原件的归档处理，以及把 S3 中的对象导入卷的处理）的可复用代码是 [archive-verify-delete](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/tree/main/solutions/data-lifecycle/archive-verify-delete)。使用前，请在 Hub 的[用途与对接对象笔记](../ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md) (日本語)中确认是否适合你的数据 |
| **用于 AI / RAG，并保留原有权限** | [FSx-for-ONTAP-Agentic-Access-Aware-RAG](https://github.com/Yoshiki0705/FSx-for-ONTAP-Agentic-Access-Aware-RAG) | 基于 Amazon Bedrock 与 AWS CDK 的实现。**权限被重建为独立索引，在检索时判定** |
| **汇聚分散的边缘 / IoT 数据后再分析** | [ONTAP-Edge-to-Cloud-AI](https://github.com/Yoshiki0705/ONTAP-Edge-to-Cloud-AI) | 汇聚到 ONTAP 后，经由 S3 接入点使用 Bedrock / Athena / SageMaker。**只涵盖 IoT 特有的内容，存储层请参阅 Hub 的文档。** |
| **勒索软件防护置于哪一层** | [FSx-for-ONTAP-Cyber-Resilience-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-Cyber-Resilience-Patterns) | ONTAP ARP、基于 FPolicy 的事件驱动响应、SnapLock 与 Tamperproof Snapshot 的不可变设置、AWS Backup 的逻辑隔离保管库、基于 FlexClone 与 SnapMirror 的恢复步骤，以及第三方集成 |
| **已确定监控路径** | [FSx-for-ONTAP-Observability-integrations](https://github.com/Yoshiki0705/FSx-for-ONTAP-Observability-integrations) | 把审计日志、EMS 事件和 FPolicy 文件操作转发到监控平台的实现、指标与告警，以及按存储层分类的 S3 Access Points 读取实测值 |
| **接入分析平台** | [FSx-for-ONTAP-Lakehouse-Integrations](https://github.com/Yoshiki0705/FSx-for-ONTAP-Lakehouse-Integrations) | Databricks / Snowflake / Athena / Glue / EMR 集成 |
| **从 VMware 迁移** | [VMware-Migration-EC2-ONTAP](https://github.com/Yoshiki0705/VMware-Migration-EC2-ONTAP) | 迁移到 Amazon EC2 与 FSx for ONTAP |
| **用作 ECS / EKS 容器的数据存储** | [FSx-for-ONTAP-Container-Datastore-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-Container-Datastore-Patterns) | 五种配置及 CloudFormation 模板：ECS on EC2 的 NFS/SMB 挂载、EKS on EC2 的 NetApp Trident 持久卷、Fargate 经由 S3 Access Points。**驱动选择与卷数量上限等通用 ONTAP 知识，请参阅 Hub 的文档。** |
| **数据保留在 FSx for ONTAP 上，现代化应用程序** | [FSx-for-ONTAP-App-Modernization-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-App-Modernization-Patterns) | 在数据保留在 FSx for ONTAP 上的前提下现代化遗留应用程序的模式集（不限定语言）。目前在实际环境中确认过的示例是 1 个 .NET 案例（Windows 上的 .NET Framework 迁到 Linux 上的 .NET，部分无服务器化），提供步骤和 CloudFormation 模板 |
| **从客户端工具（AWS CLI、rclone、Mountpoint for Amazon S3、MCP 客户端等）使用 FSx for ONTAP 的 S3 Access Points** | [FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns) | 各工具的设置步骤、手动检查清单、兼容性矩阵和测量记录。**目前是尚未确认的框架，没有测量值。** S3 Access Points 的规格与上限请参阅 Hub 的文档。 |

**两个步骤的先后顺序重要时，决策树中有说明。** [文件存储决策树](../ja/reference/decision-trees/file-storage-selection.md#この決定木が送り出す先) (日本語)不涵盖终点 5 之后的内容，并写明了移交给 Spoke 决策树的顺序。[容器数据存储决策树](../en/reference/decision-trees/container-datastore-selection.md) (English)同样在确定运行环境和驱动后，移交给持有五种配置的 Spoke。

---

## 免责声明

本仓库为个人整理的技术信息，不代表所属组织的官方立场。
关于治理或合规的记述均为**一般性的设计考量**，而非法务或合规判断。基准测试数值为所载验证环境下的实测结果，不保证等同于通用服务上限，也不保证在生产环境中可复现。

本仓库的日语版为技术正式版本。其他语言为机器辅助译文，发布前未经母语审校；如有出入，以日语版为准。如发现错误，欢迎通过 [Issue](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/issues) 反馈。

## 许可证

MIT — [LICENSE](../../LICENSE)

---

<!-- lang-switcher:start -->
🌐 [日本語](../../README.md) | [English](../en/README.md) | [한국어](../ko/README.md) | [简体中文](README.md) | [繁體中文](../zh-TW/README.md) | [Français](../fr/README.md) | [Deutsch](../de/README.md) | [Español](../es/README.md)
<!-- lang-switcher:end -->
