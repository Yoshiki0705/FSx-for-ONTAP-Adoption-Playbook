# Kiro から FSx for ONTAP と Bedrock Knowledge Bases を読む MCP サーバー

この例は、Kiro IDE / Kiro CLI / Kiro Crew などの MCP クライアントに、読み取り専用の
3 つのツールを提供します。Amazon FSx for NetApp ONTAP（以下 FSx for ONTAP）の
S3 Access Points に直接接続する機能と、Amazon Bedrock Knowledge Bases の検索を
1 つのプロセスにまとめています。

| ツール | 動作 | 上限 |
|---|---|---|
| `s3ap_list_objects` | 設定した S3 Access Points の alias 配下を一覧 | 1 回 100 キー |
| `s3ap_get_object_text` | 1 オブジェクトを UTF-8 テキストとして取得 | 1 回 64 KiB |
| `bedrock_kb_retrieve` | 設定した Knowledge Base を検索し、引用候補を返す | 1 回 10 件 |

書き込み、削除、任意のバケット指定、任意の Knowledge Base ID 指定はできません。
モデルにはバケット名やアクセスポイント名を選ばせず、MCP 設定の環境変数で固定します。

## 認証とネットワークの境界

- AWS 認証は標準の AWS provider chain を使います。MCP 設定にアクセスキーを書きません。
- `AWS_PROFILE` には、対象 S3 Access Points への `s3:ListBucket` / `s3:GetObject` と、
  Knowledge Base への `bedrock:Retrieve` だけを許す ID を指定します。
- S3 Access Points 側のファイルシステム ID が、オブジェクトアクセスの ONTAP 側 ID に
  なります。元のファイルの ACL は MCP ツールへ自動継承されません。
- インターネット到達の macOS から使う場合と、VPC 内のホストから VPC 起点の
  S3 Access Points を使う場合では、確認できるネットワーク範囲が異なります。
  このサーバー自体はネットワーク経路を作らないため、経路は別に設計します。
- Knowledge Base の検索と、Knowledge Base へのデータ取り込みは別です。
  FSx for ONTAP の S3 Access Points をデータソースにできるかは、Knowledge Base の
  種類とネットワーク起点を含めて確認します。

## Kiro への設定

`mcp.json.example` を `.kiro/settings/mcp.json` に写し、読者の環境の絶対パスと、
実際の alias / Knowledge Base ID に置き換えます。Knowledge Base を使わない場合は、
`BEDROCK_KB_ID` と `BEDROCK_KB_REGION` を省けます。`bedrock_kb_retrieve` 以外の
ツールは動きます。

```json
{
  "mcpServers": {
    "fsx-ontap-readonly": {
      "command": "/usr/bin/python3",
      "args": ["/absolute/path/to/automation/kiro-fsx-mcp/server.py"],
      "env": {
        "AWS_PROFILE": "default",
        "FSX_S3AP_ALIAS": "<access-point-alias>",
        "FSX_S3AP_REGION": "ap-northeast-1",
        "BEDROCK_KB_ID": "<knowledge-base-id>",
        "BEDROCK_KB_REGION": "us-east-1"
      }
    }
  }
}
```

Python には `requirements.txt` の boto3 を入れます。macOS の `/usr/bin/python3` を
使う場合は、boto3 が入っていることを確認してください。

## 確認手順

1. 対象の S3 Access Points に、検証用の小さなテキストオブジェクトを 1 つ置きます。
2. `s3ap_list_objects` に検証用の prefix を渡し、キーが 1 件返ることを確認します。
3. `s3ap_get_object_text` にそのキーを渡し、本文と `truncated: false` を確認します。
4. 存在しない prefix を渡して 0 件になること、許可されていない別の alias を指定する
   引数がないことを確認します。
5. `bedrock_kb_retrieve` に既知の語句を渡し、本文と `location` が返ることを確認します。
   Knowledge Base の同期とは別に、検索 API 自体の確認です。

MCP サーバーは標準入出力で JSON-RPC を受け付けるため、Kiro を起動せずに
`tools/list` と `tools/call` を直接送って切り分けられます。

## 実装の範囲

この例は、公式の FSx for ONTAP 専用 MCP サーバーではありません。汎用 MCP と
AWS SDK を組み合わせた検証用の実装です。Kiro が保証する機能でもありません。
本番利用では、MCP サーバーの供給元、依存パッケージの版固定、ツールの承認、
CloudTrail、プロンプトインジェクションへの対策を別途設計します。
