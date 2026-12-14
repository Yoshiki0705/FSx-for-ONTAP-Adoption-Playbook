# 導覽指南

---

## 結論

入口有三個。**若為初次造訪，請從[從自己的環境查找](#從自己的環境查找)開始。** 選擇組態特徵即可決定閱讀順序。

若依專案進展查找，使用 `playbooks/`；若從議題查找，使用 `domains/`。兩條路徑都會抵達同一批筆記。當存在多個選項而難以決定時，請從 `reference/decision-trees/` 開始。

---

## 從哪裡開始讀

```mermaid
graph TD
    Q{想了解什麼} --> A[判斷能否遷移]
    Q --> B[了解某個階段的推進方式]
    Q --> C[調查某個技術議題]
    Q --> D[與其他選項比較]
    Q --> E[閱讀類似情況的案例]

    A --> A1[reference/decision-trees/]
    B --> B1[playbooks/01-assess … 06-optimize]
    C --> C1[domains/]
    D --> D1[reference/comparison/]
    E --> E1[case-studies/]
```

---

## 從自己的環境查找

上面的分支從「想了解什麼」開始。若想依**「以我的組態該讀哪裡」**查找，請使用此表。左側是自身環境的特徵，右側是閱讀順序。

| 自身環境的特徵 | 先讀 | 再讀 |
|---|---|---|
| 遷移來源為 ONTAP（地端 / 其他雲） | [遷移方式決策樹](../ja/reference/decision-trees/migration-method.md) (日本語) | [評估](../en/playbooks/01-assess/) → [設計](../en/playbooks/02-design/) (English) |
| 遷移來源為 Windows 檔案伺服器（要求保留 SMB / NTFS ACL） | [遷移方式決策樹](../ja/reference/decision-trees/migration-method.md) (日本語) | [多協定與身分](../en/domains/multiprotocol-identity/) (English) |
| 遷移來源為非 ONTAP 的 NAS | [遷移方式決策樹](../ja/reference/decision-trees/migration-method.md) (日本語) | [評估](../en/playbooks/01-assess/) (English) |
| 對同一份資料同時使用 NFS 與 SMB | [安全樣式決定權限評估模型](../en/domains/multiprotocol-identity/notes/security-style-and-permission-evaluation.md) (English) | [安全與治理](../en/domains/security-governance/) (English) |
| **想讓已在提供 SMB 的磁碟區也能從 NFS 存取** | [為已在提供 SMB 的磁碟區加上 NFS 不需要複製](../en/domains/multiprotocol-identity/notes/adding-a-protocol-does-not-need-a-clone.md) (English) | [安全樣式決定權限評估模型](../en/domains/multiprotocol-identity/notes/security-style-and-permission-evaluation.md) (English) |
| **想從 NFS 端確認權限，或查明拒絕的原因** | [NFS 端看到的權限表現與實際結果不一致](../en/domains/multiprotocol-identity/notes/nfs-side-view-does-not-explain-ntfs-denials.md) (English) | [安全樣式決定權限評估模型](../en/domains/multiprotocol-identity/notes/security-style-and-permission-evaluation.md) (English) |
| 以 Active Directory 整合為前提 | [多協定與身分](../en/domains/multiprotocol-identity/) (English) | [設計](../en/playbooks/02-design/) (English) |
| 想設計 SMB 使用者管理與稽核 | [SMB 使用者管理與稽核決策樹](../en/reference/decision-trees/smb-identity-and-audit.md) (English) | [多協定與身分](../en/domains/multiprotocol-identity/) (English) |
| SMB 突然無法提供服務 | [無法提供 SMB 的 SVM](../en/domains/multiprotocol-identity/notes/smb-service-lost-on-cifs-server-delete.md) (English) | [SMB 使用者管理與稽核決策樹](../en/reference/decision-trees/smb-identity-and-audit.md) (English) |
| 想啟用稽核日誌 / 想清查本機使用者 | [稽核目的地耗盡會中斷存取](../en/domains/security-governance/notes/audit-log-space-and-client-access.md) (English) | [不存在最後登入屬性](../en/domains/multiprotocol-identity/notes/local-user-inventory-without-last-logon.md) (English) |
| 全新建置（無遷移來源） | [設計](../en/playbooks/02-design/) (English) | [建置](../en/playbooks/04-build/) → [運維](../en/playbooks/05-operate/) (English) |
| **拿不定 Amazon EFS 是否足夠還是需要 FSx for ONTAP** | [選擇哪種 AWS 檔案儲存的決策樹](../ja/reference/decision-trees/file-storage-selection.md) (日本語) | [檔案儲存選項比較](../ja/reference/comparison/file-storage-options.md) (日本語) |
| **透過 iSCSI / NVMe-oF 提供區塊儲存** | [區塊協定與配置決策樹](../ja/reference/decision-trees/block-protocol-and-layout.md) (日本語) | [區塊儲存](../en/domains/block-storage/) (English) |
| **拿不定該用區塊儲存還是 Amazon EBS 就夠** | [區塊儲存選項比較](../ja/reference/comparison/block-storage-options.md) (日本語) | [共享區塊改變設計的條件](../en/domains/block-storage/notes/when-shared-block-changes-the-design.md) (English) |
| **想與現有 Amazon EBS 架構的費用做比較** | [EBS 不再更便宜的分界不是台數而是同一份資料的副本數](../en/domains/block-storage/notes/when-ebs-stops-being-the-cheaper-answer.md) (English) | [30 分鐘跑起區塊儲存的步驟](../en/domains/block-storage/quickstart.md) (English) |
| **想在不影響生產的前提下用檔案或 S3 API 分析區塊（LUN）上的資料** | [LUN 的內容不會出現在檔案協定上](../en/domains/block-storage/notes/lun-contents-do-not-reach-file-protocols.md) (English) | [將區塊資料搬成檔案的路徑比較](../ja/reference/comparison/block-to-file-routes.md) (日本語) |
| **想把磁碟區搬到另一個 SVM / 想確認 FlexClone 能否搬移** | [`volume rehost` 改變的只有所屬 SVM，內容不變](../en/domains/block-storage/notes/volume-rehost-changes-ownership-not-contents.md) (English) | [將區塊資料搬成檔案的路徑比較](../ja/reference/comparison/block-to-file-routes.md) (日本語) |
| **實測吞吐量低於預期** | [判定手上的吞吐量數值究竟測了什麼](../ja/reference/decision-trees/measured-throughput-triage.md) (日本語) | [提升吞吐量的手段比較](../ja/reference/comparison/throughput-levers.md) (日本語) |
| 已在運行，希望調整效能 | [效能](../en/domains/performance/) (English) | [最佳化](../en/playbooks/06-optimize/) (English) |
| 已在運行，希望重新檢視成本 | [成本](../en/domains/cost/) (English) | [最佳化](../en/playbooks/06-optimize/) (English) |
| **遷移來源無法使用非作用中資料報告（IDR），但需要估算遷移目標的 SSD 容量與分層比例** | [FSx for ONTAP 的 IDR 只報告 none 原則的磁碟區，以及來源端無法量測時的估算方法](../ja/playbooks/01-assess/notes/tiering-ratio-sizing-without-source-idr.md) (日本語) | [分層原則比較](../ja/reference/comparison/tiering-policies.md) (日本語) |
| **希望決定如何建置監控** | [監控路徑決策樹](../ja/reference/decision-trees/observability-route.md) (日本語) | [可觀測性](../en/domains/observability/) (English) |
| **想從自身所屬產業出發，釐清該決定什麼** | [產業資源圖 — 閱讀順序](../ja/reference/industry-resource-map.md#業種から入ったときの読む順序) (日本語) | [產業索引](../ja/reference/industry-resource-map.md#業種別索引) (日本語) |
| **想從自身的工作負載出發，決定先讀哪些筆記** | [依工作負載的入口地圖](../en/reference/workload-entry-map.md) (English) | [依工作負載的入口](../en/reference/workload-entry-map.md#entry-points-by-workload) (English) |
| **想將既有產品與 FSx for ONTAP 組合** | [依課題劃分的 ISV / SaaS 解決方案圖](../en/reference/isv-solution-map.md) (English) | [未達收錄標準的候選](../en/reference/isv-solution-map.md#candidates-that-did-not-meet-the-bar) (English) |
| 想確認設計是否觸及上限值 | [上限值與配額](../ja/reference/limits/) | [設計](../en/playbooks/02-design/) (English) |
| 想透過 S3 API 或分析平台存取 | [FSx for ONTAP S3 AP 的前提條件](../ja/domains/data-utilization/notes/s3-access-point-constraints.md) (日本語) | [存取點政策的寫法](../en/domains/security-governance/notes/access-point-authorization-layers.md) (English) |
| **想在不必關心封存資料位置與資源的情況下營運（Archiveless）** | [用途與整合對象說明（封存處理）](../ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md) (日本語), [匯入檔案的擁有者、ACL 與稽核（匯入處理）](../en/domains/security-governance/notes/access-point-authorization-layers.md#owner-acl-and-audit-for-files-created-by-ingest-copyobject) | [archive-verify-delete（可重複使用的程式碼）](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/tree/main/solutions/data-lifecycle/archive-verify-delete) |
| **想把存取頻率低的檔案移到 S3 Glacier 類儲存，並從磁碟區中移除** | [移到 S3 Glacier 類並移除的用途與整合對象](../ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md) (日本語) | [移到封存類儲存的機制比較](../ja/reference/comparison/archive-tiering-library-options.md) (日本語) |
| **想把 S3 資料匯入磁碟區，並確認檔案從目的目錄取得哪些權限** | [匯入檔案的擁有者、ACL 與稽核](../en/domains/security-governance/notes/access-point-authorization-layers.md#owner-acl-and-audit-for-files-created-by-ingest-copyobject) (English) | [移到 S3 Glacier 類並移除的用途與整合對象](../ja/domains/data-utilization/notes/archive-use-cases-and-integrations.md) (日本語) |
| 想存放 AI / ML 訓練資料並依實驗分支 | [訓練資料集版本與實驗分支的限制](../ja/domains/data-utilization/notes/dataset-versions-and-experiment-branches.md) (日本語) | [發放實驗分支時要約束的三個對象](../ja/domains/security-governance/notes/self-service-without-storage-admin.md) (日本語) |

關於上述連結，有兩點需要了解。

| 標記 | 應有的預期 |
|---|---|
| **(日本語)** / **(English)** | 尚無繁體中文版。深入的資料僅存在於日語與英語。URL、指令與產品術語與語言無關 |
| `reference/` 連結，無標記 | 日語與英語並列於同一檔案，可直接閱讀 |

歡迎透過 [Issue](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/issues) 提出翻譯請求。

**無論哪一列，都不要將讀到的內容直接套用於生產環境。** 請確認每則筆記的 `evidence` 等級，並走完[投入生產環境前的確認](evidence-policy.md#投入生產環境前的確認)步驟。

---

## 生命週期軸 — `playbooks/`

沿專案進展的入口。上一階段的產出即下一階段的輸入。連結指向英語版。

| # | 模組 | 主要產出 | 再讀 |
|---|---|---|---|
| 01 | [評估](../en/playbooks/01-assess/) | 現狀清單、限制條件列表 | 02 設計 |
| 02 | [設計](../en/playbooks/02-design/) | 組態決策、確定不可逆項目 | 03 遷移 |
| 03 | [遷移](../en/playbooks/03-migrate/) | 遷移計畫、切換程序、回復程序 | 04 建置 |
| 04 | [建置](../en/playbooks/04-build/) | IaC、自動化、建置後驗證 | 05 運維 |
| 05 | [運維](../en/playbooks/05-operate/) | 監控設計、Runbook | 06 最佳化 |
| 06 | [最佳化](../en/playbooks/06-optimize/) | 效能與成本的改善結果 | — |

---

## 主題軸 — `domains/`

從議題查找的入口。貫穿各生命週期階段被引用。連結指向英語版。

| 模組 | 典型問題 |
|---|---|
| [資料保護](../en/domains/data-protection/) | 如何設計 Snapshot / 是否真的能復原 |
| [資料活用](../en/domains/data-utilization/) | 能否在不增加副本的前提下用於分析與 AI |
| [安全與治理](../en/domains/security-governance/) | 如何設計加密、稽核與權限 |
| [效能](../en/domains/performance/) | 吞吐量在哪裡決定、在哪裡被共用 |
| [成本](../en/domains/cost/) | 估算與實測為何出現落差 |
| [多協定與身分](../en/domains/multiprotocol-identity/) | NFS 與 SMB 的權限為何不一致 |
| [區塊儲存](../en/domains/block-storage/) | 以 iSCSI / NVMe-oF 提供 LUN 時，哪些條件已先被決定 |
| [可觀測性](../en/domains/observability/) | 透過哪條路徑監控 / 資料可以存放在哪裡 |

---

## 橫向參考 — `reference/`

日語與英語並列於同一檔案。

| 目錄 | 使用場景 |
|---|---|
| [決策樹](../ja/reference/decision-trees/) | 存在多個選項，需要決定選哪一個 |
| [比較矩陣](../ja/reference/comparison/) | 需要整理與其他選項之間的取捨 |
| [上限值與配額](../ja/reference/limits/) | 需要確認設計不會觸及上限 |
| [術語表](../ja/reference/glossary/) | 需要確認 ONTAP / AWS 術語的定義 |

## 實作工作坊的實施 — `workshop-studio/`

| 目錄 | 使用場景 |
|---|---|
| [`workshop-studio/`](../ja/workshop-studio/) | 將 AWS Workshop Studio 公開研討會壓縮至活動實際時長所需的實測耗時與模組取捨 (日本語) |

---

## 案例 — `case-studies/`

[Case Studies](../en/case-studies/) 將技術支援現場獲得的知識作為**一般化的教訓**收錄。其中不包含任何企業名稱、組織名稱、真實識別碼，也不包含可識別組織的組態。

案例依以下格式撰寫。

| 章節 | 內容 |
|---|---|
| 情況 | 僅產業與規模區間（例如：製造業 / 數百 TB 規模） |
| 課題 | 問題出在哪裡 |
| 考量過的選項 | 未採用的方案及其理由 |
| 判斷 | 選擇了什麼，基於什麼理由 |
| 結果 | 實際發生了什麼（包含與預期不符之處） |
| 可一般化的教訓 | 可移轉到其他環境的部分 |

---

## 如何解讀知識的可信度

每則筆記的 frontmatter 都帶有 `evidence` 等級。**未確認該等級前請勿引用。**

| 等級 | 一句話說明 |
|---|---|
| `verified` | 作者已在所述環境中重現 |
| `documented` | 官方文件中有記載 |
| `field-observation` | 僅觀測過一次，未確認可重現。不可一般化 |
| `hypothesis` | 未經驗證的推論 |

詳情請參閱[知識分類政策](evidence-policy.md)。

---

## 常見誤解

| 誤解 | 實際情況 |
|---|---|
| `playbooks/` 與 `domains/` 持有不同的資訊 | 它們從兩個軸引用同一批筆記。不是重複，而是多條通路 |
| 數值可以直接用於自己的環境 | 數值與其量測環境成對。條件不同就需要重新驗證 |
| 案例中會寫明具體組態 | 已刻意抽象化。不會寫入可識別組織的資訊 |
| 上限值始終是最新的 | `reference/limits/` 的項目附有驗證日期。日期較舊的項目請重新確認 |

---

## 相關文件

- [知識分類政策](evidence-policy.md)
- [CONTRIBUTING.md](../../CONTRIBUTING.md) — 寫作規約
- [AGENTS.md](../../AGENTS.md) — 面向 AI 代理的規約
- [llms.txt](../../llms.txt) — 面向 LLM 的儲存庫地圖

---

<!-- lang-switcher:start -->
🌐 [日本語](../ja/navigation.md) | [English](../en/navigation.md) | [한국어](../ko/navigation.md) | [简体中文](../zh-CN/navigation.md) | [繁體中文](navigation.md) | [Français](../fr/navigation.md) | [Deutsch](../de/navigation.md) | [Español](../es/navigation.md) | [🏠 儲存庫首頁](README.md)
<!-- lang-switcher:end -->
