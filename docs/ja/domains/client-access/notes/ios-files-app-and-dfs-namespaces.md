---

title: iPhone のファイル App は DFS のフォルダーをたどれない — 共有への直接接続と署名付き URL の経路は使える
lifecycle: [design, operate]
domains: [client-access]
evidence: verified
verified_on: 2026-12-27
region: ap-northeast-1
ontap_version: 9.19.1P4D3
lang: ja

---

# iPhone のファイル App で DFS の名前空間のフォルダーを開けるか？

開けません。共有へ直接つなげば開けます。
<!-- lang-switcher:start -->
🌐 [日本語](ios-files-app-and-dfs-namespaces.md) | [English](../../../../en/domains/client-access/notes/ios-files-app-and-dfs-namespaces.md) | [🏠 リポジトリトップ](../../../../../README.md)
<!-- lang-switcher:end -->

## このノートで学べること

- iPhone のファイル App が DFS のフォルダーの先を開けないこと。サーバー側の記録で、紹介（フォルダーの先の問い合わせ）を出していないことまで確認した。共有への直接接続と、FSx for ONTAP だけの署名付き URL の経路は使える
- 他のユーザーが文書を開いている間の編集で、何が失敗として表示され、何が表示されないか
- VPN が切れている間のファイル App の表示と、VPN の接続し直しの直後に「Content Unavailable」が出た観測（2026-12-27）

## このノートが答えないこと

- iPad の挙動（実機がなく、iPad は確かめていません）と、端末管理やアプリ保護のポリシーでの差
- 性能と費用

## 前提レベル

intermediate

## 本文

<a id="iphone-のファイル-app-は-dfs-のフォルダーをたどれない"></a>
[🏠 リポジトリトップ](../../../../../README.md) | [Domain — クライアントアクセス](../README.md)

---

### 結論

**iPhone のファイル App は、DFS の名前空間のフォルダーをたどれませんでした。** 原因は、ファイルサーバーの種類ではなく、端末側にあると考えています。フォルダーの先を IP アドレスのパスにしても結果は同じで、サーバー側に DFS の紹介の要求が 1 件も記録されていないからです。

| 経路 | iPhone のファイル App | 補足 |
|---|---|---|
| DFS のパス（ドメイン名、または名前空間サーバー） | ルートと、中のフォルダーの名前までは見える。**フォルダーを開くと「Content Unavailable」** | フォルダーの先が名前でも IP アドレスでも同じ |
| 共有へ直接（`smb://` でサーバーと共有を指定） | **開ける。** 文書を表示でき、Word で編集して保存できた | FSx for Windows File Server でも FSx for ONTAP でも同じ |
| S3 Access Points と署名付き URL（VPN なし） | **Safari で取得でき、書き戻せた** | FSx for ONTAP だけ。SMB のロックがなく、同じ名前は上書きされる |

**DFS のパスで見えないという相談は、ファイルサーバーを FSx for ONTAP に替えても解消しません。** 直接の共有を案内するか、S3 Access Points の経路を足すかの判断になります。
> **区分**: `verified` — 2026-12-14〜17 と 12-27、ap-northeast-1、FSx for ONTAP は ONTAP 9.19.1P4D3（第 1 世代 Single-AZ）、端末は iPhone 1 台（iOS 27.2.1）の実測です。
> **各観測は 1 回です。** 回数を重ねた結果ではありません。

---

### 実測した構成

| 項目 | 内容 |
|---|---|
| 名前空間 | ドメインベースの DFS の名前空間。名前空間サーバーは Windows Server 1 台。フォルダーのリンク先は、FSx for Windows File Server と FSx for ONTAP の共有を 1 つずつ |
| ドメイン | AWS Managed Microsoft AD（Standard）。ドメイン名は `.local` で終わる |
| 端末から VPC への経路 | AWS Client VPN（相互の証明書認証、スプリットトンネル、DNS はディレクトリの DNS）と、VPN なし（Wi-Fi、携帯回線） |
| 比較の基準（対照） | ドメインに参加した Windows が、同じパスを開き、紹介をたどる |
| ユーザー | 検証用のドメインユーザー。ファイル App では `ドメインの NetBIOS 名\ユーザー名` の形で入力 |

---

### サーバー側の記録

**端末の画面だけでは、DFS のどの段階で止まったかが分かりません。** 名前空間サーバーの記録を、対照の Windows と並べました。

| 記録 | 対照の Windows | iPhone |
|---|---|---|
| 名前空間サーバーのサインイン（Security イベント 4624）と、共有 `dfs` への接続（SMBServer/Connectivity イベント 4000） | あり | あり（NTLM V2） |
| `IPC$` への接続 | **あり**（紹介の要求に使われる） | **なし** |
| `DFS Namespace Service Referrals` の `requests processed` | 開くたびに増える | **増えない** |
| 2 つのファイルサーバーへの接続 | あり | **なし**（直接つないだときだけ） |

12-27 に Windows の端末で数えると、参照のキャッシュを空にしたあと、DFS のパスを 4 回開く間に `requests processed` は 2 から 6 に増え（+4）、別名のパスを 4 回開く間は増えませんでした。DFS のフォルダーを削除した後は、失敗した DFS のパスの要求は、`requests processed` にも `requests failed` にも数えられませんでした。

**iPhone は、名前空間のルートの共有には接続し、フォルダー名の一覧まで読みます。** しかし、フォルダーの先を引くための紹介を求めていません。「Content Unavailable」の「unknown error」が、端末のどの処理のエラーかは、端末側の記録を取っていないので分かりません。

---

### 直接つなぐ場合

**ファイル App の「サーバへ接続」で、共有のアドレスを入れると開けました。**

1. 「サーバ」の欄には、`smb://` で始まるアドレス（サーバーと共有まで）だけを入れる。**ユーザー名を `名前@ドメイン名` の形で「サーバ」の欄に入れると、「Invalid argument」になります**
2. 「登録ユーザ」を選び、「名前」にユーザー名、「パスワード」にパスワードを入れる
3. VPN が必要な経路では、先に VPN が「CONNECTED」であることを確かめる。**VPN が切れていても、ファイル App は共有の一覧を作って表示し、開くときに初めて「Content Unavailable」になります。** 画面だけでは、VPN が切れていることに気づけません
4. 接続を外すときは、「ブラウズ」の最上位の「共有」の一覧で、サーバー名の右の取り出しのアイコンをタップする

`.local` で終わるドメイン名について、Apple のサポート文書は、Apple の端末が名前を解決できないことがあると説明しています（[Apple Support](https://support.apple.com/en-us/101903)）。
この検証では、Client VPN がディレクトリの DNS を端末に配ったため、`.local` の名前でも共有へ直接つなげました。VPN なしの `.local` は確かめていません。

**2026-12-27 の再測定（各 1 回）で、画面とサーバー側の記録の関係が分かりました。**

- VPN を切っている間に、別名、SVM の名前、SVM の IP、存在しない名前、ドキュメント用の予約アドレス 192.0.2.1 を、どれも末尾に共有名を付けて接続すると、5 つとも、共有の一覧に共有名が出ました。共有を開くと「Content Unavailable」になりました。存在しない名前でも同じ画面なので、名前解決と接続のどちらで止まったかは、画面から区別できません。VPN を切った 1 分後の新しい接続だけが「Socket is not connected」でした（条件が複数違い、理由は分けられません）
- VPN を接続し直した直後の接続で、「Content Unavailable」が出ました。このとき ONTAP には、検証用ユーザーの認証が通った NTLMv2 のセッションが 2 本ありました。「共有」の一覧には、VPN を切っている間に作られたサーバーの項目が残っていました。ファイル App を強制終了すると、別名も SVM の名前も開けました
- 2026-12-20 の最初の失敗（共有の一覧は出るが、共有を開くと「Content Unavailable」）と、この日の失敗は、画面が同じです。初回の接続と、VPN の接続し直しの直後で条件が違うので、同じ原因とは言えず、原因は特定していません
- 項目の取り出しと強制終了を別々には試しておらず、どちらで直ったかは分けていません。観測した iPhone のセッションは、すべて NTLMv2 でした

![VPN を切った状態のファイル App の画面 4 枚。23:00 に別名の nippo を開いて LOADING のまま、同じく 23:00 の Content Unavailable、23:01 に別名で接続し直した共有の一覧、23:08 に存在しない名前で接続した共有の一覧。](../../../../_assets/images/ios-files-app-2026-12-27-vpn-off.png)

*図: VPN を切ると、存在しない名前でも共有の一覧は出る。共有を開くと LOADING のあと Content Unavailable になる。サーバー名はマスク済み。*

![iPhone の画面 4 枚。23:20 の 2 回目の Content Unavailable、23:20 の「Browse > Shared」に並んだサーバー 5 件、23:21 に別名を取り出して 4 件に減った一覧、23:24 の 3 回目で文書が開いた画面。](../../../../_assets/images/ios-files-app-2026-12-27-stale-entries.png)

*図: VPN の接続し直しのあと、2 回目は失敗し、「共有」の一覧に 5 件が残り、ファイル App を強制終了した 3 回目は成功した。サーバー名とタグ名はマスク済み。*

![iPhone の画面 3 枚。23:27 の VPN 切断の確認、23:27 の VPN プロファイルが DISCONNECTED の画面、23:28 に新しく接続して「Socket is not connected」になった画面。](../../../../_assets/images/ios-files-app-2026-12-27-socket.png)

*図: VPN を切った 1 分後の新しい接続は「Socket is not connected」で失敗した。VPN のエンドポイントとサーバー名はマスク済み。*

したがって、共有の一覧が出たことも、「Content Unavailable」の表示も、端末がサーバーに届いたかどうかの証拠になりません。

---

### FSx for ONTAP だけの経路（S3 Access Points）

**同じボリュームを、SMB と S3 Access Points の両方で公開できます。** 端末は、署名付き URL を Safari で開いて取得し、書き戻します。VPN は要りません。

| 項目 | 結果 |
|---|---|
| 取得 | Safari が「ダウンロードしますか」と聞き、Word で開けた。日本語の名前の文書も同じ |
| 書き戻し | 静的な HTML のページから、署名付き URL へ PUT した。HTTP 200。SMB 側からも同じ内容で見えた |
| 書き戻した文書の所有者 | **アクセスポイントのファイルシステムユーザーに変わった。** アクセス権はフォルダーからの継承のままで、他のユーザーは引き続き使えた |
| 他のユーザーが書き込み禁止で開いている間の書き戻し | **HTTP 403（AccessDenied）。** 解除の後は同じ URL で 200 |

**この経路にはロックがありません。** 同じ名前は上書きされます。署名付き URL は、有効期限が切れるまで、知っていれば誰でも使えるので、本番では認証つきのポータルが要ります。
端末のポリシーで、Word から端末内への保存が制限されている場合（実測した端末では「On My iPhone」が選べませんでした）、「取得、編集、端末内に保存、アップロード」の手順は成り立ちません。
Amazon FSx for Windows File Server には、S3 Access Points がありません。

同じファイルを SMB と S3 Access Points で読む時間は、[Windows の 1 台から測った記録](../../performance/notes/smb-s3-access-points-and-s3-standard-first-read-from-one-windows-client.md)にあります（端末ではなく、同じ AZ の Windows クライアントでの値です）。

---

### 他のユーザーが開いている間の編集

**直接つないだ共有で、Windows 側が書き込み禁止（他の利用者は読み取りだけ）で開いている文書を、iPhone の Word で編集しました。**

| 観測 | 結果 |
|---|---|
| ファイル App の一覧 | FSx for Windows File Server では、その文書が**灰色**で、日付が `1/01/01`、タップしても開かない。FSx for ONTAP では通常どおり表示され、Word で開けた |
| Word の自動保存 | 画面には書き足した行が表示され、保存の失敗を示す表示は出なかった。**サーバーの文書には、解除の後も反映されなかった（3 回のうち 2 回）。** 1 回は、後から反映された |
| 翌日の Word | 反映されなかった回では、書き足した行が Word の画面からも消えていた |
| 文書を閉じた後のロック | 閉じても約 13 分残った回があった。Word とファイル App を終了すると外れた |

**「保存できたように見えるのに、サーバーの文書にない」ことが、利用者から見て最も気づきにくい失敗です。** 日報のように、同じ文書を複数人が開く運用では、書き込み禁止で開く側（Word は共有モードを付けて開きます）と、iPhone の Word の自動保存が重なると起きうると考えています。
署名付き URL の書き戻しは、同じ状況で 403 を返すので、失敗が画面に出ます。ただし、メッセージは「Access Denied」だけで、文書が使用中であることは分かりません。

---

### 選び方

**どれも、利用者が iPad か iPhone で何をするか（閲覧だけか、編集もするか）と、社外から使うかで決まります。**

| 案 | 向く場面 | トレードオフ |
|---|---|---|
| 共有へ直接つなぐ手順を案内する | 社内か VPN の中で、閲覧と編集 | DFS の利点（パスにサーバーの引っ越しを出さない）を、端末では使えない。FSx for Windows File Server でも FSx for ONTAP でも使える |
| S3 Access Points と署名付き URL（認証つきのポータルを含む） | VPN なしで、閲覧が中心 | FSx for ONTAP だけ。ロックがなく上書きされる。端末のポリシーによっては、保存の手順が成り立たない |
| ファイルサーバーの名前を DNS の別名に統一する | DFS の機能（複数サーバーへの振り分け）を使っていない | Kerberos のサービス名の設定が要る。FSx for ONTAP の別名への移行は、[別のノート](leaving-dfs-for-direct-share-paths.md)で実測した |

---

### 測っていないこと

| 項目 | 理由の区分 |
|---|---|
| iPad（iPadOS）のファイル App | 機材がない |
| 12-27 の「Content Unavailable」の原因。強制終了と取り出しのどちらで直ったか | 技術的に難しい（端末側の記録がない。別々には試していない） |
| VPN なしの間の ONTAP のセッション表と、各接続の秒数 | 時間 |
| `.local` 以外のドメイン名での DFS のパス | 時間（`.local` を除いた構成の作り直しに約 2 時間かかるため、見送った） |
| VPN なしの `.local` の名前での直接接続 | 時間 |
| Word で通常に開いているだけの文書への、署名付き URL の書き戻し | 時間（書き込み禁止の開き方でだけ確かめた） |
| 書き込み禁止の間の編集が、後から反映される条件 | 技術的に切り分けが難しい（3 回のうち 1 回だけ反映され、違いを特定できていない） |
| Excel と PowerPoint、複数台、大きなファイル | 範囲外 |

---

## 自環境での確認手順

**DFS のフォルダーを開いたときに、端末が紹介を求めているかを、名前空間サーバーで確かめます。** 端末のエラー画面だけでは、止まった段階が分かりません。

| # | 手順 | 確認できること |
|---|---|---|
| 1 | 名前空間サーバーで、紹介の処理件数を控える（下のコマンド） | 比較の基準 |
| 2 | 端末で DFS のパスを開き、フォルダーを開く | 画面の結果 |
| 3 | もう一度、紹介の処理件数を見る | **増えていなければ、端末は紹介を求めていない** |
| 4 | 同じ操作を、ドメインに参加した Windows でも行う | 対照。Windows では増える |

```powershell
$set = Get-Counter -ListSet 'DFS Namespace Service Referrals'
(Get-Counter -Counter $set.Paths).CounterSamples | Where-Object Path -like '*requests processed' | Select-Object Path, CookedValue
```

### 期待結果

```text
対照の Windows でフォルダーを開くと requests processed が増える。端末で増えず、画面が
「Content Unavailable」なら、端末のファイル App が DFS の紹介をたどっていない
```

このコマンドはカウンターを読むだけで、名前空間にも共有にも変更を加えません。

## Read next

[DFS の名前空間から FSx for ONTAP の共有への直接パスへ移す手順](leaving-dfs-for-direct-share-paths.md)

[端末から S3 Access Points に届くには何が要るか？](what-an-endpoint-needs-to-reach-s3-access-points.md)
