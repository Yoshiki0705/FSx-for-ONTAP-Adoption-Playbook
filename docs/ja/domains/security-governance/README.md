# Domain — セキュリティ・ガバナンス (Security & Governance)

---

暗号化、監査、権限設計、規制ワークロードでの考慮事項を扱います。ここに書かれているのは設計上の考慮事項であり、法務・コンプライアンス上の判断ではありません。

---

## 最初に読むもの

**手元にある材料から、次に読む 1 ページを決めます。** 下の「扱う問い」は目次で、これは入口です。

| 手元にあるもの | 最初に読むもの | そこで分かること |
|---|---|---|
| **アクセスを絞りたい** | [アクセスを絞る手立ての比較](../../reference/comparison/access-restriction-options.md) | **手立ては 1 つの層に並んでいません。** どれか 1 つを選ぶ表ではありません |
| **「誰が読んだか」に答えを求められている** | [監査は 2 つの面に分かれ、片方に穴があります](notes/what-the-platform-gives-and-what-stays-yours.md#監査の-2-つの面と片方の穴の存在) | **答えられない範囲があります。** 記録されない読み取りが存在します |
| **取り消せない操作をこれから実行する** | [不可逆な操作の承認は作業の承認とは別に取る](notes/irreversible-operations-need-separate-approval.md) | **承認を分ける理由と、実行前に確定させる値** |
| **ウイルス対策の製品を選ぼうとしている** | [ウイルス対策の選択はベンダーより前に決まる](notes/vscan-scope-is-bounded-before-the-vendor.md) | **製品の前に 4 つが決まります。** 対応ベンダー一覧から入ると順序が逆になります |

---

## このモジュールが扱う問い

| # | 問い | ノート |
|---|---|---|
| 1 | 暗号化の選択肢とその境界はどこか | [保存時は自動、転送時は方式ごとに条件が異なる](notes/what-the-platform-gives-and-what-stays-yours.md#プラットフォームが提供するものと自分に残るもの) |
| 2 | 誰が何をしたかをどう記録するか | [監査は 2 つの面に分かれ、片方に穴があります](notes/what-the-platform-gives-and-what-stays-yours.md#監査の-2-つの面と片方の穴の存在) |
| 3 | 権限設計をどう最小権限に寄せるか | [管理者を分ける](notes/what-the-platform-gives-and-what-stays-yours.md#権限設計--管理者の分離) |
| 4 | 規制ワークロードで問われる論点は何か | [問われる論点の整理](notes/what-the-platform-gives-and-what-stays-yours.md#規制ワークロードで問われる論点) |
| 5 | OT / IT 境界をまたぐ場合の考慮事項は何か | [境界をまたぐときに使える仕組みと限界](notes/what-the-platform-gives-and-what-stays-yours.md#分離された境界をまたぐときに使える仕組みとその限界) |
| 6 | 取り消せない操作をどう統制するか | [不可逆な操作の承認は作業の承認とは別に取る](notes/irreversible-operations-need-separate-approval.md) |
| 7 | S3 Access Point 経由のアクセスをどう絞るか。ポリシーをどう書くか | [S3 Access Point の権限設計 — 評価順序と、絞り込みを担う 2 つの層](notes/access-point-authorization-layers.md) |
| 8 | 管理者権限を渡さずに Snapshot とクローンを使わせるには何を縛るか | [実験ブランチを配るときに縛る対象は権限だけではない](notes/self-service-without-storage-admin.md) |
| 9 | SMB のログオン成功・失敗・ログオフは監査ログに残るか | [4624 は記録される。ただし数えられるのはセッション](notes/smb-logon-audit-event-coverage.md) |
| 10 | 監査を有効化すると可用性に何が起きるか | [監査宛先の枯渇はアクセスを止める。ただし満杯の瞬間ではない](notes/audit-log-space-and-client-access.md) |
| 11 | アクセスを絞る手立てはいくつあり、どの層に効くか | [アクセスを絞る手立ての比較](../../reference/comparison/access-restriction-options.md) |
| 12 | S3 Access Point 経由のリクエストが落ちた段をどう逆引きするか | [S3 Access Point 経由のリクエストはどう判定されるか](../../reference/decision-trees/access-point-authorization.md) |
| 13 | ウイルス対策をどの範囲に適用できるか。製品を選ぶ前に何が決まるか | [ウイルス対策の選択はベンダーより前に決まる](notes/vscan-scope-is-bounded-before-the-vendor.md) |
| 14 | ウイルス対策の適用範囲をどの順で決めるか | [ウイルス対策の適用範囲をどこまでにするか](../../reference/decision-trees/vscan-antivirus-scope.md) |
| 15 | 管理面はどの制御で守られ、FSx for ONTAP でどこまで設定できるか | [管理面の保護は 1 つの設定ではなく複数の制御の組み合わせで決まる](notes/admin-plane-protection-depends-on-several-controls.md) |
| 16 | ファイルシステムの管理と SVM の管理はどう分かれるか。`fsxadmin` が実行できるコマンドをどう一覧するか | [ファイルシステムの管理と SVM の管理は別のエンドポイントとユーザーで、fsxadmin が実行できるコマンドは security login role show で一覧できる](notes/vsadmin-vserver-context-and-role-command-lists.md) |

---

## 構成

| ディレクトリ | 内容 |
|---|---|
| [`notes/`](notes/) | 知見の最小単位。1 ファイル = 1 論点。frontmatter に `evidence` 区分を持ちます |

---

## 読み方

各ノートの frontmatter にある `evidence` を必ず確認してください。

| 区分 | 意味 |
|---|---|
| `verified` | 記載環境で著者が再現済み。`verified_on` に検証日 |
| `documented` | ベンダー / AWS 公式ドキュメントに記載あり。`source` に出典 |
| `field-observation` | 現場で一度観測。再現確認は未実施。一般化しないこと |
| `hypothesis` | 未検証の推論 |

判断基準の詳細は [知見の分類ポリシー](../../evidence-policy.md) を参照してください。

---

## 関連

- [ライフサイクル軸で探す](../../navigation.md#ライフサイクル軸--playbooks)
- [比較マトリクス](../../reference/comparison/)
- [ナビゲーションガイド](../../navigation.md)
- [用語集](../../reference/glossary/)

---

<!-- lang-switcher:start -->
🌐 [日本語](README.md) | [English](../../../en/domains/security-governance/README.md) | [🏠 リポジトリトップ](../../../../README.md)
<!-- lang-switcher:end -->
