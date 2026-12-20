---
title: DFS の名前空間から FSx for ONTAP の共有への直接パスへ移す手順 — 別名、グループポリシー、DFS の削除を順に実測した
lifecycle: [migrate, operate]
domains: [client-access]
evidence: verified
verified_on: 2026-12-20
region: ap-northeast-1
lang: ja
---
# DFS の名前空間をやめて、FSx for ONTAP の共有を直接のパスで使うには？

別名を作り、グループポリシーの接続先を書き換え、使われなくなったことを確かめてから、DFS を削除します。
<!-- lang-switcher:start -->
🌐 [日本語](leaving-dfs-for-direct-share-paths.md) | [English](../../../../en/domains/client-access/notes/leaving-dfs-for-direct-share-paths.md) | [🏠 リポジトリトップ](../../../../../README.md)
<!-- lang-switcher:end -->

## このノートで学べること

- DFS の名前空間の配下にある Amazon FSx for NetApp ONTAP の共有を、SVM の別名のパスへ移し、DFS を削除するまでの 6 つの手順と、各手順で実測した結果
- グループポリシーの接続先を書き換えたとき、Windows の端末でいつ切り替わるか（ドライブ割り当てとログオンスクリプトで違う）
- iPhone のファイル App が、別名のパスで DFS の削除の前後に開けたこと

## このノートが答えないこと

- 1 つの DFS フォルダーに参照先が複数ある構成と、DFS レプリケーション（検証環境にない構成）
- Kerberos で別名に接続する iPhone（iPhone は NTLMv2 で接続した）と、iPad
- 性能と費用

## 前提レベル

intermediate

## 本文

<a id="dfs-の名前空間をやめて-fsx-for-ontap-の共有を直接のパスで使うには"></a>
[🏠 リポジトリトップ](../../../../../README.md) | [Domain — クライアントアクセス](../README.md)

---

### 結論

**移行の対象はデータではなく、利用者が使う接続先の名前です。** DFS の名前空間は、パスから共有への対応表を名前空間サーバーが持つ仕組みで、FSx for ONTAP のボリュームには DFS の設定がありません。ボリュームを移しても、端末が DFS のパスを指していれば状況は変わりません。接続先を SVM の共有を指す別名へ書き換え、DFS を削除します。

| 順 | 手順 | 戻せるか | 検証環境での結果 |
|---|---|---|---|
| 1 | 現状の確認（名前空間の構成、DFS のパスを書いている場所） | 読み取りのみ | 利用者の環境で行う手順。検証環境では名前空間を自分で作ったため、省いた |
| 2 | SVM に別名を作る（NetBIOS 別名、DNS の CNAME、SPN） | 削除で戻る | 作れた。CNAME が 2 台のドメインコントローラーに届くまで約 3〜4 分 |
| 3 | グループポリシーの接続先を、別名のパスへ書き換える | 書き戻しで戻る | ドライブ割り当ては稼働中に切り替わり、ログオンスクリプトは再ログオンで切り替わった |
| 4 | 端末が別名を使っていることと、DFS が使われなくなったことを確かめる | 読み取りのみ | Windows は別名の Kerberos チケットを確認。iPhone は別名で文書を開けた |
| 5 | DFS のフォルダーを削除する | 作り直しで戻る（データには触れない） | 削除後も、別名と SVM の直接のパスの文書が見えた |
| 6 | DFS のルートを削除する | 作り直しで戻る | 削除後、iPhone で文書が見え、Word で開けた。作り直しは約 1 秒ずつ |

> **区分**: `verified` — 2026-12-18 と 12-20、ap-northeast-1、FSx for ONTAP は第 1 世代 Single-AZ、AWS Managed Microsoft AD（`.local` で終わるドメイン名）、端末は Windows 1 台と iPhone 1 台（iOS 27.2.1）の実測です。
> **各観測は 1 回です。** 回数を重ねた結果ではありません。

---

### 検証の構成

| 項目 | 内容 |
|---|---|
| 名前空間 | ドメインベースの DFS の名前空間。名前空間サーバーは Windows Server 1 台。フォルダー `ontap` の参照先は、SVM の共有 `nippo` の中のフォルダー |
| FSx for ONTAP | 既存のファイルシステムに SVM を 1 つ追加。SMB サーバーは Active Directory に参加 |
| 利用者のグループ | 検証用のドメインユーザーと、共有のフォルダーに変更を許可したグループ 1 つ |
| 端末 | ドメインに参加した Windows 1 台（自動ログオンで実サインイン）と、iPhone 1 台（VPN 接続中） |
| 別名 | `fsontap-alias`（SVM を指す別名） |

---

### 手順 2: SVM の別名

**3 つを揃えます。** どれかが欠けると、端末が別名で接続できません。

1. ONTAP の SMB サーバーに NetBIOS 別名を追加する（CLI の `vserver cifs add-netbios-aliases` に相当。検証では ONTAP REST の private CLI 経由で実行した）
2. ドメインの DNS に、別名の CNAME を作り、SVM の SMB の DNS 名を指す
3. SVM のコンピューターオブジェクトに、`HOST/<別名>` と `HOST/<別名>.<ドメイン名>` の SPN を登録する

```powershell
Set-ADComputer -Identity <SVM の NetBIOS 名> -ServicePrincipalNames @{ Add = "HOST/<別名>", "HOST/<別名>.<ドメイン名>" }
```

**CNAME は、作ったドメインコントローラーから、もう 1 台に届くまで約 3〜4 分かかりました。** 届く前に別名を引いた端末は「名前が見つからない」になります。2 台とも別名を引けることを確かめてから、手順 3 に進みます。
Kerberos で別名に接続するには、別名の SPN が要ります。この検証では、SPN を登録したうえで、Windows の端末が別名の Kerberos チケットを取れることを確認しました。SPN を登録しない対照は、測っていません。

---

### 手順 3: グループポリシーの接続先の書き換え

**ドライブ割り当て（Group Policy Preferences）と、ログオンスクリプトで、切り替わる時期が違いました。**

| 設定の種類 | 稼働中のセッションで `gpupdate /target:user /force` | 再ログオン |
|---|---|---|
| ドライブ割り当て（H:） | 別名に切り替わった（サインアウト不要） | 別名 |
| ログオンスクリプトで割り当てたドライブ（J:） | 切り替わらなかった | 別名。Kerberos チケット `cifs/<別名>` を確認 |

ログオンスクリプトでドライブを割り当てている環境では、利用者が再ログオンするまで、DFS のパスの接続が残ります。**手順 5 の前に、再ログオンが一巡する時間を見込みます。**
ログオンスクリプトは、NETLOGON に置けませんでした（検証のディレクトリの管理者に書き込み権限がない）。グループポリシーのフォルダー（`SYSVOL\...\Policies\{GUID}\User\Scripts\Logon`）に置くと動きました。

---

### 手順 4: 別名の使用と DFS の不使用の確認

| 端末 | 確認の方法 | 結果 |
|---|---|---|
| Windows | `net use` の接続先と、`klist` の Kerberos チケット | 再ログオンの後、2 つのドライブとも別名を指し、`cifs/<別名>` のチケットがあった |
| iPhone | ファイル App の「サーバへ接続」で `smb://<別名>.<ドメイン名>/<共有名>` を開き、フォルダーの中の文書を見る | 文書が見えた。ONTAP 側のセッションは、`ipad-u1`（検証用ユーザー）の NTLMv2 で、SMB 3.1.1 |

**iPhone は、別名でも Kerberos ではなく NTLMv2 で接続しました。** SPN は、Kerberos を使う Windows の端末のために置くものです。
**最初の接続で 1 回、「Content Unavailable」になりました。** 同じ別名を、接続を切って開き直す操作 5 回（VPN の接続し直しを含む）では、すべて見えました。最初の 1 回の原因は特定できていません。
DFS が使われなくなったことは、名前空間サーバーの `DFS Namespace Service Referrals` の `requests processed` が増えなくなることで確かめます。このカウンターを使った切り分けは、[iPhone のファイル App が DFS をたどれない原因の確認](ios-files-app-and-dfs-namespaces.md)に手順があります。**増えなくなってから、どれだけ待てば十分かは、業務の周期（月次の処理など）で決まります。** 検証環境では、その待ち時間を測っていません。

---

### 手順 5 と 6: DFS の削除

**名前空間のエントリーだけを消し、共有のデータには触れません。** フォルダー、ルートの順に削除します。

```powershell
Remove-DfsnFolder -Path '\\<ドメイン名>\<ルート>\<フォルダー>' -Force
Remove-DfsnRoot   -Path '\\<ドメイン名>\<ルート>' -Force
```

| 削除の段階 | 結果 |
|---|---|
| フォルダーの削除後 | iPhone は別名のパスで文書が見えた。Windows は、SVM のパスで同じ文書 2 本を一覧できた。DFS のパスは「存在しない」 |
| ルートの削除後 | 名前空間は存在しなくなった。iPhone は、別名の接続を切って開き直し、文書が見えて、Word で開けた |

---

### DFS に戻す場合

**ルートとフォルダーを作り直します。** `New-DfsnRoot` と `New-DfsnFolder` で、どちらも約 1 秒でした。作り直した後、Windows の端末から、DFS のパスで文書を一覧できました。グループポリシーの接続先の書き戻しは、書き換えと同じ手順です（DFS のパスを入れて実行し、DFS のパスで接続することは確かめた）。

---

### 測っていないこと

| 項目 | 理由の区分 |
|---|---|
| 最初の別名の接続が「Content Unavailable」になった原因 | 技術的に難しい（開き直し 5 回で再現せず、端末側の記録がない） |
| `.local` 以外のドメイン名での動作 | 時間（作り直しに約 2 時間かかる） |
| 参照先が複数ある DFS、DFS レプリケーション、スタンドアロンの名前空間 | 範囲外（検証環境にない構成） |
| SPN を登録しない場合の Windows の接続（対照） | 時間 |
| Kerberos で別名に接続する iPhone | 技術的に難しい（iPhone が NTLMv2 を選ぶ条件を、検証していない） |
| iPad（iPadOS）、iPhone 以外の端末 | 機材がない |
| 多数の端末で、CNAME の反映と再ログオンが完了するまでの時間 | 範囲外（Windows 1 台と iPhone 1 台のみ） |
| 手順 4 で、DFS の紹介が増えなくなるまでの待ち時間 | 時間 |

---

## 自環境での確認手順

**環境ごとに確かめる点は、別名が引けることと、別名のパスで文書が開けることです。** 変更を加える手順の前に、読み取りだけで確かめられます。

| # | 手順 | 確認できること |
|---|---|---|
| 1 | 端末で、別名を引く（`Resolve-DnsName <別名>.<ドメイン名>`、2 台のドメインコントローラーのそれぞれを `-Server` に指定） | CNAME が 2 台に届いている |
| 2 | 端末で、別名のパスの一覧を取る（`Get-ChildItem \\<別名>.<ドメイン名>\<共有名>`） | NetBIOS 別名と SPN が、接続できる状態にある |
| 3 | 端末で `klist` を実行する | Windows が Kerberos で接続している（`cifs/<別名>`） |

```powershell
Resolve-DnsName -Name '<別名>.<ドメイン名>' -Server '<ドメインコントローラーの IP>' -DnsOnly
Get-ChildItem -LiteralPath '\\<別名>.<ドメイン名>\<共有名>'
klist
```

### 期待結果

```text
2 台のドメインコントローラーとも CNAME を返し、別名のパスの一覧で文書が見える。
接続後、klist に cifs/<別名> のチケットが出る（Windows の端末）
```

これらのコマンドは読み取りだけで、DNS、SPN、名前空間に変更を加えません。

## Read next

[iPhone のファイル App は DFS のフォルダーをたどれない](ios-files-app-and-dfs-namespaces.md)
