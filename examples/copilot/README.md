# AWS-side environment for reading FSx for ONTAP documents from Microsoft Copilot

Two CloudFormation templates and five scripts that build the AWS side of a Microsoft Copilot

integration: an Amazon Bedrock knowledge base over an Amazon FSx for NetApp ONTAP (FSx for ONTAP)

S3 Access Point, and an Amazon Bedrock AgentCore gateway that narrows results by the caller's group.

Copilot Studio is not part of this environment. You connect it by hand, after the gateway exists.

The results of one run are in

[the Japanese note](../../docs/ja/domains/data-utilization/notes/copilot-paths-from-fsx-for-ontap.md).

## What it builds

| Part | Why it is here | Created by |
|---|---|---|
| A 1 GiB volume on an existing UNIX SVM, and an S3 Access Point (Internet origin) | The data under test | `template.yaml` |
| An Amazon S3 Vectors index and a knowledge base (Titan Text Embeddings v2) | Reads the documents through the access point | `template.yaml` |
| Three fictional documents and their metadata files | Two for everyone, one for the finance group | `generate-sample-data.sh`, `deploy.sh` |
| An Amazon Cognito user pool, an AgentCore gateway (`CUSTOM_JWT`), a request interceptor and a Lambda tool | Narrows results by the caller's group | `gateway-template.yaml` |

No file system is created. The SVM must already exist and run ONTAP 9.17.1 or later.

## Steps

1. `./deploy.sh --region ap-northeast-1 --svm-id svm-...` prints the plan. Add `--apply` to build.
2. `./verify.sh --region ap-northeast-1` checks ingestion, citations, filtering, and the effect of an update and a delete.
3. `./verify-gateway.sh --region ap-northeast-1` checks results per user, the argument replacement, and the `401` without a token.
4. To connect Copilot Studio, set the stack parameter `CallbackUrl` to the URL that Copilot Studio shows after you create the connection, and update the stack.
5. `./teardown.sh --region ap-northeast-1 --apply --i-understand-this-deletes` removes everything and checks that nothing is left.

## Cost

The 1 GiB volume uses capacity on the existing file system. Amazon S3 Vectors, the embeddings, the gateway and Lambda are billed by use and were small in the run recorded in the note. They keep running until teardown.

## Not covered

Microsoft Entra ID tokens, large document sets, and any Copilot-side behavior.
