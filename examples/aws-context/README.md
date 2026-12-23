# AWS Context verification environment for FSx for ONTAP

An environment you create and delete with one CloudFormation template and three scripts, to see what
AWS Context does with data that lives on an Amazon FSx for NetApp ONTAP (FSx for ONTAP) volume.
AWS Context is the AWS service that builds a knowledge graph over your data so that AI agents can
search it and query it. This environment puts the same sample data in two places, behind an FSx for
ONTAP S3 Access Point and in a general purpose Amazon S3 bucket, and runs the same checks against
both, so a difference points at FSx for ONTAP and not at the environment.

Use it to check, in your own account, which of your FSx for ONTAP data AWS Context can reach and
what you have to build around the rest. It is a test bed, not a production design. The results of
one run, with the sources they rest on, are in
[the Japanese note](../../docs/ja/domains/data-utilization/notes/aws-context-paths-from-fsx-for-ontap.md).

Contents: [what it builds](#what-it-builds) · [Regions](#regions) · [before you run](#before-you-run) ·
[steps](#steps) · [cost](#cost) · [checks](#what-the-checks-show) · [IaC boundary](#where-the-template-stops) ·
[existing volume](#using-an-existing-volume) · [teardown](#teardown) · [files](#files) · [not covered](#not-covered)

## What it builds

| Part | Why it is here | Created by |
|---|---|---|
| FSx for ONTAP file system, SVM, volume and an S3 Access Point | The thing under test | `template.yaml` |
| A general purpose S3 bucket with the same sample data | The control. If a check fails here too, the environment is at fault | `template.yaml` |
| Two AWS Glue databases and crawlers, one over the access point and one over the bucket | The structured path. AWS Context reads AWS Glue Data Catalog tables | `template.yaml` |
| Three Amazon Bedrock managed knowledge bases | The unstructured path. AWS Context reads documents only through a managed knowledge base. One uses the S3 connector (control), two use the custom connector, with document ACLs off and on | `template.yaml` |
| Seven IAM roles | The crawler role, the knowledge base service role, an ingestion role and a data access role for each of the two AWS Context paths, and a verifier role that the checks assume to query AWS Context | `template.yaml` |
| AWS Context connections and agent contexts | The service under test | `deploy.sh`, with `aws context` |

No Amazon EC2 instance is created. The sample files are written through the access point with
`PutObject`, so nothing has to reach the ONTAP management endpoint.

## Regions

AWS Context is generally available in **US East (N. Virginia), US West (Oregon) and Europe
(Ireland)** ([announcement](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-context-is-now-generally-available/)).
The user guide states that AWS Context does not support cross-Region access: each data source, AWS Glue
connection and knowledge base must be in the same Region as the agent context
([Cross-Region considerations](https://docs.aws.amazon.com/context/latest/userguide/what-is-cross-region.html)).
So the file system, the S3 Access Point and everything else here must be in one of those three
Regions. `deploy.sh` refuses any other Region unless you pass `--allow-unsupported-region`, which
builds only the storage side.

## Before you run

| Need | How to check | Why |
|---|---|---|
| AWS CLI v2 with the `context` command | `aws context list-connections --generate-cli-skeleton input` | Older releases do not have it. Release 2.44.5 documents it. Point `AWS_CLI` at a newer copy if the one on `PATH` is older |
| `jq` | `jq --version` | The scripts build and read JSON |
| Credentials that can create the resources above, pass the IAM roles, and call AWS Context | `aws sts get-caller-identity` | The scripts run as you. `verify.sh` runs its AWS Context queries as the verifier role (see below) |
| A VPC and subnet in the Region, for a new file system | `aws ec2 describe-subnets` | The stack creates no network. A volume you already run needs neither |
| ONTAP 9.17.1 or later on an existing file system | `aws fsx describe-file-systems` | S3 Access Points need it. A new file system gets a supported version |
| AWS Glue auto-discovery turned on | `aws glue get-catalog-discovery` | AWS Glue sends metadata to AWS Context only from an account that has it on |

AWS Glue auto-discovery is an account and Region setting. When it is on, anyone in the account who is
allowed to search the catalog can find metadata from the other AWS services that take part
([Enabling auto-discovery](https://docs.aws.amazon.com/glue/latest/dg/catalog-auto-discovery.html)).
`deploy.sh` therefore does not turn it on by itself. It stops and tells you, and turns it on only when
you pass `--enable-glue-auto-discovery`. It saves the previous value, and `teardown.sh` restores it.

## Steps

```bash
# 1. See the plan. Nothing is created.
./deploy.sh --region us-east-1 --vpc-id vpc-... --subnet-id subnet-...

# 2. Create it. A new file system takes 15 to 30 minutes.
./deploy.sh --region us-east-1 --vpc-id vpc-... --subnet-id subnet-... --apply --enable-glue-auto-discovery

# 3. Run the checks. The first answers from documents can take about 10 minutes (see below).
./verify.sh --region us-east-1

# 4. Remove everything and check that nothing is left.
./teardown.sh --region us-east-1 --apply --i-understand-this-deletes
```

`deploy.sh` runs these steps in order: check the Region and tools, deploy the stack, write the sample
data through the access point and to the bucket, run both crawlers, create the AWS Context connections
and agent contexts, and then load the documents. The documents come last on purpose. A knowledge base
sends its content to AWS Context when a data source syncs
([Connect a managed knowledge base](https://docs.aws.amazon.com/context/latest/userguide/unstructured-connect-kb.html)),
so content synced before the connection exists is not sent.

`verify.sh` writes its results to `${CTX_STATE_DIR:-~/.local/state/aws-context-verify}/<stack>-<Region>/results/`
as JSON. Each check records the expected result, the observed result, and whether they agree.

## Cost

Prices are from the AWS Price List API for `us-east-1`, on-demand, read on 2026-12-22. The file system
is first-generation Single-AZ (`Single-AZ_2N` rows). Hourly figures divide the monthly price by 730
hours. The file system cannot be stopped, so it bills until teardown finishes.

| Item | Price | At the defaults, per hour |
|---|---|---|
| FSx for ONTAP SSD storage | $0.125 per GB-month, 1,024 GB | $0.175 |
| FSx for ONTAP throughput capacity | $0.72 per MBps-month, 128 MBps | $0.126 |
| SSD IOPS | 3 IOPS per GB are included; only more is charged | $0 |
| **File system total** | | **about $0.30** |

| Item | Price |
|---|---|
| AWS Context agent operations (`ExecuteSql`, `AgenticRetrieve`, search) | $0.04 per agent unit. 3,750 units are free in the first 30 days ([pricing](https://aws.amazon.com/data/context/pricing/)) |
| AWS Context graph storage | Free for graphs built from supported AWS structured data services. $5 per GB-month for other sources, in memory, billed per hour |
| Amazon S3 requests and data transfer through the S3 Access Point | Billed by Amazon S3, in addition to the FSx for ONTAP charges ([announcement](https://aws.amazon.com/jp/blogs/aws/amazon-fsx-for-netapp-ontap-now-integrates-with-amazon-s3-for-seamless-data-access/)) |
| Amazon Bedrock managed knowledge bases, AWS Glue crawler runs, S3 | See the [Amazon Bedrock](https://aws.amazon.com/bedrock/pricing/), [AWS Glue](https://aws.amazon.com/glue/pricing/) and [Amazon S3](https://aws.amazon.com/s3/pricing/) pricing pages. The sample data is a few kilobytes |

A six-hour session costs about $1.80 for the file system. Leaving it for a day costs about $7.20.

## Why the queries run as a role

AWS Context refuses to query a Glue table for a sign-in that uses the legacy experience of trusted
identity propagation in IAM Identity Center. `ExecuteSql` returns `AccessDeniedException` with the
message that the Glue Data Catalog source was not queried for that reason, and tells you to turn on
the simplified experience in IAM Identity Center and sign in again. That setting belongs to the
Identity Center instance, so this environment does not change it. `verify.sh` assumes the
`VerifierRole` the stack creates and runs `ExecuteSql` and `AgenticRetrieve` with that role's
credentials. The credentials stay in the script's memory. If your own sign-in is on the simplified
experience, or you run as an IAM role, nothing changes for you.

## What the checks show

| # | Check | Control | What a reader learns |
|---|---|---|---|
| 1 | `PutObjectAnnotation` on the access point and on the bucket | The bucket | Whether S3 Annotations, one of the inputs AWS Context takes, can be written to FSx for ONTAP data. The access point compatibility table lists it as not supported |
| 2 | AWS Glue tables created by a crawler over each source, then `ExecuteSql` through AWS Context, compared with the totals computed from the CSV | The bucket | Whether a table whose data is on FSx for ONTAP can be queried through AWS Context, and which IAM permissions that needs |
| 3 | The S3 connector of a managed knowledge base pointed at the access point alias | The S3 connector over the bucket | Whether the knowledge base accepts an access point where its documentation asks for a general purpose bucket |
| 4 | A question answered from documents that arrived through the S3 connector, the custom connector with ACLs off, and the custom connector with ACLs on | The S3 connector over the bucket | Whether the custom connector is a working way to feed FSx for ONTAP documents to AWS Context, and what a caller without a matching identity gets when ACLs are on |
| 5 | A direct knowledge base search with ACLs on, as an allowed user, a denied user and no user | The same search with ACLs off | That the ACL list you send decides who sees a document, and that a search with no user gets nothing |

Check 4 with ACLs on is an observation, not a pass or fail. The ACL entries are user email addresses
that you supply, and AWS Context is queried as an IAM role, not as a user whose identity matches an
entry. Check 5 passes the email addresses directly to the knowledge base.
Nothing here tests how a signed-in user's identity reaches the knowledge base. See
[Not covered](#not-covered).

The structured path needs no wait: `ExecuteSql` answers shortly after the agent context is `ACTIVE`.
Plain-language answers need the graph, which AWS Context fills after AWS Glue sends metadata, and an AWS
walkthrough of the same service reports about ten minutes for that
([AWS Builder Center](https://builder.aws.com/content/3NJmt0aguRnTP52vfzjS29SJ2yC/how-to-set-up-aws-context-with-aws-glue-iam-and-mcp-and-query-your-data-from-claude-code)).
`verify.sh --graph-wait` sets how long it waits before it records an empty answer.

## Where the template stops

| Resource | Declared in | Why |
|---|---|---|
| FSx for ONTAP file system, SVM, volume, S3 Access Point | `template.yaml` | CloudFormation has these resource types |
| Amazon Bedrock managed knowledge bases and their data sources, including the S3 and custom connectors | `template.yaml` | `AWS::Bedrock::KnowledgeBase` takes `Type: MANAGED`, and `AWS::Bedrock::DataSource` takes `MANAGED_KNOWLEDGE_BASE_CONNECTOR` |
| AWS Context connections and agent contexts | `deploy.sh` | No `AWS::Context::*` resource type appears in the CloudFormation template reference (searched 2026-12-22). If one is added, move the `aws context` calls into the template |
| The S3 connector pointed at the access point alias | `verify.sh` | It is an expected rejection. A stack that expects one of its resources to fail would roll back and show nothing |
| AWS Glue auto-discovery | `deploy.sh`, `teardown.sh` | It is an account and Region setting, not part of this environment |

The stack creates no network, never sets `FsxAdminPassword`, and opens no path to the ONTAP management
endpoint. The file system's security group has no inbound rule.

## Using an existing volume

Pass `--existing-volume-id fsvol-...` to attach the S3 Access Point to a volume you already run, and
leave out `--vpc-id` and `--subnet-id`. The stack then creates no file system, SVM or volume, only the
access point and the rest of the environment. Requirements:

- The volume is in one of the AWS Context Regions, in the same account.
- The file system runs ONTAP 9.17.1 or later, and the volume has a junction path.
- Requests through the access point are authorized as one UNIX user (`--access-point-user`, default
  `root`). The access point does not carry the caller's file permissions, so that user's access is the
  ceiling of what AWS Context and the crawlers can read. Use a narrower user than `root` on real data.

Deleting the stack in this mode removes the access point and leaves the volume and file system alone.

## Teardown

`teardown.sh` removes, in order: the agent contexts, the connections, any extra data source
`verify.sh` created, the bucket contents, and the stack. It then restores the AWS Glue auto-discovery
setting `deploy.sh` changed, and lists anything still present by name prefix and by the tag
`Purpose=aws-context-verify`. It exits non-zero if something remains, and stops if a listing fails, so
a refused call is never read as "nothing left".

A volume that had an S3 Access Point attached cannot be removed with the ONTAP CLI, which refuses
because the access point's internal bucket is still associated with it. The Amazon FSx API, which
CloudFormation uses, removes it. Do not delete such a volume from the ONTAP side.

## Files

| File | Purpose |
|---|---|
| `template.yaml` | The stack. `cfn-lint` clean |
| `deploy.sh` | Plan, stack, sample data, crawls, AWS Context resources, documents |
| `verify.sh` | The five checks, with results as JSON. `--only 3,5` runs some of them |
| `teardown.sh` | Deletes everything and checks for leftovers |
| `lib.sh` | Helpers the three scripts share |
| `sample-data/` | A 12-row CSV, three short documents, and the document ACLs |

`scripts/tests/test_aws_context_example_scripts.py` checks that the scripts refuse bad input before
any AWS call, that `deploy.sh` and `teardown.sh` without `--apply` print a plan and change nothing,
and that the stack outputs the scripts read exist.

## Not covered

- How a signed-in user's identity (IAM Identity Center, SAML or OIDC) reaches a knowledge base with
  ACLs on. The ACL result in check 4 is for an IAM role caller.
- Third-party catalogs, and the sources AWS Context lists as preview.
- Volumes of data larger than the sample, and how long ingestion takes at scale.
- Production design: network isolation of the access point (`NetworkOrigin`), narrower IAM policies,
  encryption with a key you manage in AWS KMS, and monitoring.
