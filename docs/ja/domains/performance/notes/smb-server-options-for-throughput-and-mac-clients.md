---
title: SMB の性能が出ないときは、ONTAP 側で Large MTU、Multichannel、クレジットの 3 つを確かめる。既定は Large MTU が有効、Multichannel が無効で、macOS は署名と変更通知もクライアント側から疑う
lifecycle: [operate, optimize]
domains: [performance, client-access]
evidence: documented
source: https://docs.netapp.com/us-en/ontap/smb-admin/configure-multichannel-performance-task.html
lang: ja
---

# SMB の性能が出ないときは、ONTAP 側で Large MTU、Multichannel、クレジットの 3 つを確かめる。既定は Large MTU が有効、Multichannel が無効で、macOS は署名と変更通知もクライアント側から疑う

[🏠 リポジトリトップ](../../../../../README.md) | [Domain — 性能](../README.md) | [Domain — クライアントアクセス](../../client-access/README.md)

Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）の SMB で、クライアントから見た性能が出ないときに、ONTAP の SMB サーバー側で読む設定をまとめます。Windows と macOS のクライアントで SMB のスループットを調べる人、ONTAP の `vserver cifs options` の既定値を知りたい人が対象です。

根拠は NetApp と AWS の文書、NetApp の 2023 年の資料、東京リージョンの実機 1 台の読み取りです。設定を変えた測定はしていません。

---

## 結論

SMB の性能が出ないとき、ONTAP 側では次の 3 つを順に読みます。

1. **Large MTU。** SMB 2.1 の機能で、1 回の I/O を大きくします。NetApp のドキュメントの既定は有効です。
2. **Multichannel。** 1 つの SMB セッションに複数の接続を持たせます。既定は無効です。
3. **クレジット（`-max-credits`）。** 1 つの CIFS 接続で処理中にできる要求の最大数です。NetApp のドキュメントの既定は 128 です。

実機（ONTAP 9.19.1P4D3、2026-12-27）の読み取りでは、Large MTU は有効、Multichannel は無効で、どちらも NetApp のドキュメントの既定と一致しました。クレジットは 512 で、既定の 128 と違いました。

macOS から接続するときは、ONTAP 側の 3 つに加えて、SMB の署名（クライアント側の設定）と共有の変更通知（Change Notify）も疑います。NetApp の 2023 年の資料の記述で、FSx for ONTAP での再現は確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

> **区分**: `documented`。NetApp の ONTAP のドキュメントと資料の記述に基づきます。実機の値は、1 つの SVM で 1 回読んだ値で、設定は変えていません。

---

## 既定値

実機の環境は、東京リージョン、FSx for ONTAP 第 1 世代 Single-AZ、ONTAP 9.19.1P4D3、共有の検証用ファイルシステムの 1 つの SVM です。2026-12-27 に、`fsxadmin` の advanced 権限で、読み取りだけを各 1 回実行しました。

| 項目 | 既定（NetApp のドキュメント） | 実機（9.19.1P4D3、2026-12-27） | 出典 |
|---|---|---|---|
| `-is-multichannel-enabled` | false | false | A、E |
| `-is-large-mtu-enabled` | true | true | A、E |
| SMB1（`smb1-enabled`） | 資料（ONTAP 9.11.0P1）は false | false | D、E |
| `-max-same-tree-connect-per-session` | 5000 | 5000 | A、E |
| `-max-credits` | 128 | 512 | A、E |
| `-max-mpx` | 今回の根拠に記載なし。資料の例は 1024 | 255 | D、E |
| `-max-connections-per-session`（Multichannel の接続の上限） | 32 | 読んでいない | A |
| `-max-lifs-per-session`（Multichannel でセッションあたりに知らせるネットワークインターフェースの上限） | 256 | 読んでいない | A |

出典の記号は、末尾の[出典](#出典)にあります。`-max-credits` の実機の値 512 は、NetApp のドキュメントの既定 128 とも、資料の例の 8192 とも違います。512 が FSx for ONTAP の設定なのか、後から変更された値なのかは、分かりません。

資料の SMB1 の既定と `-max-mpx` の既定値は、現行の NetApp のドキュメントでは読んでいません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

---

## Large MTU の確認

Large MTU は、SMB 2.1 以降の機能です。有効だと、CIFS の I/O の単位が最大 1 MB になり、無効だと 64 KB になる、と資料は書いています。cifs-ops が多いのに性能が出ないときは、Large MTU が無効のまま通信している可能性があります。

実際の I/O のサイズは、通信量を cifs-ops で割って出します。資料の手順では、`statistics show-periodic` の `data sent` か `data recv` の通信量を使い、割った値が 64 KB 程度ならば、Large MTU が使われていない疑いがあります。

この Large MTU は SMB プロトコルの機能です。AWS が勧めるジャンボフレーム（FSx for ONTAP のネットワークインターフェースの既定の MTU は 9,001 バイト）は、データ経路のネットワークの設定で、別のものです。

設定値の読み方は、この文書の後ろにある確認手順の節に書きました。`statistics show-periodic` を FSx for ONTAP の `fsxadmin` で実行できるかは、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

---

## Multichannel の有効化と確認

SMB Multichannel は、ONTAP 9.4 以降の機能です。クライアントが SMB 3.0 以降で接続したときだけ使えます。SMB 3.0 以降のプロトコルは ONTAP の SMB サーバーで既定で有効ですが、Multichannel のオプションの既定は無効です。

クライアントは、適切な構成を見つけると、複数のネットワーク接続を自動で検出して使います。接続の数は NIC で決まり、1G の NIC は NIC ごとに 1 接続、10G 以上の NIC は NIC ごとに最大 4 接続です。

NetApp のドキュメントの有効化の手順は、次のとおりです。

```text
set -privilege advanced
vserver cifs options modify -vserver <svm> -is-multichannel-enabled true
vserver cifs session show -vserver <svm>
set -privilege admin
```

`vserver cifs session show` で、Multichannel のセッションが現れることを確認します。接続の上限（`-max-connections-per-session`、既定 32）を既定より増やすときは、クライアント側の上限（既定は同じく 32）も同程度に合わせます。

この手順は SVM の設定を変えます。実機では実行していません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

Multichannel を使うかどうかで値がどう変わるかは、[単一接続で測った値はストレージの性能ではない](a-single-connection-measures-the-client.md)にある測定を読んでください。

AWS の文書では、EC2 は 1 つのネットワークフローあたり全二重 5 Gbps が上限で、複数のネットワークフロー（`nconnect` か SMB Multichannel）で超えられます。FSx for ONTAP で SMB Multichannel を使うときの ONTAP CLI の設定は、AWS が NetApp のドキュメントを案内しています。

---

## クレジットと多重度

クレジットは、1 つの CIFS 接続で処理中にできる要求の最大数です。NetApp のドキュメントの `-max-credits` の既定は 128 で、実機は 512、`-max-mpx` は 255 でした。

資料は、性能が出ないときの調整例を次のように書いています。

```text
set -privilege advanced
vserver cifs options modify -vserver <svm> -is-large-mtu-enabled true -is-multichannel-enabled true -max-credits 8192 -max-mpx 1024
set -privilege admin
```

資料に書かれた範囲は、`-max-credits` が 2〜8192、`-max-mpx` が 2〜65535 です。8192 と 1024 は資料の調整例の値で、推奨値ではありません。FSx for ONTAP でこの値に変えたときの効果は測っていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

資料は、macOS から SMB でアクセスするときは、Max Credits to Grant を大きくしないと性能が出ないことがある、とも書いています。これは資料の記述で、FSx for ONTAP での再現は確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

---

## macOS クライアントで疑う点

資料は、ONTAP 側の設定で改善しないときの次の手として、2 つを挙げています。どちらも資料とクライアント側の設定に基づく記述で、FSx for ONTAP で再現したかは、確かめていません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

**SMB の署名。** 資料は、ONTAP 側では OFF にできないので、SMB クライアント側で変更する、と書き、macOS の場合は `/etc/nsmb.conf` を挙げています。既存のノート[SMB の暗号化と署名の有無で、ファイルの I/O の性能の差はこの負荷で ±7% 以内だった](smb-encryption-and-signing-cost-in-this-test.md)では、ONTAP の `smb_signing` の既定は false でした。署名が付いたのは、Windows Server 2025 のクライアントが署名を要求したためです。つまり、サーバーの設定が false でも、クライアントが要求すると署名は付くので、外すときはクライアント側の設定を見ます。

**共有の変更通知（Change Notify）。** 資料は、共有の設定で変更通知を OFF にする手順を書いています。

```text
vserver cifs share show -vserver <svm> -share-name *
vserver cifs share properties remove -vserver <svm> -share-name <share_name> -share-properties changenotify
```

2 行目は共有の設定を変えます。対象の共有と、変更通知を使うアプリケーションの有無を確かめてから実行します。

資料は、Multichannel について、macOS は特定の OS のバージョンから既定で ON としています。資料が Apple のサポートページを挙げていますが、この文書では読んでいません（確かめる条件は[測っていないこと](#測っていないこと)の表）。

端末ごとの SMB の失敗の出方は、[SMB の落ち方は端末ごとに違う](../../client-access/notes/how-smb-fails-per-endpoint.md)を読んでください。

---

## 自環境での確認手順

設定の値を読むだけで、変更はしません。`set -privilege advanced` は確認のプロンプトが出ます。読み終わったら `admin` に戻します。

```text
set -privilege advanced
vserver cifs options show -vserver <svm> -fields is-multichannel-enabled,is-large-mtu-enabled,max-credits,max-mpx,max-same-tree-connect-per-session,smb1-enabled
set -privilege admin
```

資料は同じ確認を `cifs options show` と略して書いています。正式な形は `vserver cifs options show` です。

読んだ値を、上の[既定値](#既定値)の表と比べます。`-max-credits` が既定と違っていても、それだけでは問題と言えません。性能が出ない原因を切り分けるときは、[手元のスループット値は何を測ったのかを判定する](../../../reference/decision-trees/measured-throughput-triage.md)で、当たっている上限を先に決めます。

---

## 資料と現行の差

資料は NetApp の「Amazon FSx for NetApp ONTAP Tech Deep Dive」Rev 3.0（2023-03）で、ONTAP 9.11.0P1 などの時点の記述です。

| 資料の記述（2023 年時点） | 現行の記述 | 出典 |
|---|---|---|
| 既定値の一覧は、Multichannel が false、SMB1 が false、Large MTU が true、同一の共有への接続数が 5000 | ONTAP 9.19.1P4D3 の実機の読み取りで、4 項目とも一致した。クレジットと `-max-mpx` は資料に既定の記載がない | D、E |
| コマンドを `cifs options show`、`cifs options modify` と略して書く | 正式な形は `vserver cifs options show`、`vserver cifs options modify` | A |
| 署名は ONTAP 側では OFF にできない | 実機の既存のノートでは、ONTAP 側の `smb_signing` の既定は false で、署名はクライアントの要求で付いた。サーバー側の設定と、クライアントの要求は別に読む | F |
| Multichannel は ONTAP 側で既定 OFF | 現行の NetApp のドキュメントも既定 false。ONTAP 9.4 以降で使える | A、B |
| `-max-credits` の調整例は 8192 | 現行の NetApp のドキュメントの既定は 128、実機は 512 | A、D、E |

---

## 測っていないこと

この文書は、実機では設定の値を読んだだけです。次の項目は、条件が揃えば確かめられます。

| 項目 | 理由の分類 | 確かめる条件 | 確かめる手順 |
|---|---|---|---|
| `-max-credits` と `-max-mpx` を変えたときの効果 | 承認待ち（設定の変更操作） | 検証用 SVM 1 つの設定変更の承認。変更前の値（512 と 255）へ戻す手順の合意。macOS か Windows のクライアント 1 台 | 変更前の値で同じ負荷を測り、`set -privilege advanced` のあと `vserver cifs options modify -vserver <svm> -max-credits <値> -max-mpx <値>` で変えて測り直し、`-max-credits 512 -max-mpx 255` で戻す |
| Multichannel を有効にした効果とセッションの確認 | 承認待ち（設定の変更操作） | 検証用 SVM 1 つの設定変更の承認。SMB 3.0 以降で接続し、10G 以上の NIC を持つクライアント 1 台 | `vserver cifs options modify -vserver <svm> -is-multichannel-enabled true` のあと `vserver cifs session show -vserver <svm>` で確認し、`false` で戻す |
| macOS での、署名、クレジット、Multichannel の既定の再現 | 範囲外（macOS の端末が要る） | macOS 端末 1 台と、FSx for ONTAP の SMB への到達経路 | 同じ共有に接続して読み書きを測り、資料が挙げる `/etc/nsmb.conf` の署名の設定を変えて測り直し、Apple のサポートページで macOS の Multichannel の既定を読む |
| 変更通知を外した効果 | 範囲外（macOS の端末が要る） | macOS 端末 1 台と、検証用の共有 1 つの設定変更の承認 | `vserver cifs share properties remove -vserver <svm> -share-name <share_name> -share-properties changenotify` の前後で同じ負荷を測り、`add` で戻す |
| `statistics show-periodic` を `fsxadmin` で実行できるか。I/O のサイズの算出 | 時間 | `fsxadmin` で SSH 接続できる環境と、SMB の負荷をかけるクライアント 1 台 | 負荷をかけながら `statistics show-periodic` を実行し、通信量を cifs-ops で割る |
| `-max-connections-per-session` と `-max-lifs-per-session` の実機の値 | 時間 | `fsxadmin` の advanced 権限での読み取り | `vserver cifs options show -vserver <svm> -fields max-connections-per-session,max-lifs-per-session` |
| 第 2 世代と他の ONTAP の版での既定値 | 予算 | 第 2 世代のファイルシステム 1 台と、その作成と削除の費用の承認 | 上の読み取りコマンドを同じ形で実行する |
| 現行の NetApp のドキュメントでの `-max-mpx` と SMB1 の既定値 | 時間 | NetApp のコマンドリファレンスのページを読める環境 | `vserver cifs options modify` のページで `-max-mpx` と `-smb1-enabled` の記述を読む |

---

## 出典

読んだ日は、すべて 2026-12-27 です。

- A: NetApp、ONTAP のコマンドリファレンス「vserver cifs options modify」。<https://docs.netapp.com/us-en/ontap-cli/vserver-cifs-options-modify.html>
- B: NetApp、「Configure ONTAP SMB Multichannel for performance and redundancy」。<https://docs.netapp.com/us-en/ontap/smb-admin/configure-multichannel-performance-task.html>
- C: AWS、「Amazon FSx for NetApp ONTAP performance」。<https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/performance.html>
- D: NetApp、「Amazon FSx for NetApp ONTAP Tech Deep Dive」Rev 3.0（2023-03）の 340〜341、395 ページ。<https://www.netapp.com/ja/pdf.html?item=/ja/media/138603-amazon-fsx-for-netapp-ontap-tech-deep-dive.pdf>
- E: 実機の読み取り。東京リージョン、FSx for ONTAP 第 1 世代 Single-AZ、ONTAP 9.19.1P4D3、1 つの SVM、各 1 回、2026-12-27。
- F: このリポジトリの既存のノート[SMB の暗号化と署名の有無で、ファイルの I/O の性能の差はこの負荷で ±7% 以内だった](smb-encryption-and-signing-cost-in-this-test.md)。

---

## 関連ドキュメント

- [単一接続で測った値はストレージの性能ではない](a-single-connection-measures-the-client.md)
- [スループットは 1 つの設定値では決まらない](where-throughput-is-determined-and-shared.md)
- [SMB の落ち方は端末ごとに違う](../../client-access/notes/how-smb-fails-per-endpoint.md)
- [SMB の暗号化と署名の有無で、ファイルの I/O の性能の差はこの負荷で ±7% 以内だった](smb-encryption-and-signing-cost-in-this-test.md)
