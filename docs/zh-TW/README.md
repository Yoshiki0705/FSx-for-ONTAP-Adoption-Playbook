# Amazon FSx for NetApp ONTAP — Adoption Playbook

這是一套知識集，用於判斷是否採用 FSx for ONTAP，以及如何設定、遷移與維運。每則知識都會寫明測量所用的環境與證據等級（[知識分類政策](evidence-policy.md)）。

## 目標讀者

- 判斷是否採用 FSx for ONTAP 以及如何組態的架構師
- 規劃遷移、建置與正式上線的實作人員
- 上線後管理效能、保護、安全與成本的營運人員

## 不包含的範圍

本儲存庫不代替以下工作或判斷：

- 制定合約條件或辦理簽約
- 解釋授權條款
- 提供價格或正式報價
- 從 SaaS 檔案共享服務遷移的操作步驟
- 針對特定環境的採用或採購決策
- 最終的法律、法遵或監管判斷

本儲存庫涵蓋以公開資料為依據的判斷資料，以及建置者的觀察與設計觀點。觀察與觀點與文件化的事實分開撰寫。

## 翻譯狀態

![docs](https://img.shields.io/badge/docs-lint%20passing-brightgreen) ![i18n](https://img.shields.io/badge/i18n-Tier%201%3A%208%20languages-blue) ![license](https://img.shields.io/badge/license-MIT-blue) ![region](https://img.shields.io/badge/verified-ap--northeast--1-blue)

Tier 1 首次造訪指南提供 8 種語言。Tier 2 模組樞紐提供日語與 English。`notes/` 和 `checklists/` 正文以日語為主，部分已有 English 譯文。技術準確性以日語版為準。

## 上線前確認

- [上線前審查](../ja/playbooks/04-build/checklists/pre-production-review.md) (日本語) — 不可逆設定與上線前應實際驗證的項目
- [靜態加密自動啟用，傳輸中加密的條件因方式而異](../ja/domains/security-governance/notes/what-the-platform-gives-and-what-stays-yours.md) (日本語) — 傳輸中加密與稽核的責任邊界

## 開始使用

| 你想做的事 | 指南 | 預計時間 |
|---|---|---|
| 判斷 FSx for ONTAP 是否適合該工作負載 | [選擇 AWS 檔案儲存服務](../ja/reference/decision-trees/file-storage-selection.md) (日本語) | 10 分鐘 |
| 了解如何瀏覽本儲存庫 | [導覽指南](navigation.md) | 3 分鐘 |
| 了解如何判讀知識的可信度 | [知識分類政策](evidence-policy.md) | 5 分鐘 |

<details>
<summary><strong>更多入口</strong></summary>

| 情況 | 入口 |
|---|---|
| 選擇遷移方式 | [遷移方式決策樹](../ja/reference/decision-trees/migration-method.md) (日本語) |
| 查看上限值與配額 | [上限值與配額](../ja/reference/limits/) |
| 比較選項的取捨 | [比較矩陣](../ja/reference/comparison/) (日本語) |
| 從產業開始 | [產業資源地圖](../ja/reference/industry-resource-map.md#業種から入ったときの読む順序) (日本語) |
| 從工作負載開始 | [依工作負載的入口地圖](../en/reference/workload-entry-map.md) (English) |
| 查找效能實測結果在哪個儲存庫的哪份文件中 | [效能實測位置地圖](../en/reference/performance-evidence-map.md) (English) |
| 貢獻知識 | [CONTRIBUTING.md](../../CONTRIBUTING.md) |

</details>

> **閱讀方式**：檔案儲存決策樹的設計是，一旦判斷 FSx for ONTAP 不適合，即可停止閱讀。
> 各模組 README 列出該模組回答的問題及對應筆記。尚無答案的問題標記為 `_未追加_`（日語，意為「尚未新增」）。

<details>
<summary><strong>依症狀查找與現有內容</strong></summary>

### 從症狀入手的方法

**當起點是正在發生的事情而非想做的事情時使用。** 完整內容見[決策樹索引](../ja/reference/decision-trees/) (日本語) 和 [比較索引](../ja/reference/comparison/) (日本語)。

| 正在發生的事情 | 前往 |
|---|---|
| **帳單高於預期** | [cost-higher-than-expected.md](../ja/reference/decision-trees/cost-higher-than-expected.md) (日本語) — 首個分支是按預留計費還是按消耗計費 |
| **吞吐量上不去** | [measured-throughput-triage.md](../ja/reference/decision-trees/measured-throughput-triage.md) (日本語) — 命中了四處上限中的哪一個 |
| **想改設定但不知順序** | [what-to-change-and-in-what-order.md](../ja/reference/decision-trees/what-to-change-and-in-what-order.md) (日本語) — 按可回退的順序，而非按效果大小 |
| **範本成功了但設定沒完成** | [where-a-setting-is-created.md](../ja/reference/decision-trees/where-a-setting-is-created.md) (日本語) — AWS API 能建立的與只存在於 ONTAP 側的 |
| **經 S3 存取點的請求被拒絕** | [access-point-authorization.md](../ja/reference/decision-trees/access-point-authorization.md) (日本語) — 從症狀反推被哪一層拒絕 |
| **想限制存取但手段太多** | [access-restriction-options.md](../ja/reference/comparison/access-restriction-options.md) (日本語) — 這些手段並不處於同一層 |
| **盤點得到的值無法用於判斷** | [inventory-sources.md](../ja/reference/comparison/inventory-sources.md) (日本語) — 由設定資訊產生的清單與實際不一致 |
| **尚未決定如何觸及 ONTAP 側設定** | [ontap-configuration-routes.md](../ja/reference/comparison/ontap-configuration-routes.md) (日本語) — 任何路徑都會脫離範本管理 |
| **想降低磁碟區的使用量（把存取頻率低的檔案移到 S3 Glacier 系列）** | [Archiveless：把檔案移到 S3 Glacier 系列的封存處理的用途與對接對象](../ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md) (日本語)。從 S3 匯入的處理請參閱[匯入檔案的擁有者、ACL 與稽核](../en/domains/security-governance/notes/access-point-authorization-layers.md#owner-acl-and-audit-for-files-created-by-ingest-copyobject) (English)。被移除的檔案無法再從原路徑開啟，因此只適合可以等待還原的資料 |

---

### 目前可閱讀的資料

每篇資料均為「1 個檔案 = 1 個議題」，並且必定包含**一次資訊的出處**與**在自己環境中確認的步驟**。
正文目前為日文。完整列表連同各自的問題一併整理在各模組的 README 中 —— [生命週期](../ja/playbooks/) / [主題](../ja/domains/) / [參考](../ja/reference/)。

</details>

---

<details>
<summary><strong>🗺️ 雙軸導覽（點擊展開）</strong></summary>

### 生命週期軸 — `playbooks/`

從「我現在處於哪個階段」出發的入口。

| # | 模組 | 所解答的問題 |
|---|---|---|
| 01 | [`01-assess/`](../en/playbooks/01-assess/) | 現有 NAS 上有什麼，什麼會成為遷移的限制 |
| 02 | [`02-design/`](../en/playbooks/02-design/) | 選擇哪種組態、容量、傳輸量與保護方式 |
| 03 | [`03-migrate/`](../en/playbooks/03-migrate/) | 採用哪種方式、如何切換、如何回復 |
| 04 | [`04-build/`](../en/playbooks/04-build/) | 如何組織 IaC、自動化與可重現的建置 |
| 05 | [`05-operate/`](../en/playbooks/05-operate/) | 如何運作監控、容量、故障應變與變更管理 |
| 06 | [`06-optimize/`](../en/playbooks/06-optimize/) | 效能與成本要調校到什麼程度 |

### 主題軸 — `domains/`

從「我要研究這個議題」出發的入口。跨生命週期被引用。

| 模組 | 所解答的問題 |
|---|---|
| [`data-protection/`](../en/domains/data-protection/) | Snapshot / SnapMirror / SnapLock / 備份與勒索軟體應變 |
| [`data-utilization/`](../en/domains/data-utilization/) | 分析、AI/RAG、經由 S3 API 的資料活用 |
| [`security-governance/`](../en/domains/security-governance/) | 加密、稽核、權限設計、法規議題的思考方式 |
| [`performance/`](../en/domains/performance/) | 傳輸量設計、延遲、快取、共用頻寬 |
| [`cost/`](../en/domains/cost/) | 容量、分層，以及估算與實測之間的落差 |
| [`multiprotocol-identity/`](../en/domains/multiprotocol-identity/) | NFS / SMB 共存、Active Directory 整合、ID 對應 |
| [`block-storage/`](../en/domains/block-storage/) | iSCSI / NVMe-oF、LUN 佈局、多重路徑、容量計算方式 |
| [`observability/`](../en/domains/observability/) | 監控路徑的選擇、Harvest / Prometheus、資料存放地 |
| [`client-access/`](../en/domains/client-access/) | 從 Windows / WSL2 / Mac 終端的到達路徑、掛載、終端側憑證 |

### 橫向參考 — `reference/`

| 目錄 | 內容 |
|---|---|
| [`decision-trees/`](../ja/reference/decision-trees/) | 選擇流程圖（遷移方式、保護方式、協定） |
| [`comparison/`](../ja/reference/comparison/) | 選項比較矩陣（對稱地列出取捨） |
| [`limits/`](../ja/reference/limits/) | 上限與配額，附出處與驗證日期 |
| [`glossary/`](../ja/reference/glossary/) | ONTAP / AWS 術語定義 |

### 實作工作坊的實施 — `workshop-studio/`

| 目錄 | 內容 |
|---|---|
| [`workshop-studio/`](../ja/workshop-studio/) | 將 AWS Workshop Studio 公開研討會壓縮至活動實際時長所需的實測耗時與模組取捨 (日本語) |

</details>

<details>
<summary><strong>📁 模組的通用結構（如何擴充）</strong></summary>

`playbooks/` 與 `domains/` 下的每個模組都擁有**相同的內部結構**。新增模組時請複製 `_template/`。

```text
docs/<lang>/{playbooks,domains}/<module>/
├── README.md          # 模組樞紐
├── notes/             # 知識的最小單位。1 個檔案 = 1 個議題
│   └── <slug>.md      # 必須包含 YAML frontmatter
└── checklists/        # 現場使用的檢查清單
    └── <slug>.md
```

`notes/` 下的每個檔案都以 YAML frontmatter 攜帶中介資料，目的是讓 AI 代理與網路爬蟲能夠將其作為結構來解析。

```yaml
---
title: SnapMirror 初始同步傳輸量偏低時的排查
lifecycle: [migrate]          # playbooks 軸的標籤
domains: [performance]        # domains 軸的標籤
evidence: verified            # verified | documented | field-observation | hypothesis
verified_on: 2026-08-06       # evidence: verified 時必填
ontap_version: 9.17.1P7D1     # 驗證時的版本（如適用）
region: ap-northeast-1        # 驗證區域（如適用）
lang: zh-TW
---
```

`evidence` 的四個級別用於讓讀者判斷「該敘述可以信賴到什麼程度」。詳情參見[知識分級政策](evidence-policy.md)。

</details>

<details>
<summary><strong>📚 案例的處理方式（匿名化政策）</strong></summary>

`case-studies/` 收錄技術支援現場獲得的經驗，但**絕不包含任何不可公開的資訊**。

| 不收錄的內容 | 改寫為 |
|---|---|
| 企業名、組織名、部門名 | 產業與規模區間（例：製造業 / 數百 TB 規模） |
| 具體主機名、IP、帳戶 ID | 佔位符（`10.0.x.x`、`123456789012`） |
| 原樣的架構圖 | 抽象到能傳達議題的程度 |
| 負責人姓名、審閱者姓名 | 基於角色的表述（例：從儲存營運的視角） |
| 支援案例編號、內部工單 ID | 「已向廠商確認（追蹤中）」 |

案例以**一般化的教訓**來撰寫：問題是什麼、如何判斷、結果如何。範本位於 [`case-studies/_template/`](../ja/case-studies/_template/)。公開前檢查已透過 `make audit` 自動化。

</details>

<details>
<summary><strong>🌐 多語言政策（8 種語言）</strong></summary>

為兼顧翻譯成本與時效性，劃分為**三個層級**。

| 層級 | 範圍 | 語言 |
|---|---|---|
| Tier 1 | 根 `README`、`docs/<lang>/` 的主要指南 | 全部 8 種語言 |
| Tier 2 | 各模組的 `README` | 日本語 + English |
| Tier 3 | `notes/`、`checklists/` 的個別檔案 | 日本語（English 可選） |

支援語言：日本語 / English / 한국어 / 简体中文 / 繁體中文 / Français / Deutsch / Español

Tier 1 由 CI 檢查**章節結構與數量在各語言間是否一致**（`make i18n-check`）。不翻譯的內容：檔案路徑、命令、徽章 URL、錨點 ID、產品名與技術術語（ONTAP、SnapMirror、FlexCache、SnapLock、S3 Access Point 等）。

</details>

<details>
<summary><strong>🤖 面向 AI 代理 / 爬蟲</strong></summary>

本儲存庫同時面向人類讀者與機器讀者。

| 檔案 | 用途 |
|---|---|
| [`llms.txt`](../../llms.txt) | 面向 LLM 的儲存庫整體地圖（遵循 [llmstxt.org](https://llmstxt.org/)） |
| [`AGENTS.md`](../../AGENTS.md) | 面向編碼代理的規約、禁止事項與驗證步驟 |
| `notes/*.md` 的 frontmatter | 機器可讀的中介資料（生命週期 / 主題 / 證據級別 / 驗證日期） |
| [`reference/limits/`](../ja/reference/limits/) | 將上限值與出處、驗證日期一併結構化 |

**給引用方的提醒**：標記為 `evidence: hypothesis` 或 `field-observation` 的筆記並非已驗證的事實。請務必確認 frontmatter 中的 `evidence`。

</details>

<details>
<summary><strong>🔧 貢獻與本機驗證</strong></summary>

```bash
make help          # 列出可用目標
make lint          # Markdown lint + frontmatter 結構驗證
make i18n-check    # Tier 1 文件的跨語言一致性檢查
make audit         # 公開前檢查（命名 / 中立性 / 個人資訊 / 內部 ID）
make links         # 連結失效檢查
make all           # 以上全部
```

歡迎提交 Issue / Pull Request。撰寫規約見 [CONTRIBUTING.md](../../CONTRIBUTING.md)，知識分級標準見[知識分級政策](evidence-policy.md)。

</details>

---

## 相關儲存庫

本儲存庫是 **Hub**，下表中的儲存庫是 **Spoke**（相關儲存庫）。**Hub 記錄要選擇哪種設定、哪些操作無法還原、各數值是在什麼條件下測得的。Spoke 持有範本、指令碼、測量原始資料與部署步驟。** 同一事實放在兩處，其中一處會過時，因此這樣分工。

**決定使用 FSx for ONTAP 並進入實際建置階段後，請閱讀 Spoke。** 建置之前想確認該設定是否合適時，請回到 Hub。下表會依你的情況指向相應的 Spoke。

**請在部署前閱讀所前往的程式碼，並固定提交。** 各 Spoke 各自更新，Hub 不保證其內容。Hub 的連結指向預設分支（`main`），因此閱讀時與部署時的內容可能不同。請親自閱讀範本與 Lambda 程式碼，決定要部署的提交，並取得同一個提交。Spoke 的範本會以你部署所在帳戶的權限建立資源（可能包含 IAM 角色）。部署前請確認將建立什麼。使用容器映像的 Spoke，請依其步驟確認映像的來源。

**Hub 只檢查所引用的主張是否仍在被引用處。** Hub 從 Spoke 引用的主張列在[引用索引](../ja/reference/cross-repo-index.md) (日本語)中，檢查能代表所引語句的字串是否仍在被引用的檔案裡。被引用程式碼是否安全、正確、可部署，不在檢查範圍內。

| 你的情況 | 應閱讀的 Spoke | Spoke 中有什麼 |
|---|---|---|
| **正本在 Amazon S3，以讀取為主** | [S3-Burst-on-ONTAP-Files](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files) | 判斷是否採用該設定的決策樹、Hub 中效能相關內容主要引用的**檔案協定實測值**，以及區塊（iSCSI / NVMe/TCP）與 S3 Access Points 的實測值（[引用索引](../ja/reference/cross-repo-index.md) (日本語)） |
| **透過 S3 存取點提供資料並以無伺服器方式處理** | [FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns) | 處理模式的實作、檔案系統的維運模式，以及經由 S3 Access Points 的延遲實測值。模式數量以其 README 為準。Archiveless（把檔案移到 S3 Glacier 系列、檢查副本並經核准後刪除原件的封存處理，以及把 S3 中的物件匯入磁碟區的處理）的可重複使用程式碼是 [archive-verify-delete](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/tree/main/solutions/data-lifecycle/archive-verify-delete)。使用前，請在 Hub 的[用途與對接對象筆記](../ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md) (日本語)中確認是否適合你的資料 |
| **用於 AI / RAG，並保留原有權限** | [FSx-for-ONTAP-Agentic-Access-Aware-RAG](https://github.com/Yoshiki0705/FSx-for-ONTAP-Agentic-Access-Aware-RAG) | 基於 Amazon Bedrock 與 AWS CDK 的實作。**權限被重建為獨立索引，在檢索時判定** |
| **匯聚分散的邊緣 / IoT 資料後再分析** | [ONTAP-Edge-to-Cloud-AI](https://github.com/Yoshiki0705/ONTAP-Edge-to-Cloud-AI) | 匯聚到 ONTAP 後，經由 S3 存取點使用 Bedrock / Athena / SageMaker。**只涵蓋 IoT 特有的內容，儲存層請參閱 Hub 的文件。** |
| **勒索軟體防護置於哪一層** | [FSx-for-ONTAP-Cyber-Resilience-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-Cyber-Resilience-Patterns) | ONTAP ARP、以 FPolicy 為基礎的事件驅動回應、SnapLock 與 Tamperproof Snapshot 的不可變設定、AWS Backup 的邏輯隔離保存庫、以 FlexClone 與 SnapMirror 進行的復原步驟，以及第三方整合 |
| **已確定監控路徑** | [FSx-for-ONTAP-Observability-integrations](https://github.com/Yoshiki0705/FSx-for-ONTAP-Observability-integrations) | 把稽核日誌、EMS 事件與 FPolicy 檔案操作轉送到監控平台的實作、指標與警示，以及依儲存層分類的 S3 Access Points 讀取實測值 |
| **接入分析平台** | [FSx-for-ONTAP-Lakehouse-Integrations](https://github.com/Yoshiki0705/FSx-for-ONTAP-Lakehouse-Integrations) | Databricks / Snowflake / Athena / Glue / EMR 整合 |
| **從 VMware 遷移** | [VMware-Migration-EC2-ONTAP](https://github.com/Yoshiki0705/VMware-Migration-EC2-ONTAP) | 遷移到 Amazon EC2 與 FSx for ONTAP |
| **用作 ECS / EKS 容器的資料存放區** | [FSx-for-ONTAP-Container-Datastore-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-Container-Datastore-Patterns) | 五種設定及 CloudFormation 範本：ECS on EC2 的 NFS/SMB 掛載、EKS on EC2 的 NetApp Trident 持久卷、Fargate 經由 S3 Access Points。**驅動程式選擇與磁碟區數量上限等通用 ONTAP 知識，請參閱 Hub 的文件。** |
| **資料保留在 FSx for ONTAP 上，現代化應用程式** | [FSx-for-ONTAP-App-Modernization-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-App-Modernization-Patterns) | 在資料保留於 FSx for ONTAP 的前提下現代化舊有應用程式的模式集（不限定語言）。目前在實際環境中確認過的範例是 1 個 .NET 案例（Windows 上的 .NET Framework 遷到 Linux 上的 .NET，部分無伺服器化），提供步驟與 CloudFormation 範本 |
| **從用戶端工具（AWS CLI、rclone、Mountpoint for Amazon S3、MCP 用戶端等）使用 FSx for ONTAP 的 S3 Access Points** | [FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns) | 各工具的設定步驟、手動檢查清單、相容性矩陣與測量記錄。**目前是尚未確認的骨架，沒有測量值。** S3 Access Points 的規格與上限請參閱 Hub 的文件。 |

**兩個步驟的先後順序重要時，決策樹中有說明。** [檔案儲存決策樹](../ja/reference/decision-trees/file-storage-selection.md#この決定木が送り出す先) (日本語)不涵蓋終點 5 之後的內容，並寫明了移交給 Spoke 決策樹的順序。[容器資料存放區決策樹](../en/reference/decision-trees/container-datastore-selection.md) (English)同樣在決定執行環境與驅動程式後，移交給持有五種設定的 Spoke。

---

## 免責聲明

本儲存庫為個人整理的技術資訊，不代表所屬組織的官方立場。
關於治理或法規遵循的敘述皆為**一般性的設計考量**，而非法務或法遵判斷。基準測試數值為所載驗證環境下的實測結果，不保證等同於通用服務上限，也不保證在生產環境中可重現。

本儲存庫的日語版為技術正式版本。其他語言為機器輔助譯文，發布前未經母語審校；如有出入，以日語版為準。如發現錯誤，歡迎透過 [Issue](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/issues) 回報。

## 授權

MIT — [LICENSE](../../LICENSE)

---

<!-- lang-switcher:start -->
🌐 [日本語](../../README.md) | [English](../en/README.md) | [한국어](../ko/README.md) | [简体中文](../zh-CN/README.md) | [繁體中文](README.md) | [Français](../fr/README.md) | [Deutsch](../de/README.md) | [Español](../es/README.md)
<!-- lang-switcher:end -->
