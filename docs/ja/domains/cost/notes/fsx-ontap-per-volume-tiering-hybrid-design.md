---
title: FSx for ONTAP は 1 つのファイルシステムの中でボリュームごとに階層化ポリシーを分けられる。FSx for Windows の「全共有が同じ層」にない配置の設計案（未検証の組み合わせ）
lifecycle: [design]
domains: [cost, performance]
evidence: hypothesis
lang: ja
---
# 1 つの FSx for ONTAP で、ボリュームごとに None、Auto、All を使い分ける設計案

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — コスト](../README.md)

---

## 結論

**この文書の配置案は、測った値と AWS の文書の記述を組み合わせた設計案で、1 つのファイルシステムに 3 つのポリシーを同時に置いた構成は測っていません。** 各ポリシーの単独の値は測定済みです。組み合わせの検証は、読者の環境で行うことを前提にしています。

**Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）は、階層化ポリシーをボリュームごとに選べます。Amazon FSx for Windows File Server（以下 FSx for Windows）は、ファイルシステム全体が SSD か HDD のどちらか 1 つで、フォルダー単位で層を分ける設定がありません。** ホットデータは SSD の速さ、コールドデータは安い層、という配置を 1 つのファイルシステムで組めるかが、選ぶときの分かれ目の 1 つです。

![SMB のクライアントから、FSx for ONTAP のボリューム A（階層化ポリシー None）、ボリューム B（Auto）、ボリューム C（All）と、FSx for Windows の全共有が同じ層（SSD か HDD）への接続を示した図](../../../../_assets/images/fsx-tiering-per-volume.svg)

図の内容は、次の表と同じです（[暗い背景の版](../../../../_assets/images/fsx-tiering-per-volume-dark.svg)、[English](../../../../_assets/images/fsx-tiering-per-volume-en.svg)）。

> **区分**: `hypothesis`。設計案です。引用した値は、リンク先のノートの区分（`verified`、`documented`）に従います。1 ファイルシステムでの 3 ポリシーの同時運用、ボリュームの階層化ポリシーの変更、本番の負荷での挙動は、確かめていません。

---

## このノートで学べること

- ボリュームの用途ごとの階層化ポリシーの当てはめ方と、各ポリシーの測定済みの値
- FSx for Windows に、フォルダー単位の層の分離がない理由（ファイルシステムの層の選び方）
- この設計案の制約と、読者の環境で確かめる項目

## このノートが答えないこと

- 3 つのポリシーを 1 つのファイルシステムで同時に動かしたときの、スループット容量の取り合い（理由: 時間。スループット容量は、ファイルシステムの全ボリュームで共有されます）
- ボリュームの階層化ポリシーを、運用中に変えたときの移動の所要時間（理由: 時間）
- `Auto` を SMB で測った値（理由: 予算と時間。[測定の範囲](../../performance/notes/tiering-none-and-windows-ssd-same-tests.md)に理由があります）

---

## 配置案

| ボリュームの用途 | 階層化ポリシー | 置く理由 | 測った値（出典） |
|---|---|---|---|
| FSLogix のプロファイルの VHDX など、毎日アクセスされるホットデータ | `None` | データを SSD だけに置き、キャパシティプールへ移さない | 8 KiB ランダム、キュー深度 32 で 4,154 IOPS、遅延の中央値 1.9 ms（FSx for Windows の SSD は、12-26 が 919 IOPS、12-21 が 3,116 IOPS）。[ノート](../../performance/notes/tiering-none-and-windows-ssd-same-tests.md)、各 1 回 |
| 共有フォルダー、ホームフォルダー。アクセスされるファイルとされないファイルが混ざる | `Auto`（冷却期間を用途で決める） | 冷却期間が過ぎ、SSD の使用率が 50% を超えたデータが、キャパシティプールへ移る | 使用率 6.7% では 24 時間後も SSD に 100% 残った。取得ポリシー `default` は、読んだブロックだけを SSD へ戻した。[ノート](fsx-ontap-tiering-and-retrieval-policy-measured.md)、Single-AZ、NFSv3、各 1〜2 回 |
| アーカイブ、過去のプロジェクト | `All` | 書いたデータを、キャパシティプールへ移す | 書き込みの約 26 分後に、101 GiB のうち 100.29 GiB が移った。読み取りは、キュー深度 32 で 7,893 IOPS、遅延の中央値 25.3 ms。[ノート](../../performance/notes/tiering-all-and-hdd-compared-with-ssd.md)、各 1 回 |

**FSx for Windows には、この表の行に当たる設定がありません。** 層は、ファイルシステムの作成時に SSD か HDD を選び、全共有に同じ層がかかります。HDD から SSD へは変更でき、SSD から HDD へは、バックアップから新しいファイルシステムを作ります（[階層化とコストの比較](../../../reference/comparison/file-storage-tiering-and-cost.md)）。ホットデータとコールドデータで層を分けるには、ファイルシステムを 2 つ作る構成になります。

---

## 判断の順

1. **データを、アクセスする頻度で用途ごとに分ける。** 1 つのボリュームに、ホットデータとコールドデータを混ぜると、`Auto` の冷却期間で判定させることになります
2. **触れ続けるボリュームは `None` にする。** `None` は、読み取りごとのキャパシティプールの課金と、遅延の増加を受け入れられないデータに使います
3. **コールドになるまでの期間が読めないボリュームは `Auto` にする。** SSD の使用率が 50% 以下のうちは、データは移りません。その間、保管料は `None` と同じです
4. **ほぼ読まないボリュームは `All` にする。** 遅延の中央値が 25〜30 ms の水準になることを、利用者が受け入れられる場合に限ります
5. **全ボリュームの I/O の合計が、ファイルシステムのスループット容量に収まるか確かめる。** スループット容量は、全ボリュームで共有されます

---

## 制約とトレードオフ

| 選択肢 | 制約 |
|---|---|
| ボリュームごとの階層化ポリシー（FSx for ONTAP） | `Auto` は SSD の使用率が 50% を超えるまで動かない。`All` の読み取りは、読むたびにキャパシティプールへのリクエスト課金がかかる。ボリュームが増えると、運用の項目（ポリシー、冷却期間、取得ポリシー）が増える |
| ファイルシステム全体で 1 つの層（FSx for Windows） | フォルダー単位で層を分けられない。運用の項目（ポリシー、冷却期間、取得ポリシー）は少ない |

どちらが優れているかを示す表ではありません。コールドデータの割合が小さい構成では、階層化の効果が小さく、FSx for Windows の SSD が最も低い月額になる条件もあります（[階層化とコストの比較](../../../reference/comparison/file-storage-tiering-and-cost.md#コールドデータの割合による月額の動き)）。

---

## 自環境での確認手順

| # | 手順 | 確認できること |
|---|---|---|
| 1 | 3 つのボリュームを、`none`、`auto`（冷却期間を短く）、`all` で作り、同じ DiskSpd のテストを流す | 各ポリシーの値が、この文書の値の水準か |
| 2 | ONTAP の REST で `capacity_tier_footprint` を、ボリュームごとに読む | データの置き場所が、ポリシーどおりか |
| 3 | 3 つを同時に流し、CloudWatch でスループットの使用率を見る | スループット容量の取り合いの有無 |

```bash
curl -sk -u fsxadmin "https://<management-endpoint>/api/storage/volumes?svm.name=<svm>&fields=name,tiering,space"
```

### 期待結果

- 手順 2: `none` のボリュームは `capacity_tier_footprint` が 0、`all` は使用量にほぼ等しい
- 手順 3: この文書は、この結果を測っていません。読者の環境の値が、判断の根拠になります

## Read next

- [階層化ポリシー None と FSx for Windows の SSD を、同じテストで測った結果](../../performance/notes/tiering-none-and-windows-ssd-same-tests.md)
- [FSx for ONTAP の階層化ポリシーと取得ポリシーを、コールドデータの読み方別に測った結果](fsx-ontap-tiering-and-retrieval-policy-measured.md)
- [階層化ポリシーの比較](../../../reference/comparison/tiering-policies.md)
