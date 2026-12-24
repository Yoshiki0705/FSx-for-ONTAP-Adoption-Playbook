---
title: S3 Access Point authorization design — evaluation order and the two layers that narrow access
lifecycle: [design, build, operate]
domains: [security-governance, data-utilization]
evidence: verified
verified_on: 2026-08-18
ontap_version: 9.18.1P3D1
region: ap-northeast-1
lang: en
---

# Which of the two layers narrows an S3 Access Point?

An access point policy does not narrow access. An explicit deny and file-system permissions do.

<!-- lang-switcher:start -->
🌐 [日本語](../../../../ja/domains/security-governance/notes/access-point-authorization-layers.md) | [English](access-point-authorization-layers.md) | [🏠 Repository home](../../../README.md)
<!-- lang-switcher:end -->

## What you will learn

- That writing a narrower `Allow` in an access point policy does not narrow access; an explicit deny does
- That AWS-side authorization (Layer 1) and file-system permissions (Layer 2) are evaluated independently
- That a file created on an NTFS volume by ingesting with `CopyObject` (bucket to access point) has the same owner, ACL and ONTAP audit record as one written with `PutObject`, on both a workgroup SVM and an AD-joined SVM
- That an LDAP UNIX user can be the access point's user (`ldap` must be in `nsswitch`, and data operations continued while LDAP was stopped), and that on a UNIX volume an NFSv4 audit ACE makes the ONTAP audit record them
- That an OIDC caller's identity stays in CloudTrail and does not reach the file side (the ONTAP audit and the file owner), and that SAML and narrowing OIDC by group take the same shape
- When a changed LDAP `uidNumber` reaches an access point, whether LDAPS and STARTTLS work, what an AD domain user name needs to be used for a UNIX access point, what an SSE-KMS source needs, and how long Deep Archive and serial restore waits take
- That an FSx for ONTAP access point could not be given as the target of an S3 Access Grants grant

## What this note does not answer

- The reproducibility of policy evaluation across accounts or on NTFS volumes
- The lockout from writing `s3:*` in a `Deny` (not measured)

## Prerequisite level

advanced

## Body

<a id="s3-access-point-authorization-design--evaluation-order-and-the-two-layers-that-narrow-access"></a>

[🏠 Repository Top](../../../README.md) | [Domain — Security & Governance](../README.md)

> This is the English translation. Japanese is authoritative for technical accuracy. Please report any discrepancy.

---

### Conclusion

**There is no "bucket policy" for an Amazon FSx for NetApp ONTAP S3 Access Point.** No S3 bucket sits behind it, so there is nothing for `put-bucket-policy` to target. What you configure is an **access point policy** (an IAM resource policy).

A request passes through **two layers in order.** Each layer evaluates something different, and **each layer narrows access by a different mechanism.**

| Layer | What it evaluates | What narrows access here |
|---|---|---|
| **Layer 1 — AWS-side IAM authorization** | The calling principal and the `s3:` action | **An explicit `Deny`** |
| **Layer 2 — file-system permissions** | What the identity bound to the access point (a UNIX or Windows user) may do to the files on that volume | **Mode bits / ACLs** |

**A request has to clear both to reach data.** And **neither layer subtracts from the other.** An operation Layer 1 permits can be refused by Layer 2, and the reverse.

Within Layer 1 there is one point that misleads designs. **Within the same account, writing a narrower `Allow` in an access point policy does not narrow anything.**

**This is not FSx-for-ONTAP-specific behaviour.** In AWS policy evaluation, a same-account request is decided on the **union** of the identity-based and the resource-based policy: if either allows it, it goes through. An access point policy is a resource-based policy, so **the caller's own permissions are enough on their own.**

| Evaluation order | Why it matters here |
|---|---|
| 0. **Network origin check** | On a VPC-origin access point, a request that does not arrive through a VPC endpoint in the bound VPC is refused **before any policy is evaluated** |
| 1. Default is an **implicit deny** | Nothing gets through if nothing is written |
| 2. **One explicit `Deny` anywhere settles it as a deny** | **This is how you narrow within Layer 1** |
| 3. Organizations RCPs / SCPs | Access can be stopped from outside the account |
| 4. Identity-based and resource-based (**union within an account, both required across accounts**) | **Writing a narrow `Allow` is not narrowing** |
| 4'. **VPC endpoint policy** | If the request traverses a VPC endpoint, **that policy must allow it too**. The default allows everything, so it only bites once you scope it |

> **The VPC endpoint policy is the easiest layer to miss.** Its default allows all S3 actions on all
> resources, so it is invisible in an environment that has not scoped it. **Scope the endpoint policy
> first and add an access point later, and the new access point ARN is not in the allowed set —
> `AccessDenied`.** This layer is documented by AWS; it was not measured here.

The whole order, and a table that works back from a symptom to the layer that refused, is in [How a request through an S3 access point is decided](../../../../ja/reference/decision-trees/access-point-authorization.md) (日本語). **This note covers the confirmation of each of those steps in a live environment, and how to write the policy.**

So **to narrow within Layer 1 you write an explicit `Deny`. And the way you write it matters.** Building an exception with `NotPrincipal` **denied the very principal it was meant to exempt.** The form to use is a `Condition` with `StringNotEquals` on `aws:PrincipalArn`.

> **Evidence**: `verified` (2026-08-17 and 2026-08-18, `ap-northeast-1`, ONTAP `9.18.1P3D1`).
> Layer 1 was measured on a UNIX-security-style volume, across three access points spanning Internet
> and VPC origins, with four principals: an IAM user, an assumed role, an EC2 instance role, and
> **a principal in an account belonging to a different AWS organization**. Layer 2 and the audit
> behaviour were measured on a dedicated verification SVM carrying one UNIX and one NTFS volume,
> a local UNIX user and a local Windows user.
> **One item below was not measured.** The `aws:SecureTransport` deny branch is
> structurally unreachable ([why](#awssecuretransport-never-reaches-its-deny-branch)). The JSON below
> is what was actually applied during verification, with only the account ID and the network
> identifiers replaced by placeholders.

---

### What You Are Actually Configuring

| Item | Detail |
|---|---|
| The thing you set | An access point policy (IAM resource policy). **Not a bucket policy** |
| Path at creation | The Amazon FSx console, or `S3AccessPoint.Policy` on `CreateAndAttachS3AccessPoint` |
| Path for an existing access point | **The S3 side** (`aws s3control put-access-point-policy` / `delete-access-point-policy`). Amazon FSx exposes no update API |
| Permission required | `s3:PutAccessPointPolicy` |
| Block Public Access | **Always on, and cannot be changed** |
| Policy size limit | 20 KB (read it together with the [measurement below](#the-policy-size-limit-is-checked-after-normalization)) |

**The split in change paths matters operationally.** The access point is created through the Amazon FSx API; the policy is turned through the S3 API. If you create the access point from a template and later rewrite its policy on the S3 side, the template and the live resource diverge.

---

### Layer 1 — What the Union Implies

**Designing on the assumption that "only what the access point policy lists gets through" leaves more open than intended.** All five rows below are predictable from step 4, the same-account union. **Read them as a record of the model holding, not as surprises.**

| Policy | Caller | Operation | Result | Explained by |
|---|---|---|---|---|
| none | IAM user | `GetObject` | succeeds | step 4 (the identity-based policy alone supplies the allow) |
| none | IAM user | `ListObjectsV2` | succeeds | same |
| `Allow` role only (`GetObject`, `ListBucket`) | IAM user (**not listed**) | `GetObject` | **succeeds** | step 4 (absent from the access point policy, present in the identity-based one) |
| same | role | `GetObject` | succeeds | step 4 |
| same | role | `PutObject` (**action not listed**) | **succeeds** | step 4 (the action set is decided by the union too) |

If the caller's identity-based policy permits the action, the request goes through. **An access point policy is a place to grant additional access, not a place to narrow it down.**

**The place to narrow is step 2.** An explicit `Deny` is evaluated first and stops the evaluation when it matches. So the narrowing operation is "write an explicit `Deny`", not "write a tighter `Allow`".

> **Security note**: "I created the access point and allowed reads only, so nothing can write
> through it" does not hold. A principal with administrative permissions writes anyway.
> **To make writes impossible, either write an explicit `Deny` or bind the access point to an
> identity that holds no write permission in Layer 2.** The second option is covered in
> [S3 Access Point authorizes every request as one identity](../../../../ja/domains/data-utilization/notes/reaching-data-without-copies.md) (日本語).

---

### Two Ways to Write an Explicit Deny in Layer 1 — Avoid `NotPrincipal`

**`Deny` + `NotPrincipal` denied the principals named as exceptions.** The table shows what has to be listed before an exception actually holds.

| Listed in `NotPrincipal` | IAM user | assumed role |
|---|---|---|
| the IAM user ARN alone | **denied** | denied |
| the IAM user ARN + **the account ARN** | succeeds | denied |
| role ARN + account ARN | denied | **denied** |
| assumed-role session ARN + account ARN | denied | **denied** |
| role ARN + session ARN (no account ARN) | denied | **denied** |
| role ARN + session ARN + **account ARN** | denied | succeeds |

Two things follow.

1. **The account ARN (`arn:aws:iam::<account>:root`) has to be listed as well.** Naming the principal alone does not create an exception. The first row is the control that shows it.
2. **For a role, both the role ARN and the assumed-role session ARN are needed.** The session name is chosen at `AssumeRole` time, and **`NotPrincipal` does not accept wildcards** — so "this role, any session" cannot be expressed.

**That rules `NotPrincipal` out for any design that targets a role.** Use this instead.

| Form | Depends on the session name | Verdict |
|---|---|---|
| `Deny` + `NotPrincipal` | Only holds if the session name is fixed | do not use |
| `Deny` + `Condition` `StringNotEquals` `aws:PrincipalArn` | **No** | **use this** |

`aws:PrincipalArn` resolves to the **role's** ARN for an assumed-role session. Three different session names (`s3ap-verify`, `other-session`, `ci-run-12345`) produced the same verdict.

> **Security note**: putting `s3:*` in a `Deny` whose `Resource` is the access point ARN also
> covers `s3:PutAccessPointPolicy` and `s3:DeleteAccessPointPolicy`, because those operations act
> on the same ARN — **which risks locking you out of policy administration.** Every example in this
> note scopes its `Deny` to data operations (`GetObject` / `PutObject` / `DeleteObject` /
> `ListBucket`). **That lockout was not measured**; recovery might require re-creating the access
> point, so it was deliberately not attempted.

---

### Configuration Examples — Six Patterns

**The account ID is `123456789012`; VPC, endpoint, and organization identifiers are placeholders.** The Region is left as `ap-northeast-1`, matching the verification environment.

#### 1. Allow reads for one role only

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowPipelineRoleReadOnly",
      "Effect": "Allow",
      "Principal": {"AWS": "arn:aws:iam::123456789012:role/AnalyticsPipelineRole"},
      "Action": ["s3:GetObject", "s3:ListBucket"],
      "Resource": [
        "arn:aws:s3:ap-northeast-1:123456789012:accesspoint/my-fsxn-ap",
        "arn:aws:s3:ap-northeast-1:123456789012:accesspoint/my-fsxn-ap/object/*"
      ]
    },
    {
      "Sid": "DenyAnyPrincipalOutsideTheAllowList",
      "Effect": "Deny",
      "Principal": "*",
      "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject", "s3:ListBucket"],
      "Resource": [
        "arn:aws:s3:ap-northeast-1:123456789012:accesspoint/my-fsxn-ap",
        "arn:aws:s3:ap-northeast-1:123456789012:accesspoint/my-fsxn-ap/object/*"
      ],
      "Condition": {
        "StringNotEquals": {
          "aws:PrincipalArn": "arn:aws:iam::123456789012:role/AnalyticsPipelineRole"
        }
      }
    }
  ]
}
```

**The `Deny` half is the substance.** Keep only the top half and, per the table above, other principals still get through.

Measured: the named role succeeds; an IAM user with administrative permissions that is not named gets `AccessDenied`.

#### 2. Allow writes

Add `s3:PutObject` to the `Allow` action list in example 1 and leave the `Deny` alone. **Do not remove `s3:PutObject` from the `Deny` action list.** Removing it lets principals other than the allowed one write.

| Use | `Allow` actions |
|---|---|
| Read-only pipeline | `s3:GetObject`, `s3:ListBucket` |
| Used as an output destination | `s3:GetObject`, `s3:ListBucket`, `s3:PutObject` |
| Generations get removed as part of operations | the above + `s3:DeleteObject` |

**The firmer way to stop writes is to bind the access point to a read-only file system identity.** Choose that when you do not want a state where one policy edit re-enables writing.

#### 3. Restrict to one VPC endpoint

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowInstanceRoleRead",
      "Effect": "Allow",
      "Principal": {"AWS": "arn:aws:iam::123456789012:role/AppInstanceRole"},
      "Action": ["s3:GetObject", "s3:ListBucket"],
      "Resource": [
        "arn:aws:s3:ap-northeast-1:123456789012:accesspoint/my-fsxn-ap",
        "arn:aws:s3:ap-northeast-1:123456789012:accesspoint/my-fsxn-ap/object/*"
      ]
    },
    {
      "Sid": "DenyUnlessThroughTheExpectedVpcEndpoint",
      "Effect": "Deny",
      "Principal": "*",
      "Action": ["s3:GetObject", "s3:ListBucket"],
      "Resource": [
        "arn:aws:s3:ap-northeast-1:123456789012:accesspoint/my-fsxn-ap",
        "arn:aws:s3:ap-northeast-1:123456789012:accesspoint/my-fsxn-ap/object/*"
      ],
      "Condition": {
        "StringNotEquals": {"aws:SourceVpce": "vpce-0123456789abcdef0"}
      }
    }
  ]
}
```

**The access point measured here has `NetworkOrigin: Internet`** (`VpcConfiguration` null), reached from an EC2 instance inside the VPC **through an S3 Gateway endpoint**. Both sides were measured from the same client, changing only the condition value.

| Condition value | From EC2 in the VPC (via the gateway endpoint) | From outside the VPC |
|---|---|---|
| The real gateway endpoint ID | `ListBucket` and `GetObject` both succeed | denied |
| A non-existent endpoint ID | **denied** | — |

**The second row is the control.** Without it, the first row's success would not distinguish "the value matched" from "the condition is not evaluated on an Internet-origin access point". **Changing only the value to a non-existent ID denied the same EC2 instance**, so `aws:SourceVpce` really is populated with the gateway endpoint ID.

The caller subnet's route table carries **both an IGW default route and an S3 prefix-list route**; for S3 destinations the prefix-list route is the more specific match.

> **An `Internet` origin access point is not unreachable from a gateway endpoint.** The rows above are
> measured on one (measured 2026-08-17, reproduced 2026-08-18 with the control added). **What decides
> reachability is the caller subnet's routing, not the origin type.** AWS also states that using
> `aws:SourceVpc` with an internet-origin access point requires a VPC endpoint, because otherwise the
> key is not populated ([source](#primary-sources)).
>
> **Gateway endpoints do not route traffic that enters the VPC from outside.** Callers arriving over
> VPN, Direct Connect, Transit Gateway or VPC peering need an **Interface** endpoint when the design
> requires a private path. If only on-premises callers get `AccessDenied`, this is a possible cause.
> That is documented by AWS.

The denial text contains `with an explicit deny in a resource-based policy`, which **separates this cause from a missing IAM grant.** Worth remembering as a triage signal.

**This is a different mechanism from `NetworkOrigin`.** `NetworkOrigin` cannot be changed after creation; this condition lives in the policy and can. **A VPC origin behaves as an explicit deny for requests whose `aws:SourceVpc` does not match the bound VPC** (documented by AWS). The same result can be written as a policy, but then maintaining the deny statement is the author's responsibility.

#### 4. Restrict to your organization

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowReadFromInsideTheOrganization",
      "Effect": "Allow",
      "Principal": "*",
      "Action": ["s3:GetObject", "s3:ListBucket"],
      "Resource": [
        "arn:aws:s3:ap-northeast-1:123456789012:accesspoint/my-fsxn-ap",
        "arn:aws:s3:ap-northeast-1:123456789012:accesspoint/my-fsxn-ap/object/*"
      ],
      "Condition": {"StringEquals": {"aws:PrincipalOrgID": "o-exampleorgid"}}
    },
    {
      "Sid": "DenyAnyPrincipalOutsideTheOrganization",
      "Effect": "Deny",
      "Principal": "*",
      "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject", "s3:ListBucket"],
      "Resource": [
        "arn:aws:s3:ap-northeast-1:123456789012:accesspoint/my-fsxn-ap",
        "arn:aws:s3:ap-northeast-1:123456789012:accesspoint/my-fsxn-ap/object/*"
      ],
      "Condition": {"StringNotEquals": {"aws:PrincipalOrgID": "o-exampleorgid"}}
    }
  ]
}
```

**`Principal: "*"` combined with a condition key.** Because no principal is enumerated, adding accounts requires no edit.

Measured: a principal in another organization's account was denied. **On an access point carrying the same explicit cross-account allow but without the `Deny` statement, that same principal succeeds** — so the refusal comes from this condition. See [Cross-account data access does work](#cross-account-data-access-does-work).

#### 5. Refuse unencrypted transport

```json
{
  "Sid": "DenyUnencryptedTransport",
  "Effect": "Deny",
  "Principal": "*",
  "Action": "s3:*",
  "Resource": [
    "arn:aws:s3:ap-northeast-1:123456789012:accesspoint/my-fsxn-ap",
    "arn:aws:s3:ap-northeast-1:123456789012:accesspoint/my-fsxn-ap/object/*"
  ],
  "Condition": {"Bool": {"aws:SecureTransport": "false"}}
}
```

**This is the one statement whose effect could not be measured.** The reason is in the next section. Including it as defence in depth is harmless, but **it cannot be cited as the reason plaintext is blocked.**

#### 6. Restrict to a prefix

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowRoleReadWriteWithinOnePrefix",
      "Effect": "Allow",
      "Principal": {"AWS": "arn:aws:iam::123456789012:role/AnalyticsPipelineRole"},
      "Action": ["s3:GetObject", "s3:PutObject"],
      "Resource": "arn:aws:s3:ap-northeast-1:123456789012:accesspoint/my-fsxn-ap/object/incoming/*"
    },
    {
      "Sid": "AllowRoleListOnlyThatPrefix",
      "Effect": "Allow",
      "Principal": {"AWS": "arn:aws:iam::123456789012:role/AnalyticsPipelineRole"},
      "Action": "s3:ListBucket",
      "Resource": "arn:aws:s3:ap-northeast-1:123456789012:accesspoint/my-fsxn-ap",
      "Condition": {"StringLike": {"s3:prefix": "incoming/*"}}
    },
    {
      "Sid": "DenyAnyObjectOutsideThatPrefix",
      "Effect": "Deny",
      "Principal": "*",
      "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"],
      "NotResource": "arn:aws:s3:ap-northeast-1:123456789012:accesspoint/my-fsxn-ap/object/incoming/*"
    },
    {
      "Sid": "DenyListWithoutThatPrefix",
      "Effect": "Deny",
      "Principal": "*",
      "Action": "s3:ListBucket",
      "Resource": "arn:aws:s3:ap-northeast-1:123456789012:accesspoint/my-fsxn-ap",
      "Condition": {"StringNotLike": {"s3:prefix": "incoming/*"}}
    }
  ]
}
```

**Object access is restricted with `NotResource`; listing is restricted with `s3:prefix`. They are written separately.** `s3:prefix` applies to `ListBucket` only.

Measured (`incoming/` stands in for the verification prefix):

| Caller | Operation | Target | Result |
|---|---|---|---|
| role | `GetObject` | inside the prefix | succeeds |
| role | `GetObject` | outside the prefix | denied |
| role | `PutObject` | inside the prefix | succeeds |
| role | `PutObject` | outside the prefix | denied |
| role | `ListBucket` | with the prefix | succeeds |
| role | `ListBucket` | without a prefix | denied |
| **IAM user (administrative)** | `GetObject` | outside the prefix | **denied** |

The last row is the point. **An explicit `Deny` written with `Principal: "*"` applies to administrative principals too.** Examples 1–4 control *who* gets in; example 6 narrows *what* can be touched.

---

### Condition Keys as Measured

| Condition key | What it narrows | Measured |
|---|---|---|
| `aws:PrincipalArn` | The caller's ARN; independent of the session name | **both sides confirmed** |
| `aws:SourceVpce` | The VPC endpoint traversed | **both sides confirmed** |
| `aws:PrincipalOrgID` | Organization membership | **both sides confirmed** (measured with a principal in another organization's account) |
| `s3:prefix` | The scope of `ListBucket` | **both sides confirmed** |
| `aws:SecureTransport` | Transport encryption | **the Deny branch was never reached** (below) |

#### A condition key can only be compared when it is present on the request

**On a path where the key is absent, an `Allow` guarded by `StringEquals` does not hold, and a `Deny` guarded by `StringNotEquals` does.** The result flips with which side you write it on, so check availability first. **The table below is documented by AWS, not measured here** — only that `aws:SourceVpce` is populated via a VPC endpoint was measured.

| Condition key | Present on the request |
|---|---|
| `aws:SourceVpc` | **Only when the request goes through a VPC endpoint** |
| `aws:SourceVpce` | **Only when the request goes through a VPC endpoint** (the endpoint's ID) |
| `aws:VpcSourceIp` | **Only when the request goes through a VPC endpoint.** **The key name is case-sensitive** |
| `aws:SourceIp` | **Only when the request does not go through a VPC endpoint** |

> **`aws:SourceIp` and `aws:VpcSourceIp` are mutually exclusive.** Writing `aws:SourceIp` to
> restrict by source address on a request that traverses a VPC endpoint means **the key is absent and
> the intended comparison never happens.** Use `aws:VpcSourceIp` through an endpoint and
> `aws:SourceIp` from the internet. This applies to access point policies, VPC endpoint policies and
> identity-based policies alike.

#### `aws:SecureTransport` never reaches its Deny branch

| Path attempted | Result |
|---|---|
| HTTPS (control) | succeeds |
| Unsigned HTTP request | **HTTP 307 redirect to HTTPS** |
| Signed HTTP request (TLS disabled in the SDK) | **`TemporaryRedirect` (307)** |
| CLI with `--endpoint-url` set to `http://` | `NoSuchBucket`; the override breaks ARN-based addressing, so this path verifies nothing |

**The redirect happens before authorization is evaluated.** AWS documents the behaviour: access points accept requests over HTTPS only, and S3 answers an HTTP request with a redirect that upgrades it. In other words, **no path exists on this access point where `aws:SecureTransport` is `false`.**

#### `aws:PrincipalOrgID` inside and outside the organization

| Organization ID in the condition | Caller | Result |
|---|---|---|
| Our own organization | A member of it | succeeds |
| A different organization ID | A member of ours (so "outside" per the condition) | denied |
| **No condition** (explicit cross-account allow only) | **A principal in another organization's account** | **succeeds** |
| Our own organization | **A principal in another organization's account** | **denied** |

**The last two rows are a pair.** Two access points on the same volume were given the **same explicit cross-account allow** (the other account's ARN as `Principal`), and only one of them also carried the `aws:PrincipalOrgID` `Deny`. Same client, same moment; the presence of the condition statement is the only difference.

Row 3 exists as the control, and that matters. **Without it, the refusal in row 4 cannot be attributed to the organization condition rather than to cross-account access simply not working.**

---

### Cross-Account Data Access Does Work

**This too follows from step 4.** Across accounts the rule is not a union but **both**: here the resource side (the access point policy) allowed it and the caller's own identity-based policy allowed it as an administrator, so both halves were present and the request went through.

**"Same-account ownership is required" constrains who can *create* the access point, not who can *use* it.**

| Question | Reality |
|---|---|
| Create an access point on another account's volume | Not possible (the file system and the access point must be owned by the same account) |
| **A principal in another account — another organization — reads data through the access point** | **Possible.** It goes through if the access point policy allows it (measured, row 3 above) |

**Conflating the two costs you a design option.** Handing data to another account tends to slide into "make a copy" or "accounts cannot be crossed, so use something else" — but **allowing the other account in the access point policy removes the need for a copy.** The prerequisites side is covered in [FSx for ONTAP S3 AP is not simply "S3"](../../../../ja/domains/data-utilization/notes/s3-access-point-constraints.md) (日本語).

**Inverted, this also means unintended sharing is one policy away.** Naming another account as `Principal` sends data outside your organization. If it must not leave, the `aws:PrincipalOrgID` `Deny` is the stopping mechanism that measurement confirms.

---

### S3 Access Grants Cannot Be Combined with an Access Point (Two Forms Tried)

**Giving an FSx for ONTAP access point as the target of an S3 Access Grants grant was refused in both forms tried.** Measured on 2026-12-09 in ap-northeast-1. An Access Grants instance was created and the location `s3://` registered (the IAM role for the location lacked conditions such as `aws:SourceArn` in its trust policy, so the first attempt returned `InvalidIamRole`; it succeeded after they were added).

| What was tried | Result |
|---|---|
| Control: a `READ` grant on `t5/*` in a general purpose bucket | Succeeded. `GetDataAccess` returned `s3://<bucket>/t5/*` |
| A grant naming the access point alias as a bucket | `InvalidAccessGrant: The requested S3 Bucket does not exist` |
| A grant naming the access point in ARN form | `InvalidAccessGrant: The specified Access Grant is invalid` |
| Passing the alias as the target of `GetDataAccess` | `AccessDenied` (there was no grant) |

The FSx for ONTAP user guide pages [Access point compatibility](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/access-points-for-fsxn-object-api-support.html), [Managing access point access](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/s3-ap-manage-access-fsxn.html) and [Using access points with AWS services](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/using-access-points-with-aws-services.html) do not mention S3 Access Grants. The S3 user guide's [S3 Access Grants concepts](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-grants-concepts.html) lists only the default `s3://`, a bucket, and a prefix within a bucket as locations you can register (checked 2026-12-09). Neither says an FSx for ONTAP access point can or cannot be used. A 2026-12-04 measurement that was refused at the location-registration step is in the Japanese-only note on routes for agents outside a VPC (`docs/ja/domains/data-utilization/notes/agent-access-routes-after-reinvent-2026.md`). This section covers two forms at the grant step only; other forms were not tried. For cleanup, the grant, location, instance and role were deleted, and `get-access-grants-instance` then returned `AccessGrantsInstanceNotExistsError`.

---

### Access Point Parameters — Everything Except the Policy Is Fixed at Creation

Amazon FSx exposes exactly **three** operations for these attachments: `CreateAndAttachS3AccessPoint`, `DescribeS3AccessPointAttachments`, and `DetachAndDeleteS3AccessPoint`. **There is no update operation.**

| Parameter | Required | Constraint | Changeable later |
|---|---|---|---|
| `Name` | yes | 3–50 chars, lowercase alphanumerics and `-`, alphanumeric at both ends | **no** (re-create) |
| `Type` | yes | `ONTAP` / `OPENZFS` | **no** |
| `OntapConfiguration.VolumeId` | yes | `fsvol-` form | **no** (cannot be pointed at another volume) |
| `FileSystemIdentity.Type` | yes | `UNIX` / `WINDOWS` | **no** |
| `UnixUser.Name` / `WindowsUser.Name` | one of them | 1–256 chars | **no** |
| `S3AccessPoint.VpcConfiguration.VpcId` | no | `vpc-` form. **Omit it and the origin is Internet** | **no** |
| `S3AccessPoint.Policy` | no | 1–200,000 chars at the field level | **yes** (through the S3 API) |
| `ClientRequestToken` | no | 1–63 chars | — |

**Re-creation is scoped to the one access point.** The volume and its data are untouched. Detach with `DetachAndDeleteS3AccessPoint` and create again under the same name. **The alias changes, though** (`<name>-<random>-ext-s3alias`). If a consumer has the alias baked into its configuration, that has to be updated too.

**`FileSystemIdentity` being immutable shapes permission design.** You cannot "swap in a read-only identity later", so **separate access points per use** is what this turns into operationally. How that identity becomes the ceiling is covered in [S3 Access Point authorizes every request as one identity](../../../../ja/domains/data-utilization/notes/reaching-data-without-copies.md) (日本語).

#### CloudFormation

```yaml
Resources:
  FsxnAnalyticsAccessPoint:
    Type: AWS::FSx::S3AccessPointAttachment
    Properties:
      Name: my-fsxn-ap
      Type: ONTAP
      OntapConfiguration:
        VolumeId: fsvol-0123456789abcdef0
        FileSystemIdentity:
          Type: UNIX
          UnixUser:
            Name: analytics-reader
      S3AccessPoint:
        VpcConfiguration:
          VpcId: vpc-0123456789abcdef0
        Policy:
          Version: "2012-10-17"
          Statement:
            - Sid: AllowPipelineRoleReadOnly
              Effect: Allow
              Principal:
                AWS: !Sub arn:${AWS::Partition}:iam::${AWS::AccountId}:role/AnalyticsPipelineRole
              Action:
                - s3:GetObject
                - s3:ListBucket
              Resource:
                - !Sub arn:${AWS::Partition}:s3:${AWS::Region}:${AWS::AccountId}:accesspoint/my-fsxn-ap
                - !Sub arn:${AWS::Partition}:s3:${AWS::Region}:${AWS::AccountId}:accesspoint/my-fsxn-ap/object/*
            - Sid: DenyAnyPrincipalOutsideTheAllowList
              Effect: Deny
              Principal: "*"
              Action:
                - s3:GetObject
                - s3:PutObject
                - s3:DeleteObject
                - s3:ListBucket
              Resource:
                - !Sub arn:${AWS::Partition}:s3:${AWS::Region}:${AWS::AccountId}:accesspoint/my-fsxn-ap
                - !Sub arn:${AWS::Partition}:s3:${AWS::Region}:${AWS::AccountId}:accesspoint/my-fsxn-ap/object/*
              Condition:
                StringNotEquals:
                  aws:PrincipalArn: !Sub arn:${AWS::Partition}:iam::${AWS::AccountId}:role/AnalyticsPipelineRole
```

**Because `Policy` can live in the template, the access point and its policy sit in one stack.** The two change paths noted earlier still apply: rewriting the policy through the S3 API produces drift.

#### AWS CLI

```bash
# Create, attaching a policy at the same time
aws fsx create-and-attach-s3-access-point \
  --name my-fsxn-ap \
  --type ONTAP \
  --ontap-configuration '{
    "VolumeId": "fsvol-0123456789abcdef0",
    "FileSystemIdentity": {"Type": "UNIX", "UnixUser": {"Name": "analytics-reader"}}
  }' \
  --s3-access-point '{
    "VpcConfiguration": {"VpcId": "vpc-0123456789abcdef0"},
    "Policy": "<the JSON, passed as a string>"
  }'

# Replace only the policy on an existing access point (S3 API)
aws s3control put-access-point-policy \
  --account-id 123456789012 \
  --name my-fsxn-ap \
  --policy file://access-point-policy.json

# Read the current policy
aws s3control get-access-point-policy \
  --account-id 123456789012 \
  --name my-fsxn-ap \
  --query Policy --output text | python3 -m json.tool

# Remove the policy (the access point stays)
aws s3control delete-access-point-policy \
  --account-id 123456789012 \
  --name my-fsxn-ap
```

**`put-access-point-policy` replaces the whole document.** Nothing is merged. Before touching an access point that already has a policy, save it with `get-access-point-policy`.

#### The policy size limit is checked after normalization

| Policy applied (compact JSON) | Result |
|---|---|
| 24,620 bytes | accepted |
| 24,861 bytes | `MalformedPolicy: Normalized policy document exceeds the maximum allowed size` |
| 33,778 bytes | same error |

**The documented limit is 20 KB.** The check runs against the **normalized** document, so **the byte count of the JSON in your editor is not a usable budget.** The boundary moves with how the policy is written, and it does not line up with the 200,000 characters the Amazon FSx API accepts at the field level. **Avoid designs that approach the limit; split into more access points instead.**

The values are also recorded in [Limits and quotas](../../../../ja/reference/limits/README.md#fsx-for-ontap-s3-ap--アクセスポイントポリシーのサイズ--access-point-policy-size) (日本語).

---

### Layer 2 Prerequisite — the Identity Bound to the Access Point Must Exist on the File System

**The `FileSystemIdentity` given at creation has to be a user the ONTAP SVM can resolve.** It is not something you create on the AWS side.

| Identity type | What is required | As measured |
|---|---|---|
| `UNIX` (SVM local user) | A UNIX user the SVM can resolve | **Neither LDAP nor NIS is required.** A user created in the SVM's local (`files`) source brought the access point to `AVAILABLE` and served reads and writes |
| `UNIX` (LDAP user) | An LDAP client configured on the SVM, and `ldap` in both `passwd` and `group` of `nsswitch` | **An access point was created with a name that exists only in LDAP** (2026-12-09, [the section below](#measuring-an-ldap-unix-user-bound-to-an-access-point)). With `ldap` removed from `nsswitch`, 3 of 3 attempts ended `FAILED` |
| `UNIX` (name of an AD domain user) | A UNIX user with the same name in the SVM's `files` or in LDAP | Passing the AD user name as the `UnixUser` ended `FAILED` when the SVM had no UNIX user of that name, even with a `win_unix` name mapping. Adding a user of that name to the SVM's `files` brought it to `AVAILABLE` (2026-12-09 to 10, [the section below](#measuring-an-ad-domain-user-name-as-a-unix-access-point-user)) |
| `WINDOWS` (workgroup local user) | A Windows user the SVM can resolve | **Joining Active Directory is not required.** A local Windows user on a workgroup-mode CIFS server served reads and writes |
| `WINDOWS` (AD domain user) | A domain user the AD-joined SVM can resolve | `CopyObject` and `PutObject` worked through an access point bound to a domain user (2026-12-09, [the ingest section](#owner-acl-and-audit-for-files-created-by-ingest-copyobject)) |

**This is broader than the AWS documentation states.** [Troubleshooting access points](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/troubleshooting-access-points-for-fsxn.html) describes the Windows identity case only for a "joined Active Directory domain". **A local Windows user in workgroup mode also worked.**

Name resolution on the SVM was in this state during the measurement. **No external directory service was consulted.**

| Setting | Value |
|---|---|
| `nsswitch.passwd` / `nsswitch.group` | `["files"]` only |
| `ldap.enabled` | `false` |
| `nis.enabled` | `false` |

> **Design note**: it is not the case that S3 access points require LDAP or AD. **Local users are,
> however, scoped to a single SVM.** Reusing one identity across several SVMs or file systems, and
> any requirement to inventory or attest identities, is a separate reason to move to a directory
> service. **That comparison is out of scope for this note.**

#### Measuring an LDAP UNIX user bound to an access point

**An access point was created with a UNIX user that exists only in LDAP, and the owner of the files became the LDAP `uidNumber` and the primary group (`gidNumber`).** When the user cannot be resolved, the create API returns no error and the access point becomes `FAILED` about 40 seconds later. Measured on 2026-12-09 (UTC) in ap-northeast-1, ONTAP 9.19.1P4D3, on a UNIX volume. This section's measurement is a separate verification from the frontmatter `verified_on` (2026-08-18).

| Item | Detail |
|---|---|
| LDAP server | One OpenLDAP 2.6.10 on Ubuntu 24.04 (t3.small) on Amazon EC2. RFC 2307 schema, plain port 389, anonymous read |
| ONTAP configuration | `POST /api/name-services/ldap` (schema name `RFC-2307`, anonymous bind). The SVM's `nsswitch.passwd` and `nsswitch.group` set to `["files","ldap"]` and read back |
| Users | LDAP: `ldapuser1` (uid 20001, gid 20100) and `ldapuser2` (uid 20002, gid 20200). The `memberUid` of group `ldapgrp` (gid 20100) is `ldapuser1` only. Control: SVM-local `localuser1` (uid 30001, gid 30100) |
| Client | Amazon Linux 2023. The same volume mounted over NFSv3 and NFSv4.1. No NFSv4 ID-domain mapping was configured |
| Count | 3 per item unless stated |

Creating an access point returns `CREATING` whether or not the user resolves. Wait with `describe-s3-access-point-attachments` until it reaches `AVAILABLE` or `FAILED`.

| Condition | Count | Result (time to the final state) |
|---|---|---|
| LDAP and `nsswitch` configured, `ldapuser1` | 3 | 3/3 `AVAILABLE` (34 seconds in the two runs that were timed) |
| Same configuration, `ldapuser2` | 1 | `AVAILABLE` (24 seconds) |
| Control: local `localuser1` | 3 | 3/3 `AVAILABLE` (29 to 40 seconds) |
| Before LDAP was configured, `ldapuser1` | 1 | `FAILED` (44 seconds) |
| Control: a name in neither LDAP nor the local source | 3 | 3/3 `FAILED` (45 seconds) |
| The numeric UID `20001` passed as the name | 3 | 3/3 `FAILED` (45 seconds) |
| `ldapuser5`, with `ldap` removed from `passwd` and `group` in `nsswitch` | 3 | 3/3 `FAILED` (39 seconds) |
| The same `ldapuser5`, 70 seconds after `files,ldap` was restored | 3 | 3/3 `AVAILABLE` (23 seconds) |

On failure `LifecycleTransitionReason.Message` was `Failed to lookup the provided user in ONTAP.`, and the `OntapError` field from the API reference was empty. AWS's [Troubleshooting S3 access point issues](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/troubleshooting-access-points-for-fsxn.html) (checked 2026-12-09) says the UnixUser name must map to a UID and GID, that the mapping follows the name service switch configuration, and that both `passwd` and `group` need an entry with a valid source (`files`, `ldap` and so on). What happens when a numeric UID or GID is passed in the name field is not written in the `CreateAndAttachS3AccessPoint` API reference or in the user guide; on the real service it was `FAILED`. ONTAP's `show-creds` (the check the troubleshooting page recommends) returned `405 invalid operation` over the `fsxadmin` REST API, so name resolution was checked by whether the access point could be created.

**Owner of files created by ingest (`CopyObject`) and by `PutObject`.** 3 `CopyObject` and 3 `PutObject` calls per access point, read with NFSv3 `ls -ln`.

| Access point user | Owner:group, mode (NFSv3, 6 of 6) | As shown over NFSv4.1 |
|---|---|---|
| `ldapuser1` (LDAP only) | 20001:20100, 644 | 65534:65534 (`nobody`) |
| `ldapuser2` (LDAP only) | 20002:20200, 644 | 65534:65534 |
| `localuser1` (SVM local) | 30001:30100, 644 | 65534:65534 |

The group was the LDAP `gidNumber` (the user's primary group); the `memberUid` of `ldapgrp` was not used. Over NFSv4.1 the owner showed as `nobody` for LDAP and local users alike; I think that is because no NFSv4 ID-domain mapping was configured (not measured with one configured).

**Reads of a mode-640 file.** The 3 files created by `CopyObject` through the `ldapuser1` access point (owner 20001, group 20100) were set to `chmod 640` by the client's root, then read with `cat` after switching uid and gid with `setpriv`.

| Reader | NFSv3 | NFSv4.1 (once) | S3 `GetObject` |
|---|---|---|---|
| uid 20001, gid 20100 (`ldapuser1`, the allowed side) | 3/3 succeeded | succeeded | 3/3 succeeded through the `ldapuser1` access point |
| uid 20002, gid 20200 (`ldapuser2`) | 3/3 `Permission denied` | `Permission denied` | 3/3 `AccessDenied` through the `ldapuser2` access point |

**Stopping the LDAP server did not make data operations fail.** `slapd` was stopped (port 389 confirmed closed with `ss`), and `CopyObject` plus `PutObject` were repeated as one probe.

| Condition | Length of the stop | Probes | Result |
|---|---|---|---|
| Default cache (`unix-user` `ttl=P1D`), `ldapuser1` access point | 5 min 8 s | 14 probes (about 21 s apart) | 28/28 succeeded (0.30 to 0.67 s). The access point stayed `AVAILABLE` |
| `ttl=PT1M`, `ldapuser3` access point (`ldapuser3` was first resolved after the change) | 32 min 25 s | 48 probes (18 at 12 s, 30 at 55 s) | 96/96 succeeded (0.28 to 0.79 s). Stayed `AVAILABLE` |
| Creating an access point during the stop (default `ttl`, about 3 minutes in), already-resolved `ldapuser1` | | 1 | `AVAILABLE` (22 seconds) |
| Same condition, `ldapuser9`, never resolved | | 1 | `FAILED` (43 seconds) |

The access point did not become `MISCONFIGURED` during the stop (the interval of the periodic check by FSx for ONTAP was not measured).

**Existing access points did not become `MISCONFIGURED` during a 6-hour stop either.** On 2026-12-10 (UTC), with `ttl=PT1M` and `negative_ttl=PT1M`, `slapd` was stopped for 6 hours 0 minutes 7 seconds (one run). On a UNIX volume there were 3 access points for the LDAP user `ldapuser1` and, as a control, 3 for the SVM-local user `localuser1`; one `CopyObject` went through each of the 6 every 15 minutes (25 rounds, 150 calls). At 15, 120 and 240 minutes into the stop, new access points were created for `ldapuser1` and for `ldapuser9`, a name never resolved.

| Item | Result |
|---|---|
| `CopyObject` through the 6 existing access points (during the stop) | 150/150 succeeded. 0.70 to 1.35 s (one call took 11.21 s). No difference between the 3 LDAP and the 3 control access points |
| `Lifecycle` of the existing access points | All 6 stayed `AVAILABLE` from before the stop to after the restart. `MISCONFIGURED` never appeared |
| Creation during the stop, `ldapuser1` | 3/3 `AVAILABLE` (18 to 23 s) |
| Creation during the stop, `ldapuser9` | 3/3 `FAILED` (39 to 45 s) |
| After the restart | 6/6 succeeded at 15, 31 and 48 seconds |
| ONTAP about 4 h 48 min into the stop | The LDAP client status was `down` (connection refused). The name lookup failed. The `unix-user` cache (`user-by-name`) held no LDAP user, only the 3 local ones. `show-creds` returned the UID and GID of `ldapuser1` |

- **Observation**: although `ttl` was 1 minute, the LDAP user's access points kept working through the 6-hour stop, and an access point for an already-resolved name could still be created. The ONTAP name lookup failed and the `unix-user` cache did not hold that user. An access point for a new name (`ldapuser9`) could not be created.
- **What the specification says**: the `unix-user` cache `ttl` is the lifetime of positive entries, with a default of 24 hours ([vserver services name-service cache unix-user settings modify](https://docs.netapp.com/us-en/ontap-cli/vserver-services-name-service-cache-unix-user-settings-modify.html), checked 2026-12-09). The NFS credential cache is a separate layer; the default of `-cached-cred-positive-ttl` is 1 hour and that of `-cached-cred-harvest-timeout` is 24 hours ([vserver nfs modify](https://docs.netapp.com/us-en/ontap-cli/vserver-nfs-modify.html), checked 2026-12-10). The AWS page says an access point becomes `MISCONFIGURED` when the name service cannot be reached and that FSx for ONTAP checks periodically, but gives no interval ([Troubleshooting S3 access point issues](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/troubleshooting-access-points-for-fsxn.html), checked 2026-12-10).
- **Judgment**: what can be said: an access point for an already-resolved user worked for 6 hours with the `unix-user` cache empty, so data operations run on a value held outside the `unix-user` cache. Which layer holds it is not described on the 3 pages above. The credential cache's positive lifetime defaults to 1 hour and the stop was longer, so that layer alone does not explain it either (the configured values were not read). What cannot be said: the condition and interval for a transition to `MISCONFIGURED` in a stop longer than 6 hours, and the result after the credential cache is cleared; the clearing operation returned 404 over REST and could not be run.
- **Next step**: run LDAP on several servers, because during a stop an access point for a user never used before cannot be created. Read `Lifecycle` and `LifecycleTransitionReason` regularly with `aws fsx describe-s3-access-point-attachments`, and on ONTAP read `GET /api/name-services/ldap/{svm.uuid}?fields=status`. Do not generalize this to "access points keep working when LDAP stops" (one 6-hour observation with `ttl=PT1M`). To measure again, read back `-cached-cred-positive-ttl` and `-cached-cred-harvest-timeout`, stop LDAP for longer than 24 hours, and record `CopyObject` and `Lifecycle`.

**Changing the LDAP `uidNumber` was not reflected.** While LDAP was running, the `uidNumber` of `ldapuser3` was changed from 20003 to 29003. Three `PutObject` calls through the existing access point (after 5 seconds, about 1 min 20 s, and about 3 min 50 s), and a new access point created under `ttl=PT1M` (about 4 minutes later), all produced files with the old uid 20003. Taken together, the two results read as the value from creation time, or from some ONTAP cache, being used rather than LDAP being queried on each request. After this measurement the cache-clearing step and the conditions were separated and measured again, 3 times each ([next section](#measuring-a-change-to-the-ldap-uidnumber-and-the-cache)).

> **Design note**: a changed LDAP `uidNumber` was not reflected in either an existing or a new access point. In the next section's measurement, deleting all of that user's access points and creating them again did reflect it. If LDAP is run as the source of truth for identities, avoid re-pointing a `uidNumber`, and if you do, put re-creating the access points in the procedure.

#### Measuring a change to the LDAP `uidNumber` and the cache

**Changing the LDAP `uidNumber` was reflected neither in an existing access point nor in a new access point created after the cache was cleared. Deleting all of that user's access points and creating them again did reflect it.** Measured on 2026-12-09 to 10 (UTC) in ap-northeast-1, ONTAP 9.19.1P4D3, on a UNIX volume. The LDAP server was another one with the same configuration as the previous section (OpenLDAP 2.6.10, Ubuntu 24.04, t3.small, plain, anonymous). The one-user, one-time observation of the previous section was widened to 3 runs per condition.

The procedure: create an LDAP user, create an access point, then change the LDAP `uidNumber` to a value 900 higher. With the time of the change as 0, after 10 seconds, about 100 seconds and about 320 seconds, do (a) `PutObject` through the existing access point and (b) `PutObject` through an access point created at that moment. Then clear the ONTAP `unix-user` cache (`user-by-name` and `user-by-id`) and do the same after 5 and 60 seconds. File owners were read with NFSv3 `ls -ln`.

| Condition | Count | uid of files created after the change (existing access point, new access point, after clearing the cache) |
|---|---|---|
| A: `unix-user` `ttl` at its default (`P1D`), `uidNumber` changed | 3 | All the old uid (31001, 31002, 31003). 0 files with the new value |
| B: `ttl` changed to `PT1M` (REST `PATCH`, read back), `uidNumber` changed | 3 | All the old uid (32001 to 32003). 0 files with the new value |
| C (control): LDAP not changed | 3 | All the LDAP uid (33001 to 33003) |

Further checks (once each):

- The ONTAP `user-by-name` cache held an entry with the old uid, and a REST `DELETE` (on `user-by-name` and `user-by-id`) removed it (the number of entries went from 1 to 0)
- After clearing, the ONTAP `getpwbyname` equivalent (`vserver services name-service getxxbyyy getpwbyname`) returned the new uid with `Source used for lookup: LDAP`. The `show-creds` output also showed the new uid (unlike the `405` over REST in the earlier measurement, this record does not keep the route it was run through)
- Even so, the files from a new access point created 5 and 60 seconds after clearing had the old uid
- Changing `vserver nfs modify -cached-cred-positive-ttl` gave the same result (the value was not recorded). An attempt to call `vserver nfs credentials flush` over REST returned 404 and was not run
- After deleting all of that user's access points and creating them again, the uid was the new one (once). When only the first access point was deleted and the rest left, a newly created one still had the old uid (once)

- **Observation**: the uid change was reflected neither in an existing access point nor in a new access point created after clearing the cache, under both condition A and B (3/3 each). Deleting all the access points and creating them again reflected it (1/1). ONTAP's own LDAP lookup returned the new uid
- **What the specification says**: the `unix-user` cache has a default `ttl` of 24 hours, and `user-by-name` delete clears it ([settings modify](https://docs.netapp.com/us-en/ontap-cli/vserver-services-name-service-cache-unix-user-settings-modify.html), [user-by-name delete](https://docs.netapp.com/us-en/ontap-cli/vserver-services-name-service-cache-unix-user-user-by-name-delete.html), checked 2026-12-09). AWS names, as conditions for an access point becoming `MISCONFIGURED`, the user disappearing from the name service or the name service being unreachable. It does not say whether the uid is decided at creation or per request ([Troubleshooting S3 access point issues](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/troubleshooting-access-points-for-fsxn.html), [OntapFileSystemIdentity](https://docs.aws.amazon.com/fsx/latest/APIReference/API_OntapFileSystemIdentity.html), checked 2026-12-10; no description found)
- **Judgment**: what can be said: the ONTAP `unix-user` cache held the old uid, but neither clearing it nor setting `ttl` to 1 minute changed the uid of a new access point. ONTAP could look up the new uid, so the layer holding the old uid is outside the `unix-user` cache. What cannot be said: the name of that layer. From the difference (deleting all reflected it, deleting one did not), I formed the hypothesis that "while even one access point with the same user name remains, the uid resolved first is used". It rests on one observation each, and the mechanism was not confirmed
- **Next step**: when you change a `uidNumber`, delete all of that user's access points and create them again. Check both ONTAP's resolution with `vserver services access-check authentication show-creds -node <node> -vserver <SVM> -unix-user-name <name> -show-partial-unix-creds true` and the real file with `ls -ln`. Do not write that clearing the cache or shortening `ttl` makes the change take effect. Conditions to measure again: whether deleting all the access points is enough on its own (vary the gap between deleting and creating), and running `vserver nfs credentials flush` from the CLI

A separate observation: the first `PutObject` through a new access point sometimes failed right after it became `AVAILABLE` (`ServiceUnavailable`, HTTP 503). The first `PutObject` right after creation failed 3 times in 9, and in a separate check that created 6 access points and wrote straight away it failed 3 times in 6; the second attempt 3 to 4 seconds later succeeded 6/6. No description found (the three pages above were searched). Next step: retry a 503 right after creation.

#### Measuring LDAPS and STARTTLS

**With a self-signed CA installed on the SVM, an LDAP server certificate signed by that CA, and the server address matching the certificate CN or SAN, both STARTTLS and LDAPS could create an access point. A CA mismatch, an address mismatch, or a server without TLS could not.** Measured on 2026-12-10 (UTC) in ap-northeast-1, ONTAP 9.19.1P4D3, 3 times per case.

The LDAP server was a second one (Ubuntu 24.04, OpenLDAP 2.6.10, `olcLogLevel stats`) with a certificate signed by a self-signed CA (CN `ldap.example.test`, the server IP and DNS name in the SAN). On the ONTAP side, a second SVM on the same file system (a 2 GiB UNIX volume) had the CA installed under `security/certificates` (`type=server_ca`) and an LDAP client configured with the server IP in `servers`, schema `RFC-2307`, anonymous. For each case the server certificate or TLS setting was changed and `slapd` restarted (to drop existing connections), the ONTAP LDAP configuration was changed with `PATCH`, and access points were created for 3 LDAP users never looked up before (a different name each time). The evidence was `TLS established` and `STARTTLS` in the `slapd` log.

| Case | ONTAP setting | Server state | Access point creation (3 runs) | `slapd` log |
|---|---|---|---|---|
| Control | Plain, 389 | Valid certificate | 3/3 `AVAILABLE` (28 to 34 s) | No TLS |
| STARTTLS | STARTTLS, 389 | Valid certificate | 3/3 `AVAILABLE` (23 s) | 4 each of `STARTTLS` and `TLS established`. TLS 1.3, AES-256-GCM |
| LDAPS | LDAPS (`ldaps_enabled`), 636 | Valid certificate | 3/3 `AVAILABLE` (23 to 29 s) | `TLS established` 5, `STARTTLS` 0 |
| STARTTLS, CA not installed | STARTTLS, 389 | Certificate signed by a CA that was not installed | 3/3 `FAILED` (44 to 45 s) | `closed (TLS negotiation failure)` 6 |
| STARTTLS, address mismatch | STARTTLS, 389 | CA installed, but SAN and CN do not match the server IP | 3/3 `FAILED` (40 s) | `TLS established` 15 (the ONTAP client refused the certificate after the handshake, per the status message) |
| STARTTLS, server without TLS | STARTTLS, 389 | A separate `slapd` with no TLS (returns `Protocol error (2)` to STARTTLS) | 3/3 `FAILED` (50 s) | No TLS |
| LDAPS, CA not installed | LDAPS, 636 | Certificate signed by a CA that was not installed | 3/3 `FAILED` (34 to 56 s) | `closed (TLS negotiation failure)` 6 |
| LDAPS, address mismatch | LDAPS, 636 | SAN and CN do not match | 3/3 `FAILED` (45 s) | `TLS established` 15 |
| STARTTLS on port 636 | STARTTLS, 636 | Valid certificate | The configuration `PATCH` returned `400` (`Cannot use port "636" when "ldaps_enabled" is "false"`). The configuration stayed as the previous LDAPS one, and the access point was 3/3 `AVAILABLE` | `TLS established` 3 (LDAPS connections) |

- **Observation**: every failed access point had the same message (`Failed to lookup the provided user in ONTAP`). The cause was in the ONTAP LDAP status (`GET name-services/ldap/{svm.uuid}?fields=status`): `certificate verify failed (unable to get local issuer certificate)` for a CA that was not installed, and `TLS: hostname (<IP>) does not match CN (...) in peer certificate` for an address mismatch. ONTAP verified the connection at the time the LDAP configuration was changed with `PATCH` and refused a bad certificate with `400` (`Certificate verification failed`). With `skip_config_validation=true` it could be configured and the status was `down` (once for each of 5 cases). With a bad certificate it never fell back to plain text while TLS was configured (`FAILED` 15/15)
- **What the specification says**: STARTTLS needs the LDAP server's self-signed root CA certificate installed, and the port stays at the default 389; changing it fails ([Create an LDAP client configuration](https://docs.netapp.com/us-en/ontap/nfs-config/create-ldap-client-config-task.html), checked 2026-12-10). The REST fields are in [name-services/ldap](https://docs.netapp.com/us-en/ontap-restapi/name-services_ldap_endpoint_overview.html). The LDAPS procedure page was not read
- **Judgment**: what can be said: if you use the server IP in `servers`, the certificate SAN needs the same IP. The access point's `FAILED` message is the same even when the certificate is the cause; the cause appears only in the ONTAP LDAP status. What cannot be said: an expired certificate (reason: technically difficult; OpenSSL 3.0 `x509 -req` cannot make a certificate with a past expiry), the behaviour with several LDAP servers (reason: time), and the LDAPS procedure specification
- **Next step**: after changing LDAP configuration, read `GET name-services/ldap/{svm.uuid}?fields=status` rather than the access point's state. Do not change the port with STARTTLS (it fails as documented, and over REST 636 cannot be specified while `ldaps_enabled=false`)

In the measurement, removing the TLS settings from `slapd` with `ldapmodify` failed with `Server is unwilling to perform (53)` and left the certificate from the previous case, so that method's result was discarded. Starting a separate `slapd` without TLS and measuring again gave the "server without TLS" row.

#### Measuring an AD domain user name as a UNIX access point user

**Passing an AD domain user name as it is to the `UnixUser` of a UNIX access point made creation `FAILED` unless the SVM had a UNIX user of the same name (`files` or LDAP). The name mapping (`win_unix`) was not consulted.** Measured on 2026-12-09 to 10 (UTC) in ap-northeast-1, ONTAP 9.19.1P4D3, on a UNIX volume of an SVM joined to AWS Managed Microsoft AD. The creation state was read after 60 seconds.

| `UnixUser` given | State of the SVM | Count | Result |
|---|---|---|---|
| `<domain>\authorized` | No UNIX user. `win_unix` maps `authorized` to a differently named UNIX user | 1 | `FAILED` (`Failed to lookup the provided user in ONTAP.`) |
| `authorized` | Same | 1 | `FAILED` (same message) |
| `denied` | No UNIX user and no `win_unix` | 3 | 3/3 `FAILED` |
| `authorized@<domain>`, `<domain>/authorized` | No UNIX user | 1 each | `FAILED` |
| Control: the UNIX user `win_unix` maps to (`files`, uid 20001) | Present | 1 | `AVAILABLE` |
| `authorized` (after adding a `files` UNIX user `authorized`, uid 21001, gid 1000) | Present | 1 | `AVAILABLE` |

Owners were read with ONTAP REST `file-security/permissions` (3 `PutObject` files per access point, 2 of them read). `UnixUser=authorized` gave uid 21001, gid 1000, mode 644; the control gave uid 20001, gid 1000. The NFS client's `ls -ln` showed `21001 65534` for `authorized` and `65534 65534` for the control.

- **Observation**: `authorized` was `FAILED` even though `win_unix` mapped it. Adding a UNIX user of the same name to `files` made it `AVAILABLE`. The owner shown by the NFS client differed in part from the REST value (uid and gid both 65534 for the control, gid only for `authorized`)
- **What the specification says**: AWS says the `UnixUser` must resolve to a uid and gid through the ONTAP ns-switch passwd and group (`files`, `ldap`) and does not mention name mapping ([Troubleshooting S3 access point issues](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/troubleshooting-access-points-for-fsxn.html), checked 2026-12-10; `create-access-points.html` and `s3-ap-manage-access-fsxn.html` were also read). ONTAP passes an NFSv4 owner as a name, and the ID domain is the NIS domain, or the DNS domain if there is none ([Specify the ONTAP user ID domain for NFSv4](https://docs.netapp.com/us-en/ontap/nfs-admin/specify-user-id-domain-nfsv4-task.html), checked 2026-12-10)
- **Judgment**: what can be said: the `UnixUser` is resolved through the ns-switch passwd and group only, and `win_unix` is not used. To use an AD user for a UNIX access point, the SVM's `files` or LDAP needs a UNIX user. I think the `nobody` display on the NFS client is because the client cannot resolve the NFSv4 name: the client had no such UNIX user or group (`getent` returned nothing) and `idmapd.conf` had no `Domain`. The domain match was not checked. The file's owner itself is correctly the ONTAP value. What cannot be said: reproduction of the `FAILED` beyond one run each for `authorized` and `<domain>\authorized` (reason: time; no measurement restored the state after adding the UNIX user)
- **Next step**: for a UNIX volume access point, decide the uid and gid first with `vserver services name-service unix-user create` (or LDAP) and then create the access point. If you need the correspondence with the AD SID, use an NTFS volume and a `WINDOWS` access point. Compare uids with ONTAP REST or `sec=sys` NFSv3. To match names over NFSv4, create a user and group of the same names on the client

---

### Layer 2 — File-System Permissions Are What Narrow Access

**Allow and deny flip on Layer 2 alone, with the access point policy untouched.** Measured as a pair: same caller, same access point, no policy attached, changing only the owner and mode bits of the volume root.

| Volume root `uid` / `gid` / mode bits | UNIX user bound to the access point | `PutObject` |
|---|---|---|
| `0` / `0` / `755` | `authzreader` (uid 7101) | **`AccessDenied`** |
| `7101` / `7100` / `755` | the same `authzreader` | **succeeds** (ETag returned; `GetObject` read back 12 bytes) |

**There is no access point policy in either row.** So that `AccessDenied` comes from Layer 2, not Layer 1.

**This pair is the evidence that the two layers are independent.** Looking only at Layer 1, you would keep searching the policy for the cause of that `AccessDenied`.

> **Operational note**: `FileSystemIdentity` **cannot be changed after creation**
> ([above](#access-point-parameters--everything-except-the-policy-is-fixed-at-creation)).
> **A design that narrows in Layer 2 has to be settled before the access point is created**, which
> in practice means one access point per use case.

With an access point whose file-system user is `pcuser` (UID 65534), overwriting a `root`-owned file (mode 644) in a mode-1777 directory with `put-object` returned `AccessDenied`, and the file stayed as it was. In a mode-777 directory the same overwrite succeeded, the inode changed, and the owner became 65534:65534. Even in a mode-1777 directory, overwriting and creating a file owned by UID 65534 succeeded, and so did the same overwrite through a `root` access point (the control). Because the inode changes when an overwrite succeeds, an overwrite through an access point replaces the file. The UNIX sticky bit stops a user who does not own a file from deleting or renaming it, and this refusal is consistent with that rule (the ONTAP implementation was not read; one measurement each, ap-northeast-1, first-generation `SINGLE_AZ_1`, UNIX security-style volume; [record](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Client-Access-Patterns/blob/main/benchmarks/records/2026-12-06-unmeasured-items-recheck.md)).

#### Binding a non-root identity stops writes with no policy at all

**An access point becomes read-only through its identity alone, with no policy attached.** On a root-owned `755` volume (others get `r-x`), an access point was created with the non-root UNIX user `nobody` (uid 65535) and no policy, then measured from the same caller.

| Identity bound to the access point | Access point policy | `GetObject` | `PutObject` |
|---|---|---|---|
| `nobody` (uid 65535) | **none** | **succeeds** (598 bytes) | **`AccessDenied`** |
| `root` (uid 0, control) | **none** | succeeds | **succeeds** |

**Same volume, same caller, no policy on either — the only difference is the identity.** Read-only therefore holds in Layer 2 on its own.

#### `AccessDenied` tells you which layer refused

**Three different denials are distinguishable from the message.** All three were measured in the same environment.

| Message | Layer that refused | Meaning |
|---|---|---|
| `Access Denied` (**and nothing more**) | **Layer 2** | File permissions are insufficient. Searching the policy will not find the cause |
| `... with an explicit deny in a resource-based policy` | Layer 1 | An explicit deny in the access point policy matched |
| `... because no identity-based policy allows the s3:GetObject action` | Layer 1 | Nothing allowed it (still an implicit deny) |

**The first is the misleading one.** An unqualified `Access Denied` means **look at file permissions, not at the policy.**

> **Design note**: a "read-only access point" can mean **read-only in Layer 1** (an explicit deny on
> writes in the policy) or **read-only in Layer 2** (the identity holds no write permission), and
> **the name does not say which.** The "read-only" access point in this verification environment did
> carry a non-root identity, yet what stopped writes was the explicit deny in its policy. **Binding a
> non-root identity is not by itself read-only** — if that identity holds write permission on the
> volume, it writes. **Decide the two separately and verify them separately.**

---

### Who Appears in the Audit Log

**Access through an S3 access point is recorded by ONTAP file access auditing.** The subject recorded is **the identity bound to the access point**, not the calling IAM principal. **The separation of subjects between Layer 1 and Layer 2 is exactly what limits the audit trail.**

These are the fields from `PutObject` and `GetObject` through a `WINDOWS`-type access point backed by a local Windows user on a workgroup-mode CIFS server. **Two independent measurements produced the same values.** On an AD-joined SVM (a domain user), a separate measurement on 2026-12-09 gave a `SubjectUserSid` that is the domain user's SID and the same `Not Present` for `SubjectUserName` (3 `CopyObject`, 3 `PutObject` and 1 `GetObject` calls; see the ingest section below).

| Field | Recorded value | How to read it |
|---|---|---|
| `Source` | `HTTP` | S3 access appears as `HTTP`, not `CIFS` or `NFS` |
| `EventID` | `4656` (Create Object) / `4663` (Read Object) | Corresponding to `PutObject` / `GetObject` |
| `SubjectUserSid` | `S-1-5-21-…-1000` | **The SID of the local Windows user bound to the access point** |
| `SubjectUserName` | **`Not Present`** | **Not resolved. Only the SID remains** |
| `SubjectDomainName` | **`Not Present`** | Same |
| `SubjectUserIsLocal` | `false` | **The user is in fact local. This field does not match reality** |
| `SubjectUnix Uid` / `Gid` | `65535` / `65535` | The UNIX side is not resolved on the Windows identity path |
| `SubjectIP` | An AWS service-side address | **Not the caller's address.** Two consecutive requests from one client produced **different values** |
| `ObjectName` | `(<volume>);/<path>` | Volume name and path are available |

**Two consequences for operations.**

1. **The ONTAP audit log alone does not identify who acted.** What remains is the SID of the identity bound to the access point. **Configure CloudTrail S3 data events for the access point to record the calling IAM principal and API operation.** Splitting access points by use case reduces that correlation work.
2. **Source-address tracing is not possible.** `SubjectIP` is an AWS service-side address and changed within a single session. **An audit requirement expressed in terms of caller IP cannot be met on this path.**

> **Governance note**: a design that shares one access point across use cases rather than splitting
> it can still separate callers in the access point policy, but **file access auditing records them
> all as the same subject.** Where per-subject tracing of file operations is a requirement,
> **the granularity of the audit trail is decided by how access points are split.**

#### FPolicy does not see this path at all

**Auditing records the operation; FPolicy is not notified of it.** These are two separate
mechanisms and they answer differently, so one cannot stand in for the other.

Measured 2026-08-26 on ONTAP 9.18.1P3D1, with an FPolicy policy carrying one event per protocol
the release accepts, every file operation enabled, scoped to the volume under test.

**This section's measurement date differs from `verified_on` in the frontmatter.** The note was
created for the 2026-08-18 authorization work, and the FPolicy measurement was appended on 08-26.
`verified_on` holds a single value and cannot express two verification events, so **the frontmatter
keeps the primary one and the second is recorded here.**

**The procedure, the environment table and the raw counts are in the
[FSx-for-ONTAP-Observability-integrations record](https://github.com/Yoshiki0705/FSx-for-ONTAP-Observability-integrations/blob/main/docs/en/verification-results-fpolicy-s3ap-and-session.md).**
What is here is the conclusion; **the method is reachable only through that record.**

**The protocol set has not changed in a later release.** The three values `cifs` / `nfsv3` /
`nfsv4`, and the HTTP 400 rejection of `s3` / `object` / `http` / `smb`, were **re-confirmed on
ONTAP 9.18.1P5**
([FSx-for-ONTAP-Lakehouse-Integrations record](https://github.com/Yoshiki0705/FSx-for-ONTAP-Lakehouse-Integrations/blob/main/verification-pack/fpolicy-event-source/evidence/2026-09-14/evidence-record.yaml),
2026-09-14). **The re-confirmation covers the structural side only.** Whether a notification fires,
and whether a `mandatory` policy blocks, were not re-measured on 9.18.1P5, so those two columns
below are inherited from the 9.18.1P3D1 measurement.

| Path | FPolicy notification | Blocked by a `mandatory` policy | ONTAP audit | Detected by ARP |
|---|---|---|---|---|
| NFS / SMB | fires | **yes** — `Permission denied` | records | yes |
| Through the access point | **none** | **no** — `PutObject`, `GetObject`, `ListObjectsV2` and `DeleteObject` all succeeded | records | yes |

An FPolicy event accepts only `cifs`, `nfsv3` and `nfsv4` as its protocol; `s3` is rejected with
HTTP 400. There is no configuration that puts the S3 path under FPolicy.

**Consequence for a design.** Real-time controls built on FPolicy — ransomware detection, DLP, and
a `mandatory` policy intended to deny an operation — do not apply to writes that arrive through an
access point. For ransomware specifically, ARP does cover this path (measured: high-entropy objects
written through an access point were recorded as ARP suspects. **The counts, and the control on the
file-protocol side, are in the cited record** — both paths were detected and **no difference by
path was observed**). For blocking, the boundary has to be expressed on the S3 side, in the access
point policy and IAM.

**This section states where FPolicy does not reach because it treats FPolicy as a control.** **The
conditions under which FPolicy does work, and what running it costs, are in
[FPolicy が適合するかは、データをどう読むかではなく、どう書くかで決まる](../../../../ja/domains/data-utilization/notes/fpolicy-fits-by-how-writes-land.md) (日本語).**
The "NFS / SMB fires" row above is also the entry point to the side where FPolicy holds up as an
event source.

One more detail for anyone parsing these logs: a `ListObjectsV2` is audited with `Source=S3`, not
`Source=HTTP`, and against the volume root rather than an object. Six `HeadObject` calls produced
no audit record at all. **Those two are this repository's own observations and are not in the record
cited above.** The ARP counts, by contrast, **are** in that record, so they are not held here. Two
copies of a number end with the stale one still being read.

#### On a UNIX-security-style volume, enabling auditing records nothing

**Enabling auditing on the SVM is not sufficient.** UNIX mode bits carry no audit information, so **with no ACE designating what to record, not a single event is emitted.**

Measured on the same SVM with the same audit configuration (`file_operations` enabled, `xml` format), changing only the volume.

| Volume | Effective security style | Audit ACE | Put / Get through the access point | Audit records |
|---|---|---|---|---|
| `authz_unix_data` | `unix` (mode bits `755` only) | **none** | succeeded | **0** (log was a 77-byte header) |
| `authz_ntfs_data` (control) | `ntfs` | `audit_success` present | succeeded | **2** (`4656` / `4663`) |

**The second row is the control.** Without it, zero records could not be attributed to the volume rather than to a misconfigured audit or a flush delay. **NTFS did record in the same session, so the difference lies with the volume.**

**The workaround had a side effect.** SLAG (storage-level access guard) can attach an audit ACE to a UNIX volume, but **the UNIX identity path returned `AccessDenied` immediately afterwards.**

| Operation | Put / Get | Audit records |
|---|---|---|
| No SLAG | succeeded | 0 |
| Audit-only SLAG added | **`AccessDenied`** | 0 |
| Plus an `Everyone` / `full_control` allow SLAG | **`AccessDenied`** (unchanged) | 0 |
| SLAG removed | **succeeded again** | 0 |

**Confirmed in both directions.** Adding an allow SLAG did not resolve it, so "the DACL was empty" does not explain the denial. **The cause is unconfirmed.** SLAG being evaluated with NTFS semantics, leaving a UNIX identity with no Windows credential to evaluate, is the plausible reading — **but it was not tested.**

> **Design note**: **if per-file auditing is a requirement, decide the volume security style during
> design.** Adding auditing later with SLAG to a volume left in UNIX style broke the data path in this
> measurement (adding it with an NFSv4 audit ACE did not;
> [next section](#recording-with-an-nfsv4-audit-ace-on-a-unix-volume)). The audit configuration itself — event classes, log format, delivery — is covered in
> [FSx-for-ONTAP-Observability-integrations](https://github.com/Yoshiki0705/FSx-for-ONTAP-Observability-integrations).
> **This note covers only how the subject is recorded for access through an S3 access point.**

#### Recording with an NFSv4 audit ACE on a UNIX volume

**Under a parent with an NFSv4 audit ACE, ingest, writes and reads through an access point on a UNIX volume were recorded in the ONTAP audit. Under a parent without the ACE there were 0 events.** The `AccessDenied` seen with SLAG in the previous section did not appear on this path.

Measured on 2026-12-09 (UTC) in ap-northeast-1, ONTAP 9.19.1P4D3, on a UNIX volume (the access point user is root). The SVM's `v40_features.acl_enabled` and `v41_features.acl_enabled` were set to `true` (both default to `false`; read back). Auditing was enabled with `POST /api/protocols/audit` (`file_operations`, XML) and the log was written to a separate volume. An audit ACE was added to the parent directory with `nfs4_setfacl -a U:fdSF:EVERYONE@:rwaDdxtTnNcCoy`, and `U:SF:EVERYONE@:rwadxtTnNcCoy` was read back on a newly created file as inherited. The control parent had no audit ACE. SLAG was not used. 3 per operation.

| Operation (parent with the audit ACE) | Audit records | `Source` | Subject |
|---|---|---|---|
| 3 `CopyObject` | 3 of `4656` (Create Object) | `HTTP` | `SubjectUnix` Uid=0, Gid=1 |
| 3 `PutObject` | Same shape as `CopyObject`; no field tells them apart | `HTTP` | Same |
| 3 `GetObject` | 3 of `4663` (Read Object) | `HTTP` | Same |
| 3 NFSv3 writes | `4656` (Create Object), `4663` (Write Object) | `NFSv3` | Uid=0, Gid=0 |
| 3 NFSv4.1 writes and 1 write as uid 20001 | `4656` (Open Object), `4663` (Write Object), `4658` (Close Object) | `NFSv4` | Uid=0, and Uid=20001, Gid=20100 |
| NFS reads after dropping the cache: 6 over NFSv3, 3 over NFSv4.1 | 9 of `4663` (Read Object) | `NFSv3` and `NFSv4` | Uid=0, Gid=0 |
| Every operation under the parent without the audit ACE (S3 and NFS, 3 each) | 0 | | |

- **The subject is the numeric uid and gid of the access point's user.** No name is recorded. With a root access point it was Uid=0, Gid=1, while the file owner was 0:2. The IAM caller does not appear. On an NTFS volume a SID is recorded (previous sections); on a UNIX volume it is a numeric uid and gid.
- **Creation through the access point produced only `4656`, with no `4663` (Write Object).** Creation over NFS produces both `Create` and `Write`.
- **NFS reads produced 0 events until the client's page cache was dropped (`echo 3 > /proc/sys/vm/drop_caches`).** A read right after a write is served from the cache.
- **Differences from the SLAG measurement.** The two measurements share no conditions, so which difference decided the result was not determined. The cause of the SLAG denial remains unconfirmed.

| Item | 2026-08-18 (SLAG) | 2026-12-09 (NFSv4 audit ACE) |
|---|---|---|
| ONTAP | 9.18.1P3D1 | 9.19.1P4D3 |
| How the audit target was set | SLAG (storage-level access guard) | An audit ACE in the NFSv4 ACL (`nfs4_setfacl`), after enabling NFSv4 ACLs on the SVM |
| Access point `Put` / `Get` | `AccessDenied` right after it was added | 9 of 9 `CopyObject`, `PutObject` and `GetObject` succeeded |
| Audit records | 0 with SLAG in place | Recorded under the parent with the ACE, 0 under the one without |
| Access point user | UNIX identity (no user name recorded) | root |

### Owner, ACL and Audit for Files Created by Ingest (`CopyObject`)

**A file created on an NTFS volume by `CopyObject` from a bucket into an access point (ingest) had an owner, an ACL and an ONTAP audit record indistinguishable from one written with `PutObject`.** It was measured on 2026-12-09 (UTC) on a workgroup SVM and on an AD-joined SVM. The date of these measurements (2026-12-09) is separate from `verified_on` (2026-08-18) at the top of the note: `verified_on` is the date of the primary verification, and the date of the ingest measurements is stated in this section.

In this section, "ingest" means the same call (`CopyObject`) as the ingest process (S3 to the volume) of [archive-verify-delete](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/tree/main/solutions/data-lifecycle/archive-verify-delete), an implementation in the separate repository FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns. Most measurements here called `aws s3api copy-object` directly. archive-verify-delete itself was run only for the last measurement in "Ingesting objects that carry POSIX metadata" and for "Ingest that waits for a restore, and the approval validity".

The name archive-verify-delete is a historical one, taken from the steps of the archive process (copy, check, remove). The ingest process removes nothing. The `delete` function of the archive process does not select ingest items.

**Scope.** The only ingest path measured is `aws s3api copy-object` from a general purpose bucket in the same account to an access point alias.

| Item | Workgroup SVM | AD-joined SVM |
|---|---|---|
| Date, Region | 2026-12-09, ap-northeast-1 | Same |
| ONTAP | 9.19.1P4D3 | 9.19.1P4D3 |
| File system | First generation Single-AZ, 1,024 GiB, 128 MBps (a separate file system for each SVM) | Same (a different file system, so this is not a same-environment comparison) |
| CIFS server of the SVM | Workgroup. Three local users | Joined to AWS Managed Microsoft AD. Two domain users and two groups |
| Access point user | WINDOWS type. A local user | WINDOWS type. A domain user |
| Count | 3 per item | 3 or more per item (the table gives the count per item) |
| Control | `PutObject` in the same run | `PutObject` in the same run |
| Client | Windows Server 2022 (SSM Run Command, SYSTEM) | Same (domain-joined) |

#### Owner, group and ACL

| Item | Workgroup (3/3) | AD-joined (4/4) | Against the earlier `PutObject` measurements |
|---|---|---|---|
| Owner of the file | The access point's local user (SID ending -1000). Resolves to `CTSMBSRV\smbtest` | The access point's domain user (-1149). Resolves to `AVDGOVD\authorized` | Identical to `PutObject` in the same run. The 2026-11-30 `PutObject` on NTFS also had the Windows user of the access point as owner |
| Group | `CTSMBSRV\None` (-513) | `Domain Users` (-513) | Identical |
| DACL | One inherited entry, Everyone full control (`(A;ID;FA;;;WD)`) | Same | The 2026-11-30 `PutObject` also had one inherited ACE (Everyone, full control) |
| Directories created implicitly by the key | Same owner and group. Two inherited Everyone entries | Same | Not compared |
| ONTAP REST `file-security/permissions` | Owner is the access point's user | Same. `unix uid/gid/mode` is 65535/65535/777 | Matches the Windows view |

**The file contents matched the source.** The volume root's ACL was Everyone full control, so the ACL in this table is what the file inherited from the root. The next section changes the source of inheritance as a control.

#### Inheritance of the parent directory's ACL, and denial

The parent directory's DACL was set explicitly with inheritance stopped, and `CopyObject` wrote beneath it.

| Condition | Parent ACL | `CopyObject` | New items |
|---|---|---|---|
| A. Workgroup. The access point user is in the ACL | Administrators full control; the access point user and one other user Modify | 6/6 succeeded | The three parent entries were inherited: `ID` on files, `OICIID` on directories |
| B. Workgroup. The access point user is not in the ACL | Administrators full control; one other user only | 6/6 `AccessDenied` | Nothing created, not even the implicit directories |
| C. Workgroup. The access point user is changed to the other user who was in the ACL in B (`authorized`) | Same as B | 6/6 succeeded | Two inherited entries (Administrators and `authorized`). The owner is that access point's user |
| D. AD-joined. Allowed through a domain group | GrpA Modify, SYSTEM, Administrators. No GrpB. The access point user belongs to GrpA | `CopyObject` 4/4 and `PutObject` 6/6 succeeded | The three parent entries were inherited (`OICIID` on the 5 directories, `ID` on files), including two implicit levels |
| E. AD-joined. The access point user is not in the ACL | GrpB only | `CopyObject` 3/3 and `PutObject` 4/4 `AccessDenied` | Nothing created |

- **To ingest, the access point user needs write permission on the parent ACL of the target.** Conditions B and E are the controls. This is a Layer 2 decision, separate from the access point policy
- **Checking who can open the files over SMB.** Two users opened the condition A files over SMB: `authorized`, who has Modify in the parent ACL, and `denied`, who is not in it. `authorized` read 9/9 and appended 9/9. `denied` was refused on read 9/9, append 9/9 and listing the parent 3/3. The results were the same for files written by `CopyObject` and by `PutObject`. On the AD-joined SVM the allowed user succeeded 3/3 on read, list, create and append, and the domain user who was not allowed was denied 3/3 on the same operations. Files with only the inherited Everyone entry (control) were readable by both users
- **The inherited ACEs read independently through the ONTAP REST API.** `files+sub_folders+this_folder` on directories, `this_folder` on files, `inherited=True`, matching the Windows view (AD-joined measurement)
- **One measurement error occurred.** In the workgroup check, reads by the user who should have been denied succeeded 6/6. The Windows client still held a connection to the same server IP address under other credentials, and the denied user's connection took it over (or the connection failed). The connection result had been discarded, so the error was not read. After deleting all connections and measuring again, 7/7 were denied. When checking two users from one Windows client, use different server names (DNS name and IP address) and print the result of each connection
- **The directory's `Admin` was not treated as a storage administrator of the SVM.** In a parent whose ACL did not include `Admin` (a member of `AWS Delegated Administrators`, not Domain Admins), listing and reading failed and `icacls` was denied. Reading the parent's ACL alone worked, as the owner
- **A workgroup local user could not be added to an ACL, and what NetApp documents.** `icacls` and `Set-Acl` from a Windows client could not add the user, while `DirectoryInfo.SetAccessControl`, which passes the SID directly, wrote the DACL. NetApp's technical report says that a CIFS server in workgroup mode supports only NTLM authentication and does not support Kerberos authentication ([NAS file system local accounts (CIFS workgroup)](https://docs.netapp.com/us-en/ontap-technical-reports/ontap-security-hardening/nas-local-accounts.html), read again on 2026-12-21). The same page has no procedure for adding a local user to an ACL. Whether NTLM-only is the cause of the `icacls` and `Set-Acl` failure was not checked

#### ONTAP audit and CloudTrail: who records what

ONTAP auditing was enabled with `file_operations` and `cifs_logon_logoff`, XML format, through `POST /api/protocols/audit`, with the logs written to a separate volume. The SACL (Everyone, success audit for read and write, inherited) was set on the parent directory.

| Item | Workgroup (`CopyObject` 3, `PutObject` 3, `GetObject` 3) | AD-joined (`CopyObject` 3, `PutObject` 3, `GetObject` 1) |
|---|---|---|
| Event for `CopyObject` | 4656 (Create Object), `Source=HTTP` | Same |
| Event for `PutObject` | Same shape as `CopyObject`. No field tells the two apart | Same. The `HandleID` shape is also the same |
| `GetObject` | 4663 (Read Object), `Source=HTTP` | Same |
| `SubjectUserSid` | SID of the access point's local user (-1000) | SID of the access point's domain user (-1149) |
| `SubjectUserName`, `SubjectDomainName` | **`Not Present`** | **`Not Present`** (the name is not resolved even on an AD-joined SVM) |
| `SubjectUserIsLocal` | `false` (the user is in fact local, so this does not match) | `false` (a domain user, so this matches) |
| SMB reads (control) | `Source=CIFS`, name resolved (`authorized` / `CTSMBSRV`) | `Source=CIFS`, name resolved (`authorized` / `AVDGOVD`) |
| Under a parent with no SACL | 0 events (for `CopyObject`, `PutObject` and SMB reads) | 0 events |
| Record of the data written (4663 Write) | Not emitted | Not measured |

- **The shape matched the 2026-08-18 `PutObject` and `GetObject` measurement (the table in the previous section):** 4656 and 4663, `Source=HTTP`, a SID only, and the name `Not Present`. `CopyObject` added no field
- **`SubjectIP` is an AWS-side address.** It is not the caller's address, and it differed between reads. In the AD-joined measurement, 7 events had 6 distinct values. On the SMB path the Windows client's private address was recorded. To trace the caller's address, read `sourceIPAddress` in the CloudTrail event, not the ONTAP audit. In the workgroup measurement `sourceIPAddress` was readable as the caller's field (the value is not published). What it holds for requests through a VPC endpoint was not checked
- **Reading the copy source does not appear in the ONTAP audit.** Only the 4656 at the destination is recorded. When the source is a bucket, ONTAP did not read it, so this is expected
- **A SID can be turned back into a name in AD.** It resolved to `AVDGOVD\authorized` on Windows. A reader of the audit log can query AD for the name, but the log itself carries none. The mapping from SID to name lives outside the log. The SID of a workgroup local user could not be translated from the Windows client (the `icacls` failure below); the name could be resolved through the ONTAP REST API. Whether a SID can still be resolved after the domain user is deleted or renamed was not checked. When preserving audit records, keep a separate copy of the SID-to-name mapping taken at the same point in time. When adding a workgroup local user to an ACL, the Windows client could not translate the SID and `icacls` and `Set-Acl` failed (the cause was not examined; a workaround is in the [Hub environment README](../../../../../examples/s3-access-points-copy/README.md#checking-who-can-open-the-files-over-smb))
- **Log closing time.** The time at which `rotate-log` was called and the time in the log file name differed by about 50 seconds. Decide which file an event is in by the event's own time

**CloudTrail S3 data events cover the "which IAM caller" side.** Data events are not recorded by default. Data events configured for the access point were read in two environments.

| Item | Workgroup environment | AD-joined environment |
|---|---|---|
| `CopyObject` records | 36 records for the 36 calls made (30 succeeded, 6 `AccessDenied`) | All 122 `CopyObject` records read had the fields below (94 succeeded, 3 `AccessDenied`, 25 `InvalidBucketState`) |
| Readable fields | `userIdentity` (the SSO role session and `onBehalfOf`), destination `requestParameters.key`, `requestParameters.x-amz-copy-source` (source bucket and key), `accessPointAlias`, `resources`, `errorCode` | Same |
| File-system-side user (SID, `authorized`) | Appears in no event | Appears in none of the 492 data events read |
| Accompanying record per `CopyObject` | One `eventName=GetObject` record with user agent `AWS Internal` (36) | One `GetObject` with `invokedBy` `AWS Internal` (122). `requestParameters.Host` holds the access point ARN |
| From event time to the log file landing in S3 | Min 9 s, median 221 s, max 301 s | Min 10 s, median 154 s, max 457 s |

**How to split the roles.** CloudTrail holds "which IAM caller, from which bucket and key, to which key". The ONTAP audit holds "which file was created, under which Windows identity (SID)".

**How to match the two records.** Only two fields can be matched: the object key and the time. For the key, read the CloudTrail `requestParameters.key` against the ONTAP audit `ObjectName` (the form `(volume name);/path in the volume`, for example `(ct_ntfs);/v4sacl/cp-1.txt`) as the mapping between a path in the volume and an access point key. No automated matching of that mapping was built or checked. For the time, compare the CloudTrail `eventTime` (UTC, the time the request was received) with the time of the event in the ONTAP audit. The time basis and the clock source on the ONTAP side were not checked, so measure the difference between the two times once in your own environment before choosing a matching window. Each `CopyObject` also comes with one `GetObject` with `invokedBy` `AWS Internal`, which is the read of the source bucket. ONTAP did not read the source, so there is no matching record, and it is not part of the matching.

**The CloudTrail lag affects when you may conclude that a record is missing, not the matching window.** The last row of the table is the time from the event time to the log file landing in S3, not an offset in `eventTime`. In this measurement the maximum was 301 s and 457 s in the two environments (36 and 122 events). 457 s is the maximum of the two environments, not an upper bound. AWS documents that CloudTrail delivers logs about 5 minutes after the API call on average and that this time is not guaranteed ([How CloudTrail works](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/how-cloudtrail-works.html), checked 2026-12-10). If a record is not found less than 15 minutes after the request, suspect first that it has not arrived yet, and match again later. 15 minutes is a design margin of about twice the measured maximum, not a measured value. The workgroup CloudTrail data came from an existing trail, read only; for the AD-joined measurement a trail was created for the session.

**Watch the shape of the copy-source key in `resources`.** In the AD-joined measurement the copy-source key appeared as an ARN of an object under the destination access point (`accesspoint/<access point name>/object/<source key>`). The source is a different bucket, so that ARN is not a real access point key. Use `x-amz-copy-source` when automating over `resources`.

#### Where an OIDC caller's identity is recorded

**A user who signed in with OIDC appears in CloudTrail as an IAM role session, and the OIDC `sub` stays in `webIdFederationData` (when data events are configured). It does not appear on the file side (the ONTAP audit and the file owner).** Measured on 2026-12-09 (UTC) in ap-northeast-1, ONTAP 9.19.1P4D3, on a UNIX volume with `localuser1` as the access point user.

An Amazon Cognito user pool (users `oidc-allowed` and `oidc-denied`, ID token lifetime 60 minutes) was the IdP, and an OIDC provider was registered in IAM. Two IAM roles were created. Role A trusts only the token of the allowed user (`oidc-allowed`), by `aud` and `sub`. Role B trusts only the token of the other user (`oidc-denied`) by `sub`, and was used as the control for the access point policy.

| Condition | Count | Result |
|---|---|---|
| The allowed user's token assumes the role, then `CopyObject` | 3 | Assume 3/3 succeeded, `CopyObject` 3/3 succeeded |
| The other user's token tries to assume role A | 3 | 3/3 `AccessDenied` (`Not authorized to perform sts:AssumeRoleWithWebIdentity`) |
| Control: the allowed user's token tries to assume role B (the `sub` in B's trust differs) | 1 | `AccessDenied` |
| Control: `CopyObject` with an SSO IAM role | 6 | 6/6 succeeded |
| An access point policy that allows only role A by name and denies others by `aws:PrincipalArn`; the other user's token assumes role B (which succeeds), then `CopyObject` | 3 | 3/3 `AccessDenied`. The CloudTrail `errorMessage` was `with an explicit deny in a resource-based policy`. No file was created |

| Record | Kind of principal | Where the OIDC identity remains |
|---|---|---|
| CloudTrail management event `AssumeRoleWithWebIdentity` (11 successes) | `userIdentity.type` is `WebIdentityUser` | `identityProvider` (issuer) and `userName` (`sub`) in `userIdentity`; `subjectFromWebIdentityToken` and `audience` in `responseElements`; `roleSessionName` |
| The same, failed assume attempts (4: the 3 `AccessDenied` in the table above and the 1 control) | Not found (the reason is unknown) | 0 events in the trail used and in `lookup-events` (ap-northeast-1). The 11 successful ones were recorded through the regional endpoint |
| CloudTrail data events (`CopyObject`, `GetObject`) | `type` is `AssumedRole` (not `WebIdentityUser`) | `federatedProvider` and `attributes` (`amr`, `aud`, `sub`) in `sessionContext.webIdFederationData`. The role name is the same for every user; users are told apart by `roleSessionName` and `sub` |
| Control: SSO `CopyObject` | `type` is `AssumedRole`, with the Identity Center user in `onBehalfOf` | No `webIdFederationData` |
| ONTAP audit and file owner (12 creations: 6 OIDC, 6 SSO) | All uid 30001, gid 30100 (the access point user), `Source=HTTP` | The OIDC `sub`, role and session name do not appear, and OIDC and SSO are not told apart |

- **The division of roles is the same as for IAM users and SSO.** "Who" is in CloudTrail; "with which file identity" is in the ONTAP audit; match them by key and time.
- **Why the failed assume attempts did not appear in CloudTrail is not known.** AWS documents that CloudTrail also records unauthenticated `AssumeRoleWithWebIdentity` requests, but that requests that do not meet the conditions to be treated as legitimate may not be recorded ([Logging IAM and AWS STS API calls](https://docs.aws.amazon.com/IAM/latest/UserGuide/cloudtrail-integration.html), checked 2026-12-10). Whether these 4 attempts fall under that condition is not known. Successful assumes were recorded, so the setting that records management events is not the cause. The same page says that records of requests to the global endpoint go to us-east-1; the endpoint used for these 4 attempts was not recorded. In a separate measurement (18 or more `AccessDenied` and 20 or more `ExpiredTokenException`), `lookup-events` in both ap-northeast-1 and us-east-1 also returned 0 events. When investigating refused OIDC attempts, do not rely on the CloudTrail management events alone; read the IdP's logs as well. The CloudTrail trails were existing ones, read only; none was created for this measurement.
- **Cognito groups could not be used as an IAM trust-policy condition.** Writing `<issuer>:cognito:groups` or `<issuer>:groups` made `create-role` fail with `MalformedPolicyDocument: Conditions must be prefaced by a vendor.` The default condition keys for an OIDC provider are `amr`, `aud`, `email`, `oaud` and `sub`; this measurement narrowed by `sub`. Narrowing by group using a session tag (`aws:PrincipalTag`) is measured in the next section. A design with a separate app client (`aud`) per group was not tried.

#### Narrowing OIDC by group, and token expiry

**A group cannot be a trust-policy condition key, but passing the ID token's group as a session tag (`aws:PrincipalTag/group`) narrowed access in each of the role assumption, the role's identity policy and the access point policy.** Measured on 2026-12-09 to 10 (UTC) in ap-northeast-1, ONTAP 9.19.1P4D3, on a UNIX volume with `localuser1` as the access point user.

In an Amazon Cognito user pool (Essentials, Pre token generation Lambda `V2_0`), users `oidc-allowed` (group `ingest-writers`) and `oidc-denied` (no group) were created. The Lambda puts the group name in `principal_tags.group` under `https://aws.amazon.com/tags` in the ID token (`["ingest-writers"]` for the allowed user, `["none"]` for the other). This user pool's ID token has `exp` − `iat` of 300 seconds, a different setting from the user pool in the previous section (60 minutes). An IAM OIDC provider (audience is the app client) and 4 roles were used, 6 runs per condition.

| Condition | `oidc-allowed` | `oidc-denied` |
|---|---|---|
| a: trust policy with `aws:RequestTag/group=ingest-writers` and `sts:TagSession` | Assume 6/6, `CopyObject` 6/6 succeeded | Assume 6/6 `AccessDenied` (`Not authorized to perform sts:AssumeRoleWithWebIdentity`) |
| b: trust policy without a condition. The role's identity policy allows the access point only when `aws:PrincipalTag/group=ingest-writers` | Assume 6/6, `CopyObject` 6/6 succeeded | Assume 6/6 succeeded, `CopyObject` 6/6 `AccessDenied` (`no identity-based policy allows the s3:PutObject action`) |
| c: the role's identity policy allows unconditionally. The access point policy has a `Deny` when `aws:PrincipalTag/group` differs | Assume 6/6, `CopyObject` 6/6 succeeded | Assume 6/6 succeeded, `CopyObject` 6/6 `AccessDenied` |
| d (control): no `sts:TagSession` in the trust policy | Assume 6/6 `AccessDenied` | Assume 6/6 `AccessDenied` |

All 42 files created had uid 30001 and gid 30100 (`localuser1`); the OIDC `sub` and the group did not appear in the file owner. Refused calls created no file.

After the token expired, the results were as follows (3 tokens each, checked every 20 seconds).

| Operation | Result |
|---|---|
| `AssumeRoleWithWebIdentity` after `exp` | Succeeded until 288 seconds, `ExpiredTokenException` at 308 seconds (the same boundary 3/3) |
| `CopyObject` with an already assumed session (`DurationSeconds=900`) | 3/3 succeeded even after the token expired. After 900 seconds from assuming, 3/3 `ExpiredToken` |

- **Observation**: the expiry boundary was 288 to 308 seconds after `exp`. An already assumed session stayed usable until the session's own expiry, regardless of the token's expiry
- **What the specification says**: IAM allows 5 minutes after the JWT `exp` for clock skew. The condition keys are `amr`, `aud`, `email`, `oaud` and `sub`; a group cannot be used ([OIDC federation](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_providers_oidc.html), checked 2026-12-10). `ExpiredToken` from `AssumeRoleWithWebIdentity` is returned when the token is expired or invalid ([API reference](https://docs.aws.amazon.com/STS/latest/APIReference/API_AssumeRoleWithWebIdentity.html), checked 2026-12-10)
- **Judgment**: what can be said: "an expired token cannot assume a role" does not hold until about 5 minutes after expiry. The observed 288 to 308 seconds match the documented 5 minutes. To narrow by group, you can choose whether the session tag is evaluated in the trust policy, the role's identity policy or the access point policy. What cannot be said: whether an already assumed session stops when the token is invalidated (for example Cognito `GlobalSignOut`) (reason: out of scope)
- **Next step**: to narrow by group, put the group in `principal_tags` in Pre token generation and allow `sts:TagSession` in the trust policy. Without `sts:TagSession` even the allowed user cannot assume the role (condition d). If you need to stop a user immediately, shorten the role session's `DurationSeconds`

The CloudTrail records were as follows. The management event `AssumeRoleWithWebIdentity` had 101 successes, with `userIdentity.type` `WebIdentityUser` and `requestParameters.principalTags` of `{"group":"ingest-writers"}` (87) or `{"group":"none"}` (14). The failed assume attempts (18 or more `AccessDenied` and 20 or more `ExpiredTokenException`) returned 0 events from `lookup-events` in ap-northeast-1 and us-east-1. AWS documents that requests that do not meet the conditions to be treated as legitimate may not be recorded, and the observation does not conflict with that description ([Logging IAM and AWS STS API calls](https://docs.aws.amazon.com/IAM/latest/UserGuide/cloudtrail-integration.html), checked 2026-12-10). Do not monitor failures through CloudTrail management events alone; read the Cognito and IdP logs as well. Data events (`CopyObject`, `GetObject`) were `AssumedRole` and showed `amr`, `aud` and `sub` in `sessionContext.webIdFederationData`, but not `principal_tags`.

#### A caller who signed in with SAML 2.0

**A caller who signed in with a SAML 2.0 IdP (Keycloak) could assume a role with `AssumeRoleWithSAML` and run `CopyObject`; the file owner stayed the access point's user and the SAML NameID did not appear.** Measured on 2026-12-10 (UTC) in ap-northeast-1, ONTAP 9.19.1P4D3, on a UNIX volume, 3 runs each.

Keycloak 26.8.2 ran with `start-dev` on Amazon EC2 (t3.medium, Amazon Linux 2023). The realm had the SAML client `urn:amazon:webservices`, the user `saml-allowed` with a role assigned and `saml-denied` without. In IAM, a SAML provider (the Keycloak metadata) and a role (trust with `sts:AssumeRoleWithSAML` and `SAML:aud`) were created. The SAMLResponse was fetched on the EC2 instance with `curl` against Keycloak's IdP-initiated login URL and assumed with `aws sts assume-role-with-saml`.

| Condition | Count | Result |
|---|---|---|
| Assume with the `saml-allowed` SAMLResponse (Role attribute present), then `CopyObject` | 3 | Assume 3/3, `CopyObject` 3/3 succeeded |
| Use the same SAMLResponse once more (within its validity) | 3 | 3/3 succeeded |
| The `saml-denied` SAMLResponse (no Role attribute) | 3 | 3/3 `InvalidIdentityToken` (`Invalid base64 SAMLResponse`) |
| The same SAMLResponse 330 seconds after issuance | 3 | 3/3 `ExpiredTokenException` (`Token must be redeemed within 5 minutes of issuance`) |
| Use an already assumed session after 330 seconds | 3 | `CopyObject` 3/3 succeeded |

The 9 files created had uid 30001 and gid 30100 (`localuser1`), as with OIDC. The CloudTrail management event `AssumeRoleWithSAML` had 6 records (matching the 6 successes), with `userIdentity.type` `SAMLUser` and the NameID at the end of `userName` and `principalId`. `requestParameters` held `sAMLAssertionID`, `roleSessionName`, `roleArn` and `principalArn`, and `responseElements` held `issuer`, `audience` and `subject`. The 6 failed attempts (3 without a Role attribute, 3 expired) returned 0 events. Data events were `AssumedRole`, and the role session name was the only place that identified the user; `sessionContext` had no SAML field.

- **Observation**: a SAMLResponse without a Role attribute returned `Invalid base64 SAMLResponse` (3/3). The response was valid base64, and the same shape with a Role attribute succeeds. The first SAMLResponse fetched had one ARN value and 6 default Keycloak client role names in the Role attribute and had no signature configuration applied, and gave the same error. After disabling Keycloak's `fullScopeAllowed`, scoping in only the ARN role and setting the signature attribute, it succeeded. The same SAMLResponse could be used twice within its validity (3/3)
- **What the specification says**: the Role attribute must contain one or more role and provider pairs ([Configure SAML assertions](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_providers_create_saml_assertions.html), checked 2026-12-10). The wording of the error and whether a SAMLResponse can be reused: no description found (the page above and `troubleshoot_saml.html` were searched)
- **Judgment**: what can be said: refusing a missing Role attribute is as documented, but the message does not name the cause. Reading it as "the base64 is broken" and suspecting the IdP's encoding is a detour. Which of the missing signature, the non-ARN Role value or the configuration not being applied was the cause was not separated, because the three were fixed together. A fetched SAMLResponse can be reused within 5 minutes. What cannot be said: which of the `SubjectConfirmationData` `NotOnOrAfter` (1 minute after issuance, the Keycloak default) and `Conditions` (5 minutes) decided the refusal (reason: time; only times past 5 minutes were measured). Renewing the IdP metadata certificate and SAML encryption (reason: out of scope)
- **Next step**: when you see this error, first decode the SAMLResponse and check for a Role attribute. Keep SAMLResponses out of records in case of leakage. Do not monitor failures through CloudTrail management events alone; read the IdP's logs as well

#### Ingesting objects that carry POSIX metadata

Objects whose source carried `file-owner=1234`, `file-group=5678`, `file-permissions=0100640` and `file-mtime` (2020-01-02 03:04:05 UTC) were ingested.

| Target | Result |
|---|---|
| NTFS, workgroup. `MetadataDirective` default (COPY) 3/3, REPLACE (other values) 3/3 | 6/6 no error. The owner is the access point's user (-1000), the DACL is one inherited Everyone entry, and the modification time is the copy time (not 2020-01-02) |
| NTFS, AD-joined. COPY 3/3, `PutObject` with `--metadata` 3/3, REPLACE 1/1 | Same. The owner is the domain user and the modification time is the copy time |
| UNIX volume (control in the workgroup environment). COPY 3/3 | Over NFS `uid=0`, `gid=2`, mode 644, modification time is the copy time |
| `HeadObject` (both NTFS and UNIX) | Returns the supplied metadata as it was. Does not return the file's actual owner |

**The metadata is stored and shows up in `HeadObject`, but is not applied to the file's owner, ACL or modification time.** This was the same on NTFS and on UNIX. Where the metadata is stored was not read. On the AD-joined NTFS volume, alternate data streams were checked and there was none for metadata (`::$DATA` only).

This points the same way as the 2026-11-30 UNIX measurement (NFS `stat` stayed `0:1` and `644`; an NFS `chown` and `chmod` after the ingest took effect; [S3 Files and Access Points bridged by copy](../../../../ja/domains/data-utilization/notes/s3-files-and-access-points-bridged-by-copy.md#属性の扱い) (日本語)). How to reset the owner on an NTFS volume after ingest was not measured (see "Not measured" below). The `reapply.sh` of archive-verify-delete (which runs `chown` and `chmod` over NFS) says in its own header that it does not restore an NTFS owner or ACL. On the workgroup environment the ingest state machine was run once (all 5 files passed the post-ingest verification); the owner was the access point's user and the ACL was inherited from the parent that carried the ACL. `reapply.sh` was not run.

#### Ingest that waits for a restore, and the approval validity

**When ingesting objects from S3 Glacier Flexible Retrieval, if the run confirms the restore only after the approval validity has passed, the copy does not happen even though the restore has been paid for.** Whether the validity has passed is judged at the time the run confirms completion, not at the time the restore finishes. The run checks every `RestorePollMinutes` (30 minutes by default), so it notices up to one interval after completion. An `ApprovalValidityHours` value that expires between the restore completing and the run confirming it was not measured. The ingest path is the bucket-to-access-point copy of [archive-verify-delete](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/tree/main/solutions/data-lifecycle/archive-verify-delete) (approval, restore wait, copy, read-back). Measured on 2026-12-09 (UTC) in ap-northeast-1, ONTAP 9.19.1P4D3, on a UNIX volume (root access point). Five 256 KiB objects (`GLACIER`), retrieval tier `Standard`, `MapConcurrency=5`, restore check interval 30 minutes (the default). Two runs that differ only in the approval validity were started together.

| Item | `ApprovalValidityHours=1` | `ApprovalValidityHours=24` |
|---|---|---|
| Restore request to completion | 3 h 1 min 32 s to 3 h 11 min | 3 h 3 min 38 s to 3 h 8 min 54 s |
| When the run noticed completion | 3 h 30 min after approval (the 7th check at 30-minute intervals) | The same |
| Result | 5/5 `APPROVAL_EXPIRED`. No copy (`bytesCopied=0`, `outcome=COMPLETED_WITH_ERRORS`) | 5/5 `INGEST_VERIFIED` (`outcome=COMPLETED`, `bytesCopied=1,310,720`) |

- **The restore finished even with the 1-hour setting.** The completion was confirmed 3 hours 30 minutes after approval, past the 1-hour validity, so nothing was copied. The restore charge was incurred.
- **From the restore finishing to the run noticing took up to 28 min 34 s**, because the check interval is 30 minutes.
- **A separate run on 2026-12-08 (5 objects) also took 3 h 2 min to 3 h 13 min for the restore, the same range as this one.**
- **Under these conditions a `Standard` restore took about 3 hours.** The approval validity has to be longer than the time until the restore is confirmed (about 3 hours 30 minutes after approval here). Deep Archive `Standard` and `Bulk`, and the serial Flexible Retrieval `Standard` case, are in "Deep Archive and serial restore waits" after this list.
- **Make the approval validity longer than the time estimated by this formula, with headroom.** (number of files ÷ `MapConcurrency`, rounded up) × (restore time + `RestorePollMinutes`). With `MapConcurrency=1` this is the number of files × (restore time + `RestorePollMinutes`). An earlier version of this section added `RestorePollMinutes` once for the whole run, which gives a shorter estimate than the serial measurement ("Deep Archive and serial restore waits"), so it was changed to add it per wave. Use AWS's documented restore times, which are typical and not guaranteed: S3 Glacier Flexible Retrieval takes 3–5 hours for `Standard` and 5–12 hours for `Bulk`; S3 Glacier Deep Archive takes within 12 hours for `Standard` and within 48 hours for `Bulk` ([Understanding archive retrieval options](https://docs.aws.amazon.com/AmazonS3/latest/userguide/restoring-objects-retrieval-options.html), checked 2026-12-10). The archive-verify-delete defaults are `Bulk` for the ingest tier (`tier`), 24 for `ApprovalValidityHours` and 1 for `MapConcurrency` (README). With these defaults, S3 Glacier Deep Archive `Bulk` (within 48 hours) does not fit in 24 hours. Even if you change the ingest tier to `Standard`, S3 Glacier Flexible Retrieval does not fit if 8 files are restored one after another at the maximum measured here, 3 hours 11 minutes each (about 29 hours 30 minutes when the 30-minute check interval is added for each); that figure is arithmetic on this section's value, not a measurement. In the formula, add the restore time in hours and `RestorePollMinutes` converted from minutes to hours. The archive-verify-delete README has measurements of the restore wait with `MapConcurrency` 1 and 4 in the restore flow, not the ingest process (conditions are stated there).
- **If the approval expires, raise the validity and run the ingest again.** The restore has already been paid for. `ApprovalValidityHours` is shared with the approval validity on the delete side, so raising it also lengthens the time an approved item stays valid if a run is stopped after approval (README). Expired items stay in `approvalExpired` in the result JSON and in `notCopiedReason=APPROVAL_EXPIRED` in the ledger.
- **Ingesting 1,000 objects into an NTFS volume.** 1,000 objects of 1 KiB (workgroup CIFS server, `MapConcurrency=4`) ended 1,000/1,000 `INGEST_VERIFIED`, finishing 10 min 2 s starting 7 seconds after approval. One measurement.

**Deep Archive and serial restore waits.** On the same ingest path (archive-verify-delete, root access point on a UNIX volume), 3 runs were approved at 2026-12-09 23:35 (UTC), varying the retrieval tier and the source class. Five 256 KiB objects, once each. The two Deep Archive runs had an approval validity of 72 hours and `MapConcurrency=5`; the serial run had an approval validity of 24 hours and `MapConcurrency=1`. The restore check interval was 30 minutes and the restore wait limit was 72 hours.

| Source class and retrieval tier | Concurrency, approval validity | Restore completion (from the request) | Run start to end | Result |
|---|---|---|---|---|
| Deep Archive, `Standard` | 5, 72 hours | 8 h 10 min to 8 h 25 min (all 5 completions observed 07:45 to 08:00 UTC) | 8 h 30 min 35 s | `SUCCEEDED` |
| Deep Archive, `Bulk` | 5, 72 hours | 36 h 01 min to 36 h 31 min (all 5 detected at the 73rd check) | 36 h 31 min 36 s | `SUCCEEDED`. 5/5 `INGEST_VERIFIED`, `bytesCopied=1,310,720`, `approvalExpired` and `mismatches` empty |
| Flexible Retrieval, `Standard`, serial | 1, 24 hours | Within 3 h 30 min per file (child executions ran one at a time, each ending in about 3 h 30 min 12 s) | 17 h 31 min 14 s | `SUCCEEDED`. 5/5 `INGEST_VERIFIED`, `bytesCopied=1,310,720`, `approvalExpired` empty |

- **Observation**: the Deep Archive `Bulk` restores of all 5 objects finished 36 hours after the request. At the 72nd check (36 h 01 min after the request) they were still restoring. Deep Archive `Standard` took 8 hours. The 5 serial Flexible Retrieval objects took about 3 h 30 min each and 17 h 31 min in total. That fitted in the 24-hour approval validity and did not produce `APPROVAL_EXPIRED`
- **What the specification says**: Flexible Retrieval `Standard` takes 3 to 5 hours, Deep Archive `Standard` within 12 hours and `Bulk` within 48 hours ([Understanding archive retrieval options](https://docs.aws.amazon.com/AmazonS3/latest/userguide/restoring-objects-retrieval-options.html), checked 2026-12-09). A `Map` with `MaxConcurrency=1` does not start the next iteration until the previous one ends ([Inline Map state](https://docs.aws.amazon.com/step-functions/latest/dg/state-map-inline.html), checked 2026-12-10)
- **Judgment**: what can be said: all three measurements were inside the documented range. The serial 3 h 30 min per object is the 7th check at the 30-minute interval, and the restore had finished by then. 5 objects × 3 h 30 min = 17 h 30 min matches the measured 17 h 31 min. The corrected formula (waves × (restore time + check interval)) is consistent with this measurement. The default approval validity of 24 hours does not fit the 36 h 31 min of Deep Archive `Bulk` (arithmetic; not run with 24 hours). What cannot be said: the minute-level time at which the Deep Archive `Bulk` restore finished and how many minutes each serial object's restore took (reason: gap in the record; the local 1-minute polling broke off through sleep and an expired session, so completion times come only from the run history, at the 30-minute checks). These are values on the ingest path (bucket to access point `CopyObject`), separate from calling `RestoreObject` alone
- **Next step**: if the source is Deep Archive `Bulk`, set `ApprovalValidityHours` to 48 hours or more and keep it inside the restore wait limit `RestoreMaxWaitHours` (default 72 hours). If you want serial, estimate the number of files × 3 h 30 min (Flexible Retrieval `Standard`). To measure again, use an always-on environment that does not break the 1-minute record

#### `InvalidBucketState` when the domain controllers are unreachable

In the AD-joined environment, the 18 inbound rules of the directory controllers' security group were revoked, and the same 18 were restored about 2 minutes later (1 min 54 s). `HeadBucket`, `CopyObject`, `ListObjectsV2` and `PutObject` were run about every 22 seconds (every 14 seconds in the second half, after the restore). **This is one measurement, and it was not reproduced.**

| Observation | This run (2026-12-09, ONTAP 9.19.1P4D3) | Earlier record ([2026-12-06, 9.19.1P4D1, twice, about 1 minute apart](../../../../ja/domains/multiprotocol-identity/notes/ad-unreachable-s3-access-point-errors.md) (日本語)) |
|---|---|---|
| From revoking the rules to data operations starting to fail | `CopyObject` and `PutObject` returned `InvalidBucketState` from 65 s. They succeeded at 20 s and 42 s | About 3 to 5 minutes |
| `ListObjectsV2` | Succeeded until 110 s, first failed at 134 s | Failed |
| From restoring to recovery | First `CopyObject` success at 316 s and `PutObject` at 294 s. Failures then continued intermittently, last at 1,076 s (about 18 min) for `CopyObject` and `PutObject` and 1,350 s for `ListObjectsV2`. Of 84 probes after the restore, `CopyObject` failed 21, `PutObject` 23 and `ListObjectsV2` 21 | Recovered within 5 minutes (still failing at one check 2 minutes after) |

- **Both observations are kept, with their conditions.** The start of failure spans 65 seconds to about 5 minutes and recovery spans within 5 minutes to more than 18 minutes; both are values for the environment in which they were observed. The cause of the difference was not determined. The ONTAP patch level, the directory, the probe interval (about 1 minute against about 22 seconds) and how long the rules were revoked all differ, so which one mattered cannot be said
- **ONTAP's view of the DCs after the restore (05:04 and 05:13).** `ms_ldap` was `unavailable` for both (it was `undetermined` before the test), `ms_dc` was `ok` for one and `undetermined` for the other. In the same period the Windows client reached ports 389, 636, 445, 88 and 53 on both domain controllers and `nltest /dsgetdc` succeeded. Whether the LDAP `unavailable` caused the intermittent failures was not confirmed (no reset was tried)
- **Failures are recorded in CloudTrail.** `InvalidBucketState` appears in the `CopyObject` records in the same shape as `AccessDenied` (25 records)

#### Running the ingest state machine on an AD-joined SVM

**Ingesting 5 objects 3 times through the ingest state machine into an NTFS volume of an AD-joined SVM gave an owner, ACL and ONTAP audit shape the same as the `aws s3api copy-object` measurements above.** Measured on 2026-12-09 to 10 (UTC) in ap-northeast-1, ONTAP 9.19.1P4D3, first generation Single-AZ (1,024 GiB, 128 MBps). The SVM was joined to AWS Managed Microsoft AD, with CIFS and NFSv4.1 enabled and auditing enabled. The access point was `WINDOWS` type with the domain user `authorized` (a member of group `GrpA`). `denied`, and `Admin` who is not in Administrators, were also created. Ingest used archive-verify-delete (`MapConcurrency=4`, with approval) on 256 KiB objects.

| Item | Result |
|---|---|
| 5 objects ingested with approval, 3 times | 3/3 `COMPLETED`, 5/5 `INGEST_VERIFIED` each, `mismatches` empty. 20.4, 18.0 and 18.0 s (15.1 s after approval) |
| Control: 4 `PutObject` and 3 `CopyObject` through the same access point | `GetObject` contents matched |
| Owner and ACL (`authorized` reading over SMB, 15 files) | All owned by `authorized` (SID ending -1150), group `Domain Users`. The ACL inherited from the parent (`GrpA` Modify, SYSTEM, Administrators). The `PutObject` and `CopyObject` controls were the same |
| SMB allow and deny (3 runs each) | `authorized`: read, list, create, append and read ACL all allowed. `denied` and `Admin`: 9/9 refused |
| ONTAP audit (XML) | Ingest produced 22 `Source=HTTP` 4656 events and 18 4663 events. The principal was the SID ending -1150, `SubjectUserName` and `SubjectDomainName` were `Not Present`, and `SubjectUnix` was 65535/65535. SMB (`Source=CIFS`) showed a name for the same SID |

- **Observation**: nothing differed from the measurements above. With ingest too, `SubjectUserName` stayed `Not Present` on the AD-joined SVM
- **Judgment**: what can be said: on another file system and another domain, the owner of an ingested file is the access point's user, the ACL is inherited from the parent, and it is indistinguishable from `PutObject`. What cannot be said: objects of 1 MiB or more (reason: out of scope)

#### Ingesting 1,000 objects into an NTFS parent with inheritance removed

**Ingesting 1,000 objects (1 KiB each) into a parent directory whose ACL inheritance was removed and which was narrowed to SYSTEM, Administrators, `authorized` and `GrpA` gave all 1,000 files the ACL of those four principals and no Everyone entry.** Measured on 2026-12-09 to 10 (UTC) in the same environment as the previous section, with `MapConcurrency=4`. The parent had inheritance removed with `icacls /inheritance:r`. The control parent was the volume default (inheriting Everyone full control).

| Run | Condition | Time (s) | After approval (s) |
|---|---|---|---|
| 1 | Alone | 705.5 | 695.0 |
| 2 | Together with run 3 and the control run | 642.5 | 632.0 |
| 3 | Together with run 2 and the control run | 1027.1 | 1016.6 |
| 4 | Alone | 669.0 | 659.3 |
| Control parent | Together with runs 2 and 3 | 637.4 | 626.9 |

All 5 runs ended 1,000/1,000 `INGEST_VERIFIED`, with `mismatches` empty, `bytesCopied` 1,024,000 and no Lambda failures or throttling. Reading every file under the inheritance-removed parent as `authorized` over SMB showed one ACL (`authorized` Modify, `GrpA` Modify, Administrators full control, SYSTEM full control, all inherited) and `authorized` as the owner (scanning all files took 4.7 to 9.8 s). All 1,000 files under the control parent had a single Everyone full-control ACL. For SMB allow and deny, under the inheritance-removed parent `authorized` was allowed read, list, create and append, and `denied` and `Admin` were refused 12 times in 12; under the control parent all 3 users were allowed 9/9.

- **Observation**: for the same 1,000 objects, only run 3 took 1,027.1 seconds. The runs alone took 705.5 and 669.0 seconds, run 2 started together took 642.5 and the control 637.4. The `IngestFunction` duration was about 296 to 320 ms as a 5-minute average and 6.2 to 6.6 s at most
- **What the specification says**: the ingest parallelism is set by `MapConcurrency` (the archive-verify-delete README gives 10 min 7 s and 10 min 2 s for the same 1,000 objects at 4). No published Lambda or Step Functions document was found that guarantees a time per item (only the README was searched; AWS documents were not)
- **Judgment**: what can be said: under an inheritance-removed parent, no Everyone entry is added, and only the four principals of the parent ACL are inherited by every file. What cannot be said: why run 3 was slower (not identified). Do not generalize a single run time
- **Next step**: estimate time from the 669 to 705 seconds of the runs alone (1,000 objects), and measure concurrent runs separately. Removing `Everyone` from the parent afterwards was not measured (reason: out of scope; this measurement covers ingest into an inheritance-removed parent only)

#### Reading an NTFS volume over Kerberos NFS

**An AD user could read ingested NTFS files over NFS Kerberos (krb5, krb5i, krb5p), and a user without a ticket was refused. Ingest auditing did not come with a Kerberos logon.** Measured on 2026-12-09 to 10 (UTC) in the same environment as the previous section. The NTFS volume was mounted over NFS, and the users `authorized` (uid 21001) and `denied` (uid 21002) on a Linux client (`realm join` done) worked with `kinit` (AD credentials). Ingest did not use Kerberos, and was 5 objects at a time, 5 times, through the state machine.

| Condition | Count | Result |
|---|---|---|
| `authorized` mounts with krb5, krb5i and krb5p and reads, lists, creates | 3 | 3/3 succeeded (262,144 bytes read) |
| `denied` (with a ticket) works over krb5 | 3 | Read 0, list 0, create `Permission denied` (3/3) |
| Control: `sec=sys`, uid 20001 | 3 | Read succeeded. uid 20002 `Permission denied`. uid 20001 claiming to be root also succeeded |
| `sec=sys` mount when the export policy is Kerberos only | 3 | `Operation not permitted` (3/3). A krb5 mount under the same condition succeeded 3/3 |
| `kdestroy` the ticket, then a new mount | 3 | Even `authorized` got `Permission denied` (3/3) |
| `kdestroy` while keeping the mount | 3 | Read and create both succeeded |

In the ONTAP audit (2,271 events), the ingest 4656 and 4663 events were `Source=HTTP` (25 each) and did not come with a `4624` (logon). The Kerberos logon (`4624`, authentication KRB5) appeared in only 2 `Source=CIFS` events, from the Windows client's SMB. The NFSv4 events were 4656 and 4663, with the SID ending -1150 as the principal and `SubjectUserName` `Not Present`. No NFSv4 Kerberos logon appeared in the audit (whether the audited event types had been narrowed was not checked).

- **Observation 1 (deleting the ticket)**: reads and creates still succeeded after `kdestroy` while the mount was kept (3 runs). A new mount got `Permission denied` (3 runs)
  - What the specification says: `rpc.gssd(8)` says the RPCSEC_GSS security context is established with a credential and is state shared by both ends (man7.org, checked 2026-12-10). The relationship between the context's lifetime and deleting the ticket is not in that man page
  - Judgment: I think the established context kept being used (not confirmed; I did not wait for the context to expire; reason: time; the default ticket lifetime is 10 hours). Expiring or deleting a ticket does not necessarily stop access over a mount in use
  - Next step: to stop access by expiry, unmount
- **Observation 2 (`sec=sys` mount)**: the 1st and 2nd runs gave `access denied by server` (`rc=32`) and the 3rd succeeded. In between, the export policy rule was changed through `any`, `sys` and 4 methods, the NFS credential cache was cleared, and a `unix_win` mapping for root (mapping `root` to a machine account) was added
  - What the specification says: the NetApp document on NFS Kerberos requirements (checked 2026-12-10) does not say that a mapping from a UNIX user to a Windows user is needed on an NTFS volume
  - Judgment: the cause is the absence of the root `unix_win`, the export policy rule, or the cache. Three conditions were changed and were not separated (I think the root `unix_win` is the cause, but this is unconfirmed)
  - Next step: to separate them, remove only the root `unix_win` and measure 3 times whether the `sec=sys` mount returns to failing. For using an NTFS volume over NFS, put the `unix_win` for root and each UNIX user in place first

#### Ingesting from an SSE-KMS bucket

**When the source bucket used SSE-KMS (a KMS key managed in your own account), the default roles the template creates could not ingest, and adding `kms:Decrypt` to both the ingest function's role and the state machine's role made it work.** Measured on 2026-12-10 (UTC) in ap-northeast-1, ONTAP 9.19.1P4D3, ingesting three 256 KiB objects with approval.

| Condition | Count | Result |
|---|---|---|
| Default roles (no `kms:Decrypt`) | 3 | `COMPLETED_WITH_ERRORS`, 3 `FAILED`, 0 B copied. The ingest function's `GetObject` (hash calculation) returned `AccessDenied: ... is not authorized to perform: kms:Decrypt`. The run ended in 16 to 18 s |
| Control 1: add `kms:Decrypt` to the ingest function's role only | 1 | `COMPLETED_WITH_ERRORS`, 3 `FAILED`. The failure moved one stage on: the Step Functions S3 `copyObject` (state machine role) got `S3.AccessDeniedException` for the same `kms:Decrypt` |
| Control 2: add it to both roles | 3 | `COMPLETED`, 3 `INGEST_VERIFIED`, 786,432 B |

- **Observation**: fixing only one role just moved the failure to the next stage
- **What the specification says**: downloading an SSE-KMS object needs `kms:Decrypt` on the key ([Using server-side encryption with AWS KMS keys](https://docs.aws.amazon.com/AmazonS3/latest/userguide/UsingKMSEncryption.html), checked 2026-12-10). The archive-verify-delete template description also says an SSE-KMS source needs `kms:Decrypt` and the template does not add it
- **Judgment**: the failure is as documented. Two roles need the permission (the role of the function that reads for hashing and verification, and the role of the state machine that calls the copy). What cannot be said: whether the role of the AWS Fargate task that handles objects over 5 GiB needs it too (reason: out of scope; Fargate is a different configuration)
- **Next step**: if the source is SSE-KMS, add `kms:Decrypt` on that key to both `IngestFunctionRole` and `IngestStateMachineRole` before approving

#### A source bucket with versioning enabled

**The ingest `CopyObject` carries no `versionId`, so from a bucket with versioning enabled the object copied is the current version of the source.** This is what the specification says. This Hub did not measure ingest from a versioned bucket.

- **What the specification says**: when versioning is enabled on the source bucket, the `x-amz-copy-source` header by default identifies the current version of the object. To copy another version, add `versionId`. Without it, S3 copies the latest version of the source object ([CopyObject API reference](https://docs.aws.amazon.com/AmazonS3/latest/API/API_CopyObject.html), checked 2026-12-09, read again on 2026-12-21 with no change)
- **What the implementation does**: the ingest article (published 2026-12-13) says that the ingest of archive-verify-delete passes the ETag from the listing in `CopySourceIfMatch`, so the copy fails if the source changes after the listing. It also says that `CopySource` carries no `versionId`, so the version copied is the current one at listing time

#### Objects per minute in the 1,000-object ingests

**Converting the time of each ingest of 1,000 objects of 1 KiB to objects per minute gives 26.5 at `MapConcurrency` 1, 98.8 at 4 (3.7 times as many as at 1), and 99.7 at 4 on an NTFS volume.** The per-minute figures are calculated as 1,000 divided by the time in minutes, not measured. The times are the values written in the ingest article (published 2026-12-13); all 1,000 objects were `INGEST_VERIFIED` in each, one run each. This Hub did not repeat them.

| Volume | `MapConcurrency` | Measured on | Time | Objects per minute (calculated) |
|---|---|---|---|---|
| UNIX | 1 | 2026-12-08 | 37 min 46 s | 26.5 |
| UNIX | 4 | 2026-12-08 | 10 min 7 s | 98.8 |
| NTFS | 4 | 2026-12-09 | 10 min 2 s | 99.7 |

The NTFS row is a volume on a workgroup CIFS server and is the same measurement as the last item of "Ingest that waits for a restore, and the approval validity". The volume type differs from the two UNIX rows.

#### Not measured

| Item | Reason category |
|---|---|
| The price of ingest (the efficiency viewpoint). The measurements in this section checked time, permissions and audit, not price | Out of scope |
| Resetting the owner from NFS on an NTFS volume after ingest | Out of scope (the write path is the NFS root, and its effect on an NTFS owner is a separate question) |
| Files over 5 GiB and the Fargate path | Out of scope (unrelated to this measurement) |
| `CopyObject` of objects of 1 MiB or more (1,000 objects were measured once on NTFS, at 1 KiB each) | Out of scope (only 21-byte and 1 KiB objects) |
| Flexible Retrieval `Bulk` and `Expedited` ingest, and Deep Archive `Expedited` (ingest path) | Out of scope (the measurements above are Deep Archive `Standard` and `Bulk`, and serial Flexible Retrieval `Standard`, only) |
| The minute-level time restores finished (Deep Archive `Bulk`, each serial object) | Gap in the record (the 1-minute polling record broke off) |
| EVTX audit logs, setting the SACL with the ONTAP `vserver security file-directory ntfs sacl` | Time (only XML, with the SACL set from Windows and over REST) |
| A workgroup comparison on the same file system as the AD-joined SVM | Budget (a separate file system was created for each SVM) |
| Repeating the DC-unreachable measurement, and an action that clears `ms_ldap` `unavailable` | Time (treated as a one-off measurement) |
| NFSv4 name matching on a UNIX volume of an AD-joined SVM when an AD user is the `UnixUser` and ingests | Out of scope (access point creation and the REST owner were measured; the NFSv4 ID-domain match was not checked) |
| An authenticated LDAP bind, several LDAP servers, slow LDAP responses | Time (one anonymous LDAP server) |
| An expired certificate, and checking the LDAPS procedure specification | Technically difficult (OpenSSL 3.0 `x509 -req` cannot make a certificate with a past expiry), time (the LDAPS procedure page was not read) |
| The name of the layer that holds the old `uidNumber`, and running `vserver nfs credentials flush` from the CLI | Technically difficult (the call over REST returned 404; the CLI route was not measured) |
| An LDAP stop longer than 6 hours, the interval before FSx for ONTAP moves to `MISCONFIGURED`, and the result after the NFS credential cache is cleared | Time (no transition during a 6-hour stop), technically difficult (the clearing operation returned 404 over REST) |
| An OIDC design with separate app clients, and an already assumed session after the token is invalidated (`GlobalSignOut`) | Out of scope (OIDC was one Amazon Cognito configuration) |
| Renewing the SAML IdP metadata certificate, and SAML encryption | Out of scope (SAML was one Keycloak configuration) |
| Which of the SAML `NotOnOrAfter` (1 minute after issuance) and `Conditions` (5 minutes) decides the refusal | Time (only times past 5 minutes were measured) |
| NFSv4 Kerberos authentication audit events, and waiting for a ticket to expire | Time (no NFSv4 Kerberos logon appeared, but whether the event types were narrowed was not checked; the default ticket lifetime is 10 hours) |
| Whether the role of a Fargate task handling objects over 5 GiB needs `kms:Decrypt` | Out of scope (Fargate is a different configuration) |
| Other ways of specifying the access point in an S3 Access Grants grant | Time (the two forms tried were refused) |

> **Design note**: every file that is ingested inherits the ACL of the parent directory it lands in. **In this measurement there was no way to specify per-file permissions at ingest time.** The design is to separate target directories by purpose and to decide their ACLs first.

---

### Decision Flow

```mermaid
graph TD
    A[Restrict access through an S3 access point] --> Q1{Restrict what}

    Q1 -->|who may use it| WHO[Layer 1<br/>explicit Deny + Condition<br/>aws:PrincipalArn]
    Q1 -->|where it came from| WHERE[Layer 1<br/>explicit Deny + Condition<br/>aws:SourceVpce]
    Q1 -->|which organization| ORG[Layer 1<br/>explicit Deny + Condition<br/>aws:PrincipalOrgID]
    Q1 -->|which prefix| PFX[Layer 1<br/>explicit Deny + NotResource<br/>+ s3:prefix]
    Q1 -->|what may be done| WHAT{Should the target action permission<br/>also be absent from the identity<br/>bound to the access point}

    WHAT -->|No: control at Layer 1| ACT[Layer 1<br/>list the actions in the explicit Deny]
    WHAT -->|Yes: also control at Layer 2| ID[Layer 2<br/>bind an identity that lacks<br/>the permission]

    WHO --> CHK[A narrower Allow does not narrow]
    WHERE --> CHK
    ORG --> CHK
    PFX --> CHK
    ACT --> CHK
    ID --> NEWAP[Separate access points per use<br/>the identity cannot be changed later]

    CHK --> NP{Want to use NotPrincipal}
    NP -->|yes| WARN["Needs role ARN + session ARN<br/>+ account ARN, all three<br/>and the session name cannot be fixed"]
    NP -->|no| OK[Write it as a Condition]
    WARN --> OK
```

The diagram carries the same content as the tables above: **pick a condition key per thing you are restricting, and in every case do not stop at a narrower `Allow`.** When "what may be done" has to be firmly blocked, the guarantee moves out of the Layer 1 policy and into the Layer 2 identity.

**This diagram is for choosing what to write.** The order in which what you wrote gets *decided* is in [How a request through an S3 access point is decided](../../../../ja/reference/decision-trees/access-point-authorization.md) (日本語). **Start there when working back from a symptom to a cause.**

---

<a id="verify-it-in-your-own-environment"></a>

## Verify it in your environment

| # | Step | What it establishes |
|---|---|---|
| 1 | Save the current policy with `get-access-point-policy` | What a full replacement would lose. **If there is no policy you get `NoSuchAccessPointPolicy`, so the way back is `delete-access-point-policy`** |
| 2 | With no policy attached, call `GetObject` | That an access point policy is not required |
| 3 | Allow only a role, then call `GetObject` as a different principal | That a narrower `Allow` does not narrow access |
| 4 | Add `Deny` + `Condition aws:PrincipalArn` and repeat | That it now narrows |
| 5 | Always try once with a principal that should get through | **That the `Deny` is not wider than intended** |
| 6 | Restore the saved policy and compare with `get-access-point-policy` | That the environment is back |

**Do not skip step 5.** The `NotPrincipal` behaviour looks correct as long as you only watch principals that ought to be refused. **Only by trying the principal you meant to exempt does the missing exception show up.**

**Policy changes take seconds to take effect.** About 6 seconds after applying, the previous policy's verdict still came back; results were stable after 10–12 seconds. **Reading a single call made immediately after applying a policy produces the wrong conclusion.** This verification hit exactly that, and the re-run is what caught it.

The current access point policy can be read with this read-only command.

```bash
aws s3control get-access-point-policy --account-id <account-id> --name <access-point-name> --query Policy --output text
```

### Expected output

```text
<access-point-policy-json-or-NoSuchAccessPointPolicy>
```

This reads only the current access point policy. It changes no policy and proves nothing about Layer 2 file permissions, the authorization verdict, or deletability.

---

### Common Misconceptions

| Misconception | Reality |
|---|---|
| You attach a bucket policy to an FSx for ONTAP S3 AP | There is no bucket, so you cannot. It is an access point policy |
| Same-account ownership is required, so another account cannot read the data | **It can.** Same-account ownership constrains creating the access point. When both the access point policy and the caller's identity-based policy allow it, a principal in another organization's account gets through (measured) |
| Without an access point policy, nobody has access | If the identity-based policy allows it, they do |
| Only what the `Allow` lists gets through | Same-account evaluation is a union. Narrowing needs an explicit `Deny` |
| An action missing from `Allow` cannot be performed | It can. Writing a narrower action set does not narrow either |
| `NotPrincipal` lets you carve out an exception | It needs the account ARN too, and a role needs its session ARN as well. **Unusable where the session name is not fixed** |
| `aws:SecureTransport` is what blocks plaintext | That branch is never reached; HTTP is redirected before authorization |
| Policies can be 20 KB, so JSON under 20 KB will be accepted | The check is post-normalization. **24,861 bytes was refused in measurement** |
| The file system identity can be swapped later | There is no update API. It means re-creating the access point |
| Re-creating the access point restores everything | The name can be reused, but **the alias changes** |
| Changing the policy can also change the `NetworkOrigin` restriction | Different mechanisms. `NetworkOrigin` cannot be changed after creation |
| An `Internet` origin access point cannot be reached from an S3 gateway endpoint | **It can** (measured). What decides it is the **caller subnet's routing**, not the origin type |
| With a gateway endpoint in place, on-premises callers also take the private path | They do not. **Traffic entering the VPC over VPN, Direct Connect, Transit Gateway or peering is not affected by gateway endpoint routes.** An Interface endpoint is required |
| `aws:SourceIp` can restrict a request that goes through a VPC endpoint | It cannot. **`aws:SourceIp` is absent on that path.** Use `aws:VpcSourceIp` (the two are mutually exclusive) |
| Fixing the access point policy and the identity policy is enough | If the request traverses a VPC endpoint, **the endpoint policy must allow it too.** The default allows everything, so this only bites once scoped |
| Permissions an AWS service created for itself can be used as-is | They may reference the access point **alias as a bucket-form ARN**, which returns `AccessDenied`. Change it to the **access point ARN form** |
| A "read-only access point" means writes are stopped | **The name does not say which layer stops them.** An explicit deny in the policy, or the identity's file permissions — verify separately |
| Binding a non-root identity makes it read-only | It does not. **If that identity holds write permission on the volume, it writes.** Confirm that writes actually fail |
| `AccessDenied` can be diagnosed from the policy | An unqualified `Access Denied` is **Layer 2** (file permissions). Searching the policy will not find the cause |
| With no `s3:` action in the access point policy, the files cannot be touched | They can. **The two layers are independent.** If the identity-based policy allows it and the bound identity holds the file permission, it goes through |
| A UNIX identity needs LDAP, and a Windows identity needs an AD join | Neither is required. **Measured with an SVM-local UNIX user and a workgroup-mode local Windows user.** An LDAP user also works, but `ldap` must be in `passwd` and `group` of `nsswitch` |
| When the LDAP server stops, an LDAP user's access point stops working | During a 32-minute stop, 96 of 96 `CopyObject` and `PutObject` calls succeeded, and during a 6-hour stop 150 of 150 `CopyObject` calls succeeded without a `MISCONFIGURED` state (one measurement each). A name first resolved during the stop becomes `FAILED` |
| The identity of a user who signed in with OIDC stays in the ONTAP audit or the file owner | It does not. It stays only in `webIdFederationData` of the CloudTrail data events; the file side shows the access point's user |
| The audit of a UNIX volume shows the name of the access point's caller | It does not. Only the numeric uid and gid are recorded |
| The ONTAP audit log tells you the calling IAM principal | It records the identity bound to the access point. Configure CloudTrail S3 data events for the access point to record the caller |
| `SubjectIP` in the audit log traces the caller | It does not. It is an AWS service-side address, and **it changed between consecutive requests in one session** |
| A file created by ingest (`CopyObject`) has a different owner or ACL from one written with `PutObject` | It does not. The owner is the access point's user, the ACL is inherited from the parent directory, and the ONTAP audit record has the same shape. The source bucket's information remains only in CloudTrail's `x-amz-copy-source` |
| On an AD-joined SVM the ONTAP audit shows the calling user's name | It does not. The SID is the domain user's, but `SubjectUserName` stays `Not Present` (it resolves on the SMB path) |
| Enabling auditing on the SVM records every volume | A UNIX-style volume with only mode bits produced **zero records**. An audit ACE is required |

---

### Limits of This Note

- **The cross-account measurement covers one pair of accounts, once.** The other account belongs to a different AWS Organizations organization, and the caller was an administrative role via IAM Identity Center. **Other combinations of organization relationship and principal type were not tried.**
- **Layer 1 behaviour does not depend on the ONTAP version**; access point policy evaluation happens on the S3 and IAM side. **Layer 2 and the audit behaviour do belong to ONTAP**, and reproducibility outside the recorded version (`9.18.1P3D1`) was not checked.
- **The lockout from putting `s3:*` in a `Deny` was not measured.** Recovery might require re-creating the access point, so it was deliberately not attempted.
- **Layer 1 policy behaviour was measured only on a UNIX-security-style volume.** Layer 2 and auditing were measured on both UNIX and NTFS, but **policy evaluation was not re-measured on the NTFS volume.** It is not expected to differ; that was not confirmed.
- **The reason SLAG caused the UNIX identity path to be denied is unconfirmed.** The effect was confirmed in both directions (denied on add, restored on remove), but **the cause was not tested.** A 2026-12-09 measurement that added an NFSv4 audit ACE produced no denial (9 of 9 succeeded); which of the ONTAP version, the way it was added, or the access point user made the difference was not determined.
- **The LDAP measurements are one OpenLDAP server each, anonymous, ONTAP 9.19.1P4D3, on 2026-12-09 to 10.** That no existing access point failed during the 32-minute stop and during the 6-hour stop is one observation each. A stop longer than 6 hours was not measured. That the `uidNumber` change was not reflected was measured 3 times per condition, but the mechanism of the layer holding the old value was not determined. STARTTLS and LDAPS were measured with one self-signed CA.
- **The OIDC measurements are an Amazon Cognito user pool (two settings), and SAML is one Keycloak configuration.** Whether the `sub` remains with role chaining or other identity providers was not measured. CloudTrail used existing trails, read only. Why failed assume attempts were not recorded is unknown (see the OIDC section).
- **The Windows identity path in the 2026-08-18 measurement used a workgroup-mode local user.** How the audit record looks on an AD-joined SVM was checked in a separate measurement on 2026-12-09 (`SubjectUserName` is not resolved and stays `Not Present`; see the ingest section above). **The ingest section covers one day, two file systems and ONTAP 9.19.1P4D3.**
- Auditing was measured in one configuration: **`file_operations` events, `xml` format.** Other event classes and log formats record different fields.
- **The VPC endpoint policy layer and the condition-key availability table are documented by AWS, not measured here.** What was measured is that `aws:SourceVpce` is populated through an S3 gateway endpoint.
- **Interface endpoints were not measured**, only a gateway endpoint. Neither was an on-premises path.
- Measurements come from **one Region (`ap-northeast-1`) and one file system**.

---

### Primary Sources

| Topic | Source |
|---|---|
| Dual-layer authorization, Block Public Access being unchangeable, `s3:PutAccessPointPolicy`, the configuration paths at creation and afterwards | [AWS: Managing access point access](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/s3-ap-manage-access-fsxn.html) |
| **The full list of authorizing layers (origin check → VPC endpoint policy → access point policy → identity policy → SCP), that same-account access needs only one of the two to allow, that an Allow-only policy does not restrict, condition-key availability and mutual exclusivity, that gateway endpoints do not route traffic entering the VPC from outside, and that VPC origin behaves as an explicit deny on `aws:SourceVpc`** | [AWS: Configuring network access for Amazon S3 access points](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/configuring-network-access-for-s3-access-points.html) |
| Access point ARN form (`arn:aws:s3:<region>:<account-id>:accesspoint/<name>`, objects as `/object/<key>`), and the alias form being immutable | [AWS: Referencing access points with ARNs, aliases, or virtual-hosted-style URIs](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/referencing-access-points-for-fsxn.html) |
| **That automatically created service roles cause `AccessDenied` by using a bucket-form ARN (`arn:aws:s3:::<alias>`), and must be changed to the access point ARN form** | [AWS: Troubleshooting S3 access point issues](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/troubleshooting-access-points-for-fsxn.html) |
| 20 KB policy limit, VPC configuration immutable after creation, HTTPS-only with an HTTP redirect, 10,000 access points per account per Region | [AWS: Access points restrictions and limitations](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-points-restrictions-limitations-naming-rules.html) |
| Properties specified when creating an access point, the volume needing a junction path | [AWS: Creating access points](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/create-access-points.html) |
| `CreateAndAttachS3AccessPoint` parameters and constraints | [AWS: CreateAndAttachS3AccessPointOntapConfiguration](https://docs.aws.amazon.com/fsx/latest/APIReference/API_CreateAndAttachS3AccessPointOntapConfiguration.html) |
| That `FileSystemIdentity` authorizes all file access requests and takes a UNIX or Windows identity | [AWS: OntapFileSystemIdentity](https://docs.aws.amazon.com/fsx/latest/APIReference/API_OntapFileSystemIdentity.html) |
| Same-account evaluation of identity-based and resource-based policies | [AWS: Policy evaluation logic](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic.html) |
| CloudTrail can record requests made through an Access Point when S3 data-event logging is configured; an Access Point attached to an Amazon FSx volume records an `AWS::FSx::Volume` resource | [Amazon S3: Monitoring and logging access points](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-points-monitoring-logging.html) |
| CloudFormation properties | [AWS: AWS::FSx::S3AccessPointAttachment](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-fsx-s3accesspointattachment.html) |
| ARN form, the authorization model, triage signals | [Authorization model in FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns](https://github.com/Yoshiki0705/FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns/blob/main/docs/s3ap-authorization-model.en.md) |
| Documents the Windows identity for a "joined Active Directory domain" (**the measurement here is broader**) | [AWS: Troubleshooting access points](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/troubleshooting-access-points-for-fsxn.html) |
| File access audit configuration (event classes, log format, delivery) | [FSx-for-ONTAP-Observability-integrations](https://github.com/Yoshiki0705/FSx-for-ONTAP-Observability-integrations) |

---

### Related Documents

- [How a request through an S3 access point is decided](../../../../ja/reference/decision-trees/access-point-authorization.md) (日本語) — **the evaluation order, and working back from a symptom to the layer that refused. Start here to read mechanism-first**
- [Domain — Security & Governance](../README.md) — the hub for this module
- [S3 Access Point authorizes every request as one identity](../../../../ja/domains/data-utilization/notes/reaching-data-without-copies.md) (日本語) — a deeper look at the Layer 2 mechanism
- [FSx for ONTAP S3 AP is not simply "S3"](../../../../ja/domains/data-utilization/notes/s3-access-point-constraints.md) (日本語) — prerequisites before creating an access point
- [Four paths end users take to the data](../../../../ja/playbooks/02-design/notes/how-end-users-reach-the-data.md#ブラウザ経路--3-層になる認可) (日本語) — the authorization layers as a whole
- [Pre-production review](../../../../ja/playbooks/04-build/checklists/pre-production-review.md) (日本語) — the irreversible items, `NetworkOrigin` among them
- [Limits and quotas](../../../../ja/reference/limits/) (日本語) — the measured policy-size and object-size values
- [Evidence policy](../../../evidence-policy.md)

## Read next

[Does SMB event 4624 count login actions?](smb-logon-audit-event-coverage.md)
