---
title: Open items for GCP and Amazon FSx for NetApp ONTAP peering and replication
lifecycle: [design, migrate, build]
domains: [data-protection, security-governance]
evidence: documented
source: https://cloud.google.com/netapp/volumes/docs/protect-data/replicate-ontap/overview
lang: en
---

# Open items for GCP and Amazon FSx for NetApp ONTAP peering and replication

[🏠 Repository home](../../en/README.md) | [Reference](../../ja/reference/README.md)

## Conclusion

This document records the items that are not yet established as a public procedure for cluster peering, SVM peering, SnapMirror, Break, and Reverse Resync between Google Cloud NetApp Volumes and Amazon FSx for NetApp ONTAP. The operations below must not be treated as runnable commands until the primary provider interface and evidence are available.

For FlexCache with FSx for ONTAP as the origin and Google Cloud NetApp Volumes (ONTAP mode) as the cache, the separate repository S3-Burst-on-ONTAP-Files holds a record of one real-system measurement on each of three days, 2026-12-17, 2026-12-18, and 2026-12-19 ([FlexCache measurement results](#flexcache-measurement-results)). For Google Cloud NetApp Volumes as the origin, the only record is one NFS measurement (64 B) made on 2026-12-19; SMB, concurrency, and other file sizes were not measured. SnapMirror and Reverse Resync have no real-system record and stay open. This document does not establish a public procedure for cluster peering and SVM peering with Google Cloud NetApp Volumes. It does record one observation per creation route on the FSx for ONTAP side (AWS API, console, CloudFormation) in which the peer paired with Google Cloud NetApp Volumes ([Comparing peer creation paths](#comparing-peer-creation-paths)).

On 2026-12-18, the same layout (FSx for ONTAP as the origin, Google Cloud NetApp Volumes as the cache) was measured with newer ONTAP versions (FSx for ONTAP 9.19.1P4D3, Google Cloud NetApp Volumes 9.19.1P5; on 2026-12-17 it was FSx for ONTAP 9.18.1P6). Each item was observed once. The findings are the four points below. Dates are Japan time, and the measurement behind the fourth point was made in the 0:00 hour of 2026-12-19 (2026-12-18 in UTC). Conditions and numbers are in [FlexCache measurement results](#flexcache-measurement-results).

- The extra spread of about one second in cache SMB waits is explained by the Linux SMB client (cifs.ko) asking the server about a name that does not exist only once per second. The spread disappeared when the wait method changed, so it is not a delay in how the cache shows the data. How this separates from server-side latency (which includes the network round trip and ONTAP processing) is in the 2026-12-19 measurement below.
- A write-back cache did not shorten write time when writing new 64 B files one at a time. The p50 until fsync (the OS call that commits written data to storage) returned was about 2 times that of a write-around cache.
- The AWS-side cluster peer and SVM peer could be created through the AWS API, the console, and CloudFormation, and each paired with Google Cloud NetApp Volumes. No ONTAP CLI was used for the AWS-side creation.
- The only path that could create an unauthenticated cluster peer was the ONTAP CLI (`-no-authentication true`). While such a peer remained, the ONTAP policy could not be set back to require authentication.

On 2026-12-19, the same layout was measured for the six points below (each item observed once; dates and times are Japan time). Conditions and numbers are in [FlexCache measurement results](#flexcache-measurement-results).

- An authenticated cluster peer could be created through the AWS API, the console, and CloudFormation. On the Google Cloud NetApp Volumes side, ONTAP REST created it, while `cluster peer create` through the CLI proxy ended with `Interrupted` in about 2 seconds. The AWS API returned available 4 minutes 22 seconds to 12 minutes 19 seconds after the AWS side was created. ONTAP showed Available / ok at the check 8 to 12 seconds after the Google Cloud NetApp Volumes side was created, so measured from the creation on the Google Cloud NetApp Volumes side the AWS API took 2 minutes 28 seconds to 11 minutes 20 seconds (one run each).
- One cold NFS read on the cache is 9 RPCs, and their response times total p50 18.30 ms (64 B, concurrency 1, n=30, `actimeo=0`).
- With Google Cloud NetApp Volumes as the origin and FSx for ONTAP as the cache over NFS (64 B, concurrency 1, n=30), a write to the origin became readable on the cache at p50 49.5 ms.
- With the SVMs of FSx for ONTAP and Google Cloud NetApp Volumes joined to AWS Managed Microsoft AD, the cache and the origin could be mounted over SMB with both NTLMv2 and Kerberos. The interval of about one second stayed the same when the authentication method changed.
- Over SMB, the about one second appeared in client-side latency (the waiting inside the client between receiving a response and sending the next request). Server-side latency (the time from sending a request to receiving its response, excluding waiting inside the client; it includes the network round trip and ONTAP processing) for a request for a name that does not exist was p50 0.39 ms (cache, n=30).
- Reads of 10,000 files of 4 KiB were capped in some conditions by the IOPS limit (1,024) of the Google Cloud NetApp Volumes pool, so files/s on the cache is not a limit of FlexCache itself. The same procedure with the limit raised to 8,192 IOPS removed the cap.

In this document, a LIF is a logical network interface that an SVM or cluster exposes in ONTAP.

## Get started

| Phase | Purpose | Primary actor | Required evidence | Stop condition |
|---|---|---|---|---|
| 1 | Confirm direction and targets | GCP / AWS operators | Source/destination recorded values | Stop when direction differs |
| 2 | Establish provider interface | GCP / AWS operators | Official API/CLI specification | Mark open if interface is unknown |
| 3 | Verify peering bilaterally | GCP / AWS operators | Fresh reads from both sides | Stop on one-sided state |
| 4 | Verify replication state | Storage operators | Source/destination/role/state | Stop on contradictory state |
| 5 | Validate sample data | GCP Linux operator | Private run record | Keep open if evidence is incomplete |

## Target topology

| Role | Provider | Resource | Direction | Status |
|---|---|---|---|---|
| Cluster source | FSx for ONTAP or Google Cloud NetApp Volumes | `<source-cluster>` | source | Must be resolved in the private record |
| SVM source | FSx for ONTAP or Google Cloud NetApp Volumes | `<source-svm>` | source | Must be resolved in the private record |
| SnapMirror source volume | FSx for ONTAP | `<snapmirror-source-volume>` | FSx for ONTAP to Google Cloud NetApp Volumes | Candidate role |
| Google Cloud NetApp Volumes destination volume | Google Cloud NetApp Volumes | `<gcnv-destination-volume>` | destination | Provider API check required |
| Reverse destination | FSx for ONTAP | `<reverse-destination-volume>` | Google Cloud NetApp Volumes to FSx for ONTAP | DP/read-only check required |
| FlexCache origin volume | `<provider>` | `<origin-svm>:<origin-volume>` | origin | Resolve the direction and volume type in the private record. Google Cloud NetApp Volumes can be an origin only in ONTAP-mode |
| FlexCache cache volume | `<provider>` | `<cache-svm>:<cache-volume>` | cache | Google Cloud NetApp Volumes's creation interface is documented; resolve identity and owner in the private record |

Do not fill these values by guessing from existing resource names. Confirm them with the private record and provider read-only responses.

## Cluster peering

> **Status: open**
>
> The public procedure has not established the Google Cloud NetApp Volumes initiation interface, the FSx for ONTAP acceptance interface, the generated ONTAP command, passphrase handoff, or expiry predicate. Resolution requires the current Google Cloud NetApp Volumes API/CLI contract, FSx for ONTAP ONTAP CLI/REST documentation, and an actual response record.

Required resolution inputs:

- Full Google Cloud NetApp Volumes replication resource name.
- API method, request body, and asynchronous operation completion predicate.
- Hybrid peering response fields.
- Exact generated command syntax and passphrase prompt.
- FSx for ONTAP actor, target selector, pre-state, and post-state.
- Bilateral checks for peer identity, intercluster addresses, availability, and authentication.

The following is a **non-runnable input inventory**, not a command:

```text
Google Cloud NetApp Volumes replication resource: <resource-name>
Google Cloud NetApp Volumes method: <documented-method>
FSx for ONTAP acceptance interface: <documented-cli-or-rest-interface>
Peer cluster identity: <peer-cluster>
Peer intercluster addresses: <peer-addresses>
Passphrase handoff: <approved-private-channel>
Expiry predicate: <documented-expiry-field-and-condition>
```

## SVM peering

> **Status: open**
>
> The official interface for accepting an SVM peer request initiated by Google Cloud NetApp Volumes on FSx for ONTAP, exact SVM selectors, application list, and bilateral post-state are not established in this public procedure.

Do not accept a one-sided `peered` result. Both sides must read and record the following under one run ID:

- local SVM identity
- peer SVM identity
- peer cluster identity
- applications such as SnapMirror or FlexCache
- peering state
- dedicated-role and ownership match

Stop before replication when either read is unavailable, identities differ, or requested applications are missing.

### Verified read-only state

> **Evidence: verified** (2026-09-28, `ap-northeast-1`, ONTAP 9.18.1P6)
>
> The target SVM was `running`. The SVM peer was `peered` with `snapmirror, flexcache` applications. The corresponding cluster peer was `Unavailable`. An existing SnapMirror relationship reported `Snapmirrored`, `Idle`, and `Healthy true`.

This confirms that an SVM peer and a SnapMirror relationship exist. The `Unavailable` cluster-peer state means that this read-only check does not establish end-to-end replication or Reverse Resync readiness. The relationship creation and Reverse Resync are recorded in [SnapMirror and Reverse Resync run record](#snapmirror-and-reverse-resync-run-record). Do not create a new relationship, break, resync, or create a FlexCache relationship based on this observation.

## FlexCache

> **Status: open** (this repository's own real-environment record, and the direction with Google Cloud NetApp Volumes as the origin)
>
> - For FSx for ONTAP as the origin and Google Cloud NetApp Volumes (ONTAP mode) as the cache, the separate repository S3-Burst-on-ONTAP-Files holds a record of one real-system measurement made on 2026-12-17 (over HA VPN; NFS, SMB, and S3 Access Points). On 2026-12-18, newer ONTAP versions were also measured for write-back, the peer creation paths, and the cause of the extra spread of about one second in SMB. On 2026-12-19, authenticated cluster peers, the RPC breakdown of NFS, Google Cloud NetApp Volumes as the origin, SMB joined to Active Directory, where the delay occurs, and reads of small files were measured. All are in [FlexCache measurement results](#flexcache-measurement-results). Each is a single observation and is not generalized. The [cross-cloud note](../../ja/domains/data-utilization/notes/cross-cloud-analytics-without-extra-copies.md#構成ごとの確認状況) (日本語) also summarizes it.
> - For Google Cloud NetApp Volumes as the origin, S3-Burst-on-ONTAP-Files holds one NFS measurement (64 B) made on 2026-12-19. There is no record for SMB, concurrency, or other file sizes. SnapMirror has one separate record ([SnapMirror and Reverse Resync run record](#snapmirror-and-reverse-resync-run-record)).
> - This repository's own record covers only two things. A FlexCache origin volume was prepared on FSx for ONTAP, separate from the SnapMirror volume. The SVM-peering application list included `flexcache`. This repository's real environment did not confirm the cache owner, the individual origin and cache resource identities, the read/write mode, or the cache state after creation.

>
> **What the public documentation covers** (read on 2026-11-03; see [Google Cloud NetApp Volumes public interface](#google-cloud-netapp-volumes-public-interface)): Google Cloud NetApp Volumes's public documentation describes three things.
>
> - How to create a Cache: `--cache-parameters` of `gcloud beta netapp volumes create`
> - How to check it afterwards: `cacheParameters.cacheState` returned by `gcloud beta netapp volumes describe`
> - What to do before deleting it: disable write-back first if it is enabled
>
> The `Creation interface` and `Post-state query` rows in the table "Items to decide before starting a FlexCache" below can be filled from these three points.

### Status by direction

| Direction (origin → cache) | Status | Basis and scope |
|---|---|---|
| FSx for ONTAP → Google Cloud NetApp Volumes (ONTAP mode) | One real-system measurement per condition | [Verification record](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/7589b5515f10d6660c1954d546fbec31025c6d11/docs/en/verification/flexcache-gcnv-data-path.md) in S3-Burst-on-ONTAP-Files. Measured on 2026-12-17, 2026-12-18, and 2026-12-19 over HA VPN (the ONTAP version and the pool performance setting may differ between days; the conditions are under [FlexCache measurement results](#flexcache-measurement-results)). Each is a single observation |
| Google Cloud NetApp Volumes (ONTAP mode) → FSx for ONTAP | `documented`, plus one NFS run on real systems (2026-12-19) | Google Cloud NetApp Volumes's public documentation (read 2026-11-03). On real systems, the S3-Burst-on-ONTAP-Files [verification record](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/7589b5515f10d6660c1954d546fbec31025c6d11/docs/en/verification/flexcache-gcnv-data-path.md) measured NFS once on 2026-12-19 (64 B, concurrency 1, n=30; [Write time with Google Cloud NetApp Volumes as the origin](#write-time-with-google-cloud-netapp-volumes-as-the-origin)). SMB and SnapMirror stay open |

### Direction-specific FlexCache diagrams

- [FlexCache: FSx for ONTAP origin to Google Cloud NetApp Volumes cache](../../_assets/images/gcp-fsx-ontap-flexcache-fsx-origin-to-gcnv-cache-en.svg) ([dark theme](../../_assets/images/gcp-fsx-ontap-flexcache-fsx-origin-to-gcnv-cache-en-dark.svg))
- [FlexCache: Google Cloud NetApp Volumes origin to FSx for ONTAP cache](../../_assets/images/gcp-fsx-ontap-flexcache-gcnv-origin-to-fsx-cache-en.svg) ([dark theme](../../_assets/images/gcp-fsx-ontap-flexcache-gcnv-origin-to-fsx-cache-en-dark.svg))

The Open label in the two diagrams above means that this repository's real environment has not confirmed cache creation or the post-create state. That the creation interface is documented is a separate matter. Including `flexcache` in the SVM peering applications is not evidence that cache creation succeeded.

### Items to decide before starting a FlexCache

The table below is a template for you to fill in for your own configuration. Each `<…>` is a value you replace; this document does not hold these values. Decide every row before you create a FlexCache relationship.

| Item | Value to replace |
|---|---|
| Origin provider / cluster / SVM / volume | `<origin-provider>` / `<origin-cluster>` / `<origin-svm>` / `<origin-volume>` |
| Cache provider / cluster / SVM / volume | `<cache-provider>` / `<cache-cluster>` / `<cache-svm>` / `<cache-volume>` |
| Origin/cache direction | `<origin-to-cache-direction>` |
| Volume type and security style | `<origin-volume-type>` / `<cache-volume-type>` / `<security-style>` |
| Client protocol | `<nfs-or-smb>` |
| Creation interface | `<documented-gcnv-or-ontap-interface>` |
| Post-state query | `<documented-cache-state-query>` |

After creation, verify the origin and cache identities, the cache state, the SVM peer state, and the content reads as separate results. Do not create, modify, or delete a cache when your own records do not confirm the creator, target resource, current state, dependencies, and inverse operation. FlexCache is not the S3 Access Points path; validate the NFS/SMB path to the cache volume separately.

### Google Cloud NetApp Volumes public interface

**This is what Google Cloud NetApp Volumes's public documentation says (read 2026-11-03). It is not a record of a real-environment run.**

| Direction (Origin → Cache) | Create the Cache | Check afterwards | Delete |
|---|---|---|---|
| FSx for ONTAP → Google Cloud NetApp Volumes | [`gcloud beta netapp volumes create`](https://docs.cloud.google.com/netapp/volumes/docs/configure-and-use/volumes/cache-ontap-volumes/create-flexcache-volume) with `--cache-parameters` carrying the origin's cluster name, SVM name, volume name, and intercluster LIF IPs | Read `cacheParameters.cacheState` from `gcloud beta netapp volumes describe`. For `PENDING_CLUSTER_PEERING`, run the returned `cluster peer create` on the origin FSx for ONTAP; for `PENDING_SVM_PEERING`, run the returned `vserver peer create`. Wait a minute and read again; Google Cloud NetApp Volumes's documentation treats `PEERED` as the creation being complete | Delete like any other volume. If write-back is enabled, disable it first ([Manage FlexCache volumes](https://docs.cloud.google.com/netapp/volumes/docs/configure-and-use/volumes/cache-ontap-volumes/manage-flexcache-volume)) |
| Google Cloud NetApp Volumes (ONTAP-mode) → FSx for ONTAP | Run ONTAP `volume flexcache create` on FSx for ONTAP, after peering the clusters and SVMs with [the ONTAP-mode procedure](https://docs.cloud.google.com/netapp/volumes/docs/ontap/peer-clusters-svms) | `volume flexcache show`, `cluster peer show`, and `vserver peer show` on FSx for ONTAP | Follow ONTAP's procedure for deleting a FlexCache relationship |

Google Cloud NetApp Volumes's documentation states these conditions:

- Disable access-time updates on the origin volume.
- Give the cache the same security style as the origin. The cache's protocol determines it, and a cache does not support NFSv4.2.
- Create the cache at its intended size. Google Cloud NetApp Volumes's documentation says not to start small and grow it later.
- The communication prerequisites are shared with SnapMirror and volume migration, and a network connection and cluster peering built for migration or external replication can be reused.
- Peering times out after one hour in `PENDING_CLUSTER_PEERING` or `PENDING_SVM_PEERING`. Use `gcloud beta netapp volumes establish-peering` to correct a wrong IP and restart.
- ONTAP-mode volumes cannot be created, viewed, updated, or deleted from the Google Cloud console or the Google Cloud CLI.
- The [release notes](https://docs.cloud.google.com/netapp/volumes/docs/release-notes) call FlexCache allow-listed GA (GA that needs allow-list registration) as of 2025-09-24. Check that it is enabled in the target project first.

**Do not read the interface table and the conditions above as a run procedure.** This repository has no run record showing that the syntax Google Cloud NetApp Volumes returns is accepted by the ONTAP version of FSx for ONTAP, so that stays open. The `describe` output contains a passphrase; redact it when recording.

### Comparing peer creation paths

There are three paths for creating the FSx for ONTAP-side cluster peer and SVM peer: the AWS API, the console, and CloudFormation. All three created the peers in the configuration paired with Google Cloud NetApp Volumes (2026-12-18, one observation per path; no ONTAP CLI was used for the AWS-side creation). The input fields were checked against the [CreateClusterPeer API reference](https://docs.aws.amazon.com/fsx/latest/APIReference/API_CreateClusterPeer.html) and [`AWS::FSx::ClusterPeer`](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-fsx-clusterpeer.html) (read in full on 2026-12-18). Both include `AllowedSvmMode` and `PassphraseSecretArn`. The CloudFormation reference reads `AllowedSvmMode` as required and `PassphraseSecretArn` as optional.

| Path | Input and call | Until the cluster peer is available | From the accept on the Google Cloud NetApp Volumes side until the SVM peer is PEERED |
|---|---|---|---|
| AWS API (boto3) | The call returned in 0.3 seconds. Creating an SVM peer before a cluster peer exists returned a synchronous BadRequest | About 10 minutes from creation | The 16:43 check, 1 minute 24 seconds after the accept at 16:41:36 Japan time, showed INITIATED, and the 16:46 check, 4 minutes 24 seconds after it, showed PEERED (checks were made to the minute, so it became PEERED between 16:43 and 16:46) |
| Console | Three input fields. There is no `AllowedSvmMode` field, and the value after creation was ALL. Missing input produced a per-field message. A failure after creation showed only a red flash message | About 3 minutes 49 seconds | 47 seconds |
| CloudFormation | The second attempt, after creating the cluster peer on the Google Cloud NetApp Volumes side first, succeeded in 52 seconds. The first attempt, without it, left SvmPeer in CREATE_FAILED (`(no access)`) and rolled back | Within 70 seconds | About 5 minutes |

Each path was observed once, so the differences in duration cannot be attributed to the path. The time at which the cluster peer on the Google Cloud NetApp Volumes side was created also differed between paths.

The FSx for ONTAP user guide says that when the cluster peer allows all SVMs, an SVM peer becomes active without an approval step. In this observation, an SVM peer created from the FSx for ONTAP side needed an accept on the Google Cloud NetApp Volumes side (results per `AllowedSvmMode` are in the next section).

### AllowedSvmMode and unauthenticated peers

The values of `AllowedSvmMode` are `ALL`, `NONE`, and `SPECIFIED`. `SPECIFIED` requires `AllowedSvmIds` (confirmed in the API reference). The cluster peer describe call returned `AllowedSvmMode` for every value.

The table below shows the result of creating an SVM peer for each `AllowedSvmMode` (2026-12-18, one observation per condition).

| `AllowedSvmMode` | SVM peer created from the FSx for ONTAP side with the AWS API | SVM peer created from the Google Cloud NetApp Volumes side with ONTAP |
|---|---|---|
| `ALL` | Created | Peered in about 10 seconds (no approval) |
| `SPECIFIED` (includes the target SVM) | Created | Peered in about 7 seconds (no approval) |
| `NONE` | Created | Stayed initiated on the Google Cloud NetApp Volumes side and pending on the FSx for ONTAP side |
| `SPECIFIED` (does not include the target SVM) | Created | Stayed initiated on the Google Cloud NetApp Volumes side and pending on the FSx for ONTAP side |

In this observation, `AllowedSvmMode` took effect only for requests created from the peer's ONTAP side. No rejection error message appeared. An SVM peer created from ONTAP did not appear in the AWS describe call. The observation time differed by condition: about 5 minutes for `NONE`, 2 minutes 45 seconds for `SPECIFIED` (includes the target SVM), and about 20 seconds for `SPECIFIED` (does not include it). For `ALL`, the observation time was not recorded.

What was observed about unauthenticated cluster peers (0:00 hour of 2026-12-19 Japan time, 2026-12-18 in UTC; one observation each):

- The only path that could create one was `-no-authentication true` in the ONTAP CLI (ONTAP REST on FSx for ONTAP, the CLI proxy on Google Cloud NetApp Volumes). While `is-unauthenticated-access-permitted` in `cluster peer policy` is false, the request is rejected with `Creation of an unauthenticated peering relationship is currently forbidden.` The policy must be set to true on both sides. Both sides were false before the measurement.
- The AWS SDK (boto3) rejected the call before sending it, with `ParamValidationError`, when `PassphraseSecretArn` was omitted. With the SDK's validation turned off, the service returned `BadRequest: ... Member must not be null`. CloudFormation went to CREATE_FAILED in 4 seconds when it was omitted (the reference reads it as optional). On the Google Cloud NetApp Volumes REST API, omitting the authentication field made ONTAP generate a passphrase, and `authentication.in_use=none` returned 400.
- In the AWS API, an unauthenticated peer had neither State nor InUse in `AuthenticationStatus`, and `AllowedSvmMode` was null. It took 1 to 2 minutes to appear in the AWS API (one observation).
- Setting the policy back to false was rejected with ONTAP error 4653209 while an unauthenticated peer remained. The message states that the policy cannot be changed to require authentication while an unauthenticated relationship exists, and shows the commands to list such relationships and to change one to use authentication.

The operations run before setting the FSx for ONTAP policy back to false, and their results, were as follows. After each step, the operation to set the policy back to false was run. The S3-Burst-on-ONTAP-Files verification record counts the successful set-back as step 4 and calls the sequence four steps; the three rows below are its steps 1 to 3.

| Step | Operation | Result of setting the policy back to false right after |
|---|---|---|
| 1 | Delete the cache (unmount, offline, delete) | Rejected |
| 2 | Delete the SVM peer with the AWS API (about 30 seconds) | Rejected |
| 3 | Delete the unauthenticated cluster peer with the AWS API (10 seconds) | Succeeded |

The only rejection condition was whether an unauthenticated cluster peer remained. The policy on the Google Cloud NetApp Volumes side was rejected with the same message while an unauthenticated peer remained, and could be set back to false after the peer on the Google Cloud NetApp Volumes side was deleted through REST. The alternative named in the message (`cluster peer modify -auth-status-admin use-authentication`, which changes the peer to use authentication) was not run, because it requires placing the same passphrase on both sides.

### Write-back requirements and creating one on Google Cloud NetApp Volumes

The write-back requirements in the ONTAP documentation are as follows. The sources are five NetApp pages, all read in full: the [overview](https://docs.netapp.com/us-en/ontap/flexcache-writeback/flexcache-write-back-overview.html) and the [enable and manage procedure](https://docs.netapp.com/us-en/ontap/flexcache-writeback/flexcache-writeback-enable-task.html) on 2026-12-18, and the [prerequisites](https://docs.netapp.com/us-en/ontap/flexcache-writeback/flexcache-write-back-prerequisites.html), the [guidelines](https://docs.netapp.com/us-en/ontap/flexcache-writeback/flexcache-write-back-guidelines.html), and the [architecture](https://docs.netapp.com/us-en/ontap/flexcache-writeback/flexcache-write-back-architecture.html) on 2026-12-19.

- ONTAP 9.15.1 or later (overview, prerequisites). However, 9.15.1 is not recommended for production workloads, and 9.17.1P1 or later is strongly advised on both the origin and the cache (prerequisites, guidelines)
- To enable it, add `-is-writeback-enabled true` at creation, or use `volume flexcache config modify`. Advanced privilege is required (enable and manage procedure)
- Disable it before deleting (enable and manage procedure)
- When free space on the origin volume falls to 20% or less, the cache switches to write-around automatically (guidelines)
- For NFSv3, writes reach the origin when another cache accesses the data, or when the file has been idle for 2 minutes or more (5 minutes at most) (architecture)
- When a cache is disconnected from the origin, reads of a file for which the cache holds the exclusive write-lock delegation hang at every site. If the disconnection lasts, an administrator can revoke the delegation manually at the origin, and doing so loses the unflushed data for that file at the disconnected cache (architecture; the page limits manual revocation to a catastrophic disruption between the cache and the origin)

What was observed when creating a write-back cache in a Google Cloud NetApp Volumes ONTAP-mode pool (2026-12-18, one observation):

- `gcloud netapp volumes create ... --cache-parameters ... write-back-enabled=true` was rejected. The message was `INVALID_ARGUMENT: cannot create volume in ONTAP Mode storage pool via the GCNV Create Volume API. Use the ONTAP Mode API ...`.
- With the CLI proxy (`gcloud netapp storage-pools execute`), prefixing the command with `set -privilege advanced;` let `volume flexcache create ... -is-writeback-enabled true` through. Without the prefix it returned `unable to parse command`. Creation took about 17 seconds, and no origin-side setting was needed.
- Re-creating a volume with the name of one deleted just before required a 180-second wait.

### Setup tips for FlexCache

The following comes from the S3-Burst-on-ONTAP-Files verification record: the build order for this configuration and the points where setup stalled. The rows that carry a date at the end are findings from the measurements of 2026-12-18 and 2026-12-19 (Japan time). It is a single observation for FSx for ONTAP as the origin and Google Cloud NetApp Volumes as the cache, and is not generalized to other environments.

Build order for this configuration:

1. Private services access (a /20 range)
2. Storage pool (ONTAP mode)
3. HA VPN (four tunnels, BGP), with the private services access range added to the Cloud Router custom advertisements
4. Cluster peer and SVM peer
5. FlexCache (Google Cloud NetApp Volumes as the cache)

| Situation | Observed behavior and the recorded handling |
|---|---|
| Cluster-peer passphrase | AWS does not issue it. On the AWS side it was passed as the ARN of a Secrets Manager secret, and the same value was also placed in Google Secret Manager. Google Cloud NetApp Volumes's `-generate-passphrase` expires after one hour and shows the value on screen, so it was not used |
| Creating the cluster peer on the Google Cloud NetApp Volumes side | `cluster peer create` for a passphrase-authenticated peer needed interactive input in the CLI proxy and could not be used (2026-12-17), so the peer was created through ONTAP REST. `cluster peer create` with `-no-authentication true` ran in the CLI proxy (0:00 hour of 2026-12-19). A passphrase peer also ended with `Interrupted` in about 2 seconds in the CLI proxy (the same when the passphrase was piped to standard input), and was created through `authentication.passphrase` in ONTAP REST (2026-12-19) |
| AWS-side SVM peer State | The API State stayed INITIATED for a while after creation, while ONTAP REST and `vserver peer show` on Google Cloud NetApp Volumes reported peered during that time. The FSx for ONTAP console showed PEERED. For an SVM peer created from the FSx for ONTAP side, ONTAP showed peered about 6 seconds after the accept on the Google Cloud NetApp Volumes side, and the API returned PEERED about 13 minutes 40 seconds and about 10 minutes 54 seconds after the accept (once each, checked at 10-second intervals, 2026-12-19) |
| Cache size | The minimum is 100 GB. A 20 GB request failed as a job |
| Creating a write-back cache with `gcloud` | Rejected in an ONTAP-mode pool. Prefixing the command with `set -privilege advanced;` in the CLI proxy let it through ([Write-back requirements and creating one on Google Cloud NetApp Volumes](#write-back-requirements-and-creating-one-on-google-cloud-netapp-volumes)) (2026-12-18) |
| Creating peers with CloudFormation | Create the cluster peer on the Google Cloud NetApp Volumes side first. Deploying without it left SvmPeer in CREATE_FAILED (`(no access)`) and rolled back. Deleting the stack removed the FSx for ONTAP-side SVM peer and cluster peer, but the cluster peer on the Google Cloud NetApp Volumes side remained and had to be deleted through REST (the same as when deleting through the AWS API). cfn-lint 1.56.2 does not include `AWS::FSx::ClusterPeer` and returned E3006, while `aws cloudformation validate-template` passed (2026-12-18) |
| Order of deleting peers | Deleting an SVM peer while a cache remained was accepted by the API and then rejected asynchronously with ONTAP error 9896084. Deleting a cluster peer while an SVM peer remained returned a synchronous BadRequest. Deleting the SVM peer on the AWS side also removed the SVM peer on the Google Cloud NetApp Volumes side (2026-12-18) |
| Cannot set the policy back to require authentication | An unauthenticated cluster peer remains. Deleting that peer allowed it ([AllowedSvmMode and unauthenticated peers](#allowedsvmmode-and-unauthenticated-peers)) (0:00 hour of 2026-12-19) |
| SMB waits on the cache spread to about 1 second | When the reader kept opening a name that did not exist, p50 was about 500 ms. Confirming the name with `os.listdir()` before opening, or repeating `ls` in `smbclient`, made it visible in tens of milliseconds. The spread is explained by the Linux SMB client (cifs.ko) asking only once per second ([How the SMB wait method changes the value](#how-the-smb-wait-method-changes-the-value)) (2026-12-18) |
| A second peer to the same remote cluster | One file system can have only one cluster peer to each remote cluster. Creating an `AWS::FSx::ClusterPeer` with the same `PeerAddresses` while one peer existed ended in CREATE_FAILED in 4 seconds. Delete the existing peer first (2026-12-19) |
| State in the AWS API against the state in ONTAP | ONTAP showed Available / ok 8 to 12 seconds after the creation on the Google Cloud NetApp Volumes side, but the AWS API returned available after 4 minutes 22 seconds, 9 minutes 37 seconds, and 12 minutes 19 seconds. CREATE_COMPLETE of `AWS::FSx::ClusterPeer` came in about 10 seconds and does not wait for the other side's peer creation or for available. Estimate the wait from the state in the AWS API (2026-12-19) |
| Creating the direction with Google Cloud NetApp Volumes as the origin | Creating the origin volume on the Google Cloud NetApp Volumes side needs `-aggregate` (rejected without it). Creating the cache on the FSx for ONTAP side through ONTAP REST needs `aggregates` (code 460770 without it). A name that failed cannot be reused for 180 seconds (2026-12-19) |
| SMB joined to Active Directory | The SVM on the Google Cloud NetApp Volumes side needs a DNS configuration first (not needed for a workgroup), and the security group of the AD must allow the Google Cloud NetApp Volumes private services access range. One SVM can have one CIFS server, and the workgroup server is deleted first. Kerberos cannot be used with an IP address, so write the FQDN in a DNS A record or in `/etc/hosts` on the client so that `cifs/<FQDN>` resolves (2026-12-19) |
| Cleaning up SMB joined to Active Directory | The CIFS server on the Google Cloud NetApp Volumes side was deleted with the CLI `vserver cifs delete -skip-ad-account-delete true`, not with a REST DELETE. The computer account stays in the AD, so delete it separately on the AD side. On the FSx for ONTAP side, deletion failed with ONTAP error 655637 while secure dynamic DNS updates to the AD were enabled. `ActiveDirectoryConfiguration` in AWS remained in describe after the ONTAP CIFS server was deleted (2026-12-19) |
| Changing the performance of the storage pool | Raising IOPS and throughput together by a large amount can fail. Specifying 8,192 IOPS with 512 MiB/s and 4,096 IOPS with 256 MiB/s failed with `resource pool is currently exhausted`. Raising IOPS stepwise to 2,048, 4,096, and 8,192 while keeping the throughput at 128 MiB/s succeeded. Before measuring load, check `totalIops` and `totalThroughputMibps` of the pool (2026-12-19) |
| ping does not reach the Google Cloud NetApp Volumes NAS LIF | After the security group allowed ICMP from the client VM's range, ping reached the FSx for ONTAP NFS LIF. The Google Cloud NetApp Volumes NAS LIF did not answer ICMP in any of 5 attempts. The reason was not confirmed (2026-12-18) |

### FlexCache measurement results

The source is the [verification record](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/blob/7589b5515f10d6660c1954d546fbec31025c6d11/docs/en/verification/flexcache-gcnv-data-path.md) in S3-Burst-on-ONTAP-Files. Each result in this section is a single observation and is not generalized to other environments or conditions. This document's evidence tier (see the [evidence policy](../evidence-policy.md)) stays `documented`; this section does not raise it.

The measurement environment differs from day to day. On 2026-12-17, the origin (FSx for ONTAP) ran ONTAP 9.18.1P6. On 2026-12-18 and 2026-12-19, FSx for ONTAP ran ONTAP 9.19.1P4D3 and Google Cloud NetApp Volumes ran 9.19.1P5. On 2026-12-18, the environment and conditions other than the mount options were the same as on 2026-12-17. The conditions of 2026-12-19 are stated in each item below. The full mount options of the 2026-12-17 measurement were not recorded, so they cannot be called the same. The 2026-12-18 SMB mount carried `actimeo=1,closetimeo=1,serverino,soft` by default, in addition to `vers=3.0,cache=none`. Because the ONTAP versions and the pool performance setting may differ between days, values from different days are not placed in the same table. The pool IOPS setting of 2026-12-17 and 2026-12-18 was not recorded.

Dates and times are all in Japan time. The unauthenticated cluster peer measurement (including the run of the order that sets the policy back to require authentication) was made in the 0:00 hour of 2026-12-19 Japan time (2026-12-18 in UTC).

#### Time until an origin write is readable on the cache

The conditions are in the table below (2026-12-17).

| Condition | Value |
|---|---|
| Measurement date | 2026-12-17 (one session) |
| Origin | FSx for ONTAP (ap-northeast-1, SINGLE_AZ_1, ONTAP 9.18.1P6) |
| Cache | Google Cloud NetApp Volumes in ONTAP mode (asia-northeast1, Flex service level, 1,024 GiB storage pool) |
| Connection | HA VPN (four tunnels, BGP) |
| Files and counts | 64 B files, concurrency 1, n=30, 0 timeouts |
| Mounts and authentication | NFSv3 (`actimeo=0`). SMB with NTLM for a workgroup local user (no Active Directory) |
| What was timed | From a write to the origin until it could be read on the cache |

| Write side → read side | p50 (ms) | Range (ms) | Read method | Clock |
|---|---|---|---|---|
| Origin NFS → cache NFS | 21.7 | 21.3 to 23.6 | Read starts right after the write | Same VM |
| S3 Access Points (UNIX root) → cache NFS | 12.5 | 8.7 to 24.4 | Reader waits first | Two VMs |
| Origin SMB → cache SMB | 48.9 | 38.9 to 49.7 | Read starts right after the write | Same VM |
| S3 Access Points (`WINDOWS` identity, NTFS) → cache SMB | 25 | 20 to 38 | Reader waits first and confirms the name with a directory listing | Two VMs |

The SMB values changed with the read method. When the reader kept opening a name that did not exist yet, p50 was 466 to 548 ms and the range was 29 to 1,026 ms. When it confirmed the name with `os.listdir()` before opening, p50 was 39 ms. That 39 ms and the p50 of 48.9 ms in the table above come from different measurement runs, not from a repeat under the same conditions. The extra spread of about one second is not a delay in how the cache shows the data. It comes from the reader's method. In the packets of 2026-12-19, this about one second appeared in client-side latency (see [Where the delay occurs](#where-the-delay-occurs)). The 2026-12-17 values alone cannot separate the cifs.ko client from the ONTAP CIFS server as the cause. The 2026-12-18 measurement confirmed that the client's revalidation interval explains it (see [How the SMB wait method changes the value](#how-the-smb-wait-method-changes-the-value)).

The two-VM values come from comparing NTP-synchronized clocks, so allow for an error of a few milliseconds. The source repository also holds a record between two FSx for ONTAP file systems (same-Region VPC peering, client in the same subnet). Its path and client conditions differ, so its values are not placed in these tables.

#### Write time of a write-back cache

Conditions (2026-12-18): same VM, NFSv3 (`actimeo=0`), new 64 B files, concurrency 1, n=30. The three write targets were measured alternately. The fsync column is from the first of two runs, and in the second run the fsync p50 of each of the three write targets differed from the first run by 0.1 ms or less. The column for the time until the write is readable on the origin comes from one run only. There were 0 timeouts.

| Write target | p50 until fsync returned (range, ms) | p50 from writing to the cache until readable on the origin (range, ms) |
|---|---|---|
| Write-back cache | 9.18 (9.01 to 10.16) | 59.21 (57.94 to 60.54) |
| Write-around cache | 4.56 (4.41 to 4.71) | 50.67 (49.49 to 52.15) |
| Directly to the origin | 4.34 (4.13 to 4.51) | Not applicable (does not go through the cache) |

The p50 from open to close was the same (about 28 ms) for the write-back cache and the write-around cache.

Under this condition (writing new 64 B files one at a time), write-back did not shorten write time. The time until fsync returned was longer than with write-around. I expected a write-back fsync not to wait for a round trip to the origin. It did wait. The reason fsync became longer was not confirmed. One possible explanation is that the round trip to obtain the write delegation from the origin shows up in fsync with write-back and in close with write-around, but packets were not captured, so this was not checked.

The first stat on the origin after waiting idle (n=2 for each wait) took 8 to 12 ms longer than the control (a file written directly to the origin) after 30 seconds and after 150 seconds, and was almost the same as the control after 360 seconds. With n=2 per wait, the cycle at which writes reach the origin could not be determined.

#### How the SMB wait method changes the value

Conditions (2026-12-18): cache SMB (NTFS, workgroup, `vers=3.0,cache=none`), same VM, n=30.

| Wait method | p50 (range, ms) |
|---|---|
| (a) Keep opening a name that does not exist | 498 (29 to 1,009) |
| (b) Confirm the name with `os.listdir()`, then open | 41 (25 to 56) |
| (c) Repeat `ls` in `smbclient` until the name exists | 37 (9.6 to 248) |

The cost of starting one `ls` was p50 58 ms (53 to 132) on a known file. Subtracting it makes the value negative, so the subtracted value is not used.

With method (a), changing the mount options gave the following.

| Mount option | p50 (range, ms) |
|---|---|
| Default | 532 (36 to 1,020) |
| `noserverino` | 518 (33 to 1,016) |
| `nosharesock` | 528 (35 to 1,028) |
| `actimeo=0,acdirmax=0` | 527 (38 to 1,034) |

The Default row is from a different run: the cache was unmounted and remounted with default options. It is separate from the 498 ms of method (a) above, and the two differ by about 33 ms.

As a control that bypasses the cache, writing with `smbclient put` and waiting on the origin SMB with method (a) gave p50 532 ms (17 to 998). Waiting on the cache with the same writer gave p50 483 ms (13 to 1,001). An origin where the writer and the waiter use the same mount gave p50 3.7 ms. The file the client created may have entered the client cache, but this was not confirmed. This row does not show whether the spread appears, so it is not used as a control.

For traffic, opening a name that does not exist for 10 seconds made about 1 million opens, and CREATE in `/proc/fs/cifs/Stats` rose by 10 (once per second). tcpdump over the same interval showed 31 lines. One open took about 9 µs, so it is not waiting for a server response.

The spread is explained by cifs.ko (the Linux SMB client) asking the server about a name that does not exist only once per second. The same spread appeared in the control that bypasses the cache, and disappeared when the wait method changed. The Origin and the Cache are both ONTAP CIFS servers, so this control, which changes only the wait method, cannot separate server-side latency from client-side latency. The separation in the packets of 2026-12-19 is in [Where the delay occurs](#where-the-delay-occurs). In upstream Linux v6.1, `cifs_d_revalidate` in `fs/cifs/dir.c` revalidates a name that does not exist (a negative dentry) at a fixed 1 second and does not consult `actimeo` (the source was read on 2026-12-18). The VM kernel is Debian 6.1.0-58, and its difference from this source was not checked. A p50 of about 500 ms is half of the 1-second cycle. Across the 30 trials, the wait rose by about 43 ms per trial and wrapped around near 1 second. The writer's cycle (about 3.04 seconds) leaves a remainder of about 0.04 seconds against the waiter's cycle (1 second), so the phase shifts a little each trial, which is consistent with this pattern. The writer's cycle was not changed to confirm this. When the wait used `listdir` or `smbclient`, the cache showed the write in tens of milliseconds.

#### Round-trip time

Conditions (2026-12-18): from the same VM to the FSx for ONTAP NFS LIF and the Google Cloud NetApp Volumes NAS LIF. The security group allowed ICMP from the VM's range.

| Measurement | FSx for ONTAP NFS LIF | Google Cloud NetApp Volumes NAS LIF |
|---|---|---|
| ICMP ping (100 packets, 0.2-second interval, 0% loss) | min 3.721, avg 3.950, max 5.780 ms (mdev 0.205) | No response (0 of 5 attempts). The reason was not confirmed |
| p50 of TCP 2049 connect and close (n=100, two runs) | 4.70 ms, 4.56 ms | 1.44 ms, 1.65 ms |

The name of the Google Cloud NetApp Volumes NAS LIF is `ilbnas`, which suggests an internal load balancer. The point accepting the TCP connection may be closer to the VM than the ONTAP node, in which case this value is not the round trip to the ONTAP node. ICMP does not get through, so the round trip to the ONTAP node was not measured directly and this was not confirmed.

The p50 of 21.7 ms for "origin NFS → cache NFS" in the 2026-12-17 measurement and the ping avg of 3.95 ms to FSx for ONTAP (2026-12-18) are from days when the ONTAP versions differed, so they are not compared. How many NFS round trips the 21.7 ms contains is unknown, because packets were not captured.

#### Durations of authenticated cluster peers and SVM peers

Conditions (2026-12-19, Japan time): FSx for ONTAP 9.19.1P4D3 and Google Cloud NetApp Volumes 9.19.1P5, AWS ap-northeast-1 and Google Cloud asia-northeast1, HA VPN (all four tunnels UP), `AllowedSvmMode` set to `ALL`, with `PassphraseSecretArn`. Once per path (the AWS API twice with the same procedure). `is-unauthenticated-access-permitted` stayed false on both the FSx for ONTAP side and the Google Cloud NetApp Volumes side. The passphrase is not a value AWS issues; a 24-character random value was stored in a Secrets Manager secret, and the same value was entered on the Google Cloud NetApp Volumes side.

| Path | From the AWS-side creation until the AWS API returned available | From the creation on the Google Cloud NetApp Volumes side until ONTAP showed Available / ok |
|---|---|---|
| AWS API (first run) | 4 minutes 22 seconds (checked at 10-second intervals) | About 8 seconds |
| Console | 9 minutes 37 seconds | About 12 seconds |
| AWS API (second run, same procedure) | 12 minutes 19 seconds | 10 to 12 seconds |
| CloudFormation | `AWS::FSx::ClusterPeer` reached CREATE_COMPLETE in 10 seconds (11 seconds for the whole stack). The AWS API became available at some point within about 5 minutes, and it was not checked in between | About 12 seconds after the Google Cloud NetApp Volumes side was re-created |

- On the Google Cloud NetApp Volumes side, `cluster peer create` through the CLI proxy ended with `Interrupted` in about 2 seconds (the same when the passphrase was piped twice to standard input). It could be created with a body that included `authentication.passphrase` in ONTAP REST, and `cluster peer show -instance` after creation showed Administrative `use-authentication`, Operational `ok`, and Encryption Protocol `tls-psk`.
- With CloudFormation, creating the Google Cloud NetApp Volumes side through REST about 2 seconds after the AWS-side creation started left both sides unavailable / authentication pending for more than 10 minutes. The reason was not confirmed (observed once). After the Google Cloud NetApp Volumes side was deleted and re-created, ONTAP showed Available / ok in about 12 seconds.
- Creating an `AWS::FSx::ClusterPeer` with the same `PeerAddresses` while one peer existed ended in CREATE_FAILED in 4 seconds. The existing peer was not affected.
- The secret had a policy that allowed `secretsmanager:GetSecretValue` to `fsx.amazonaws.com` with an `aws:SourceAccount` condition. The behavior without the policy was not tried.
- For the SVM peer (created from the FSx for ONTAP side), ONTAP showed peered about 6 seconds after `vserver peer accept` on the Google Cloud NetApp Volumes side. The AWS API returned PEERED about 13 minutes 40 seconds and about 10 minutes 54 seconds after the accept (checked at 10-second intervals, once each).
- What is shown: an authenticated cluster peer could be created through all three paths, and the state in the AWS API became available 2 minutes 28 seconds to 11 minutes 20 seconds after the Google Cloud NetApp Volumes side was created, after ONTAP already showed Available / ok. What is not shown: the cause of the lag, and the times in other Regions.

#### RPC breakdown of an NFS read

Conditions (2026-12-19): FSx for ONTAP 9.19.1P4D3 (origin) and Google Cloud NetApp Volumes 9.19.1P5 (cache), NFSv3 `actimeo=0`, 64 B new files, concurrency 1, n=30, 0 timeouts, from a Google Compute Engine e2-small. Writes went to the NFS LIF of the origin and reads to the NAS LIF of the cache. The time from request to response was measured with `tcpdump` and `tshark`.

| Item | Value |
|---|---|
| The whole round trip, reading the cache after the write finishes (no capture) | p50 19.88 ms (min 19.3, p95 20.69, max 22.06) |
| The same method while running `tcpdump` | p50 19.90 ms, p95 20.57 ms |
| RPCs of one cold read | 9 (GETATTR 5, ACCESS 2, LOOKUP 1, READ 1). The response times total p50 18.30 ms |
| LOOKUP (a name not on the cache) | p50 8.44 ms |
| READ (64 B) | p50 4.17 ms |
| GETATTR (one of the five is slow) | p50 0.19 ms, p95 4.63 ms (the slow one is about 4.7 ms) |
| ACCESS | p50 0.21 ms |
| Re-reading the same file right away (warm) | p50 2.09 ms. Only GETATTR as an RPC |

- The counters on the FSx for ONTAP origin side (REST) showed total_ops +110 (about 0.16 ms per operation) during the 30 cold reads on the cache. Ops of `nfs.*` was 0.
- Some statistics could not be obtained. `flexcache_per_volume` of FSx for ONTAP returned 404 in REST and `private/cli/statistics` returned 403. The Google Cloud NetApp Volumes REST proxy returned 400, and `statistics show` through the CLI proxy returned `unable to parse command`, so statistics on the cache side were not obtained.
- A response of about 4.7 ms is close to one to two round-trip times of ping from the VM to FSx for ONTAP (3.2 to 5.6 ms at the start of the 2026-12-19 measurement; the count was not recorded). The traffic from the cache to the origin is not visible from the VM, so this is an inference from matching numbers and is not confirmed.

#### Write time with Google Cloud NetApp Volumes as the origin

Conditions (2026-12-19): NFSv3 `actimeo=0`, 64 B, concurrency 1, n=30, 0 timeouts. The origin is a UNIX volume on Google Cloud NetApp Volumes (100 GB), and the cache is a FlexCache on FSx for ONTAP (100 GB). The VM is in the same Google Cloud Region as Google Cloud NetApp Volumes.

| Measurement | min (ms) | p50 (ms) | max (ms) |
|---|---|---|---|
| Write to the origin (Google Cloud NetApp Volumes), read on the cache (FSx for ONTAP) | 45.3 | 49.5 | 55.1 |
| Control: write to the origin (Google Cloud NetApp Volumes), read on the same origin | 1.7 | 2.1 | 2.6 |
| Write to the cache (FSx for ONTAP), read on the origin (Google Cloud NetApp Volumes) | 2.2 | 2.8 | 3.3 |

The 2.8 ms of the write to the cache is timed from after fsync returned, so it is not the time of the write itself, which includes the transfer from the cache to the origin. The control of 2.1 ms is a round trip to the ONTAP on the same side as the VM, and it is no basis for ranking the two directions against the control of 2026-12-17 (where the origin is beyond the VPN). The reason the values split into two groups (45 to 46 ms and 49 to 51 ms) was not confirmed. The creation constraints are in [Setup tips for FlexCache](#setup-tips-for-flexcache).

#### Detection time over SMB joined to Active Directory

Conditions (16:22 to 16:37 on 2026-12-19): n=30, 64 B, once per condition, 0 timeouts. The origin is an NTFS volume on FSx for ONTAP, and the cache is a FlexCache on Google Cloud NetApp Volumes; both joined AWS Managed Microsoft AD (domain `corp.gcnv-test.local`). They were mounted from cifs.ko on the VM (Debian 12, kernel 6.1.0-58) as a domain user with `vers=3.0,cache=none`. Security type was RawNTLMSSP for NTLMv2 and Kerberos for Kerberos, and Dialect was 0x300 for both. The writer writes 64 B to the mount of the origin at 3-second intervals. The waiting methods are (a) retrying open of a name that does not exist, (b) opening after the name is confirmed with `os.listdir()`, and (c) repeating `ls` of `smbclient`.

The p50 (ms) of the detection time on the cache is as follows.

| Waiting method | Workgroup (NTLM, local user) | AD-joined NTLMv2 | AD-joined Kerberos |
|---|---|---|---|
| (a) Retry open | 501.0 | 550.8 | 490.8 |
| (b) listdir | 42.2 | 39.9 | 38.0 |
| (c) smbclient | 41.0 | 46.0 | Not run |

- The direction of the difference was not consistent across conditions, so this measurement showed no consistent difference by authentication method. The same condition was not repeated, so the spread is unknown.
- `smbclient` creates a new TCP connection and SMB2 session on every call. On the cache side, the total server-side latency of one connection was p50 2.72 ms for the workgroup and p50 10.46 ms for AD-joined NTLMv2. The reason it increased was not confirmed.
- The differences in setup are that the SVM on the Google Cloud NetApp Volumes side needs a DNS configuration, and that the security group of the AD must allow the Google Cloud NetApp Volumes private services access range. The ports were confirmed only with 15 kinds allowed together, and the minimum required set was not confirmed.
- What is not shown: Kerberos on the origin side (FSx for ONTAP), Kerberos for `smbclient`, multiple domains and trusts, and large loads.

#### Where the delay occurs

Conditions (13:22:52 to 13:32 on 2026-12-19): n=30 per condition, one run. The origin is an NTFS volume on FSx for ONTAP (workgroup CIFS server), and the cache is a FlexCache on Google Cloud NetApp Volumes (security style ntfs, workgroup CIFS). From the VM, cifs.ko (`vers=3.0,cache=none`) was used, and the writer wrote 64 B at 3-second intervals. SMB2 was analyzed with `tcpdump` (`tcp port 445`) and `tshark`.

The delay was split in two. Server-side latency is the time, at the packet capture point on the VM, from sending an SMB2 request to receiving its response, excluding waiting inside the client. It includes the network round trip and the processing of the ONTAP CIFS server. Client-side latency is the waiting inside the client between receiving a response and sending the next request, incurred in cifs.ko, smbclient, and Python on the VM. This capture separates those two. It does not separate the network round trip from ONTAP processing inside server-side latency.

| Condition | Request | server-side latency p50 / p95 (ms) | client-side latency p50 / p95 (ms) | Count |
|---|---|---|---|---|
| Cache (a) | CREATE returned NOT_FOUND | 0.39 / 4.08 | 1003.4 / 1154.8 (all 88 over 100 ms) | 88 |
| Cache (a) | CREATE succeeded | 13.12 / 27.13 | 0.26 / 0.41 | 60 |
| Cache (b) | CREATE succeeded | 0.35 / 13.32 | 0.15 / 0.25 | 30,732 |
| Origin (a) | CREATE returned NOT_FOUND | 3.56 / 3.75 | 986.6 / 1181.8 (69 over 100 ms) | 81 |

- In (a) on the cache, the response to a CREATE for a name that was not found was short at p50 0.39 ms, and then about 1 second (p50 1,003 ms) passed before cifs.ko issued the next request. During that time no request was sent to the ONTAP CIFS server. The about one second appeared in client-side latency, not in server-side latency.
- Server-side latency of NOT_FOUND was shorter on the cache (p50 0.39 ms) than on the origin (p50 3.56 ms). The VM is in the same Google Cloud Region as the cache, and the origin is beyond the VPN, which matches the difference in round-trip time (the gap is about 3.2 ms). No measurement split server-side latency into the round trip and ONTAP processing, so the whole gap cannot be attributed to the round trip.
- Server-side latency of a successful CREATE on the cache (the first one after a write) was p50 13.12 ms. It is presumed to include the time the cache took to query the origin, but the traffic between the cache and the origin is not visible from the VM, so this is not confirmed.
- Whether the interval of about one second comes from `actimeo` was not confirmed, because `actimeo` was not changed in this capture (on 2026-12-18 it did not change with `actimeo=0` and others).

#### Reading many small files

> **Performance setting note**: On 2026-12-19, the cache was on a storage pool with an IOPS limit of 1,024 and a throughput limit of 64 MiB/s. In some cache conditions, RPCs ÷ total time was capped at 1,030 to 1,043 RPC/s, and files/s in those conditions cannot be read as the performance or limit of FlexCache itself. The values of the same procedure with the pool raised to 8,192 IOPS / 128 MiB/s are in the right-hand column.

Conditions (2026-12-19, once per condition): 10,000 random files of 4 KiB (100 directories × 100) were created on a UNIX volume of FSx for ONTAP 9.19.1P4D3 and read through NFSv3 from a FlexCache on Google Cloud NetApp Volumes 9.19.1P5. The client is an e2-small. Each file is read with open, read to EOF, and close (cat-equivalent). Cold is the first pass against a newly created FlexCache volume (100 GB) per condition, and warm is the second pass against the same cache. `drop_caches` was run before every pass. There were 0 bad files. `actimeo=0` is `vers=3,actimeo=0,nosharecache`, and the default is `vers=3,nosharecache`. Origin is the same operation run directly against FSx for ONTAP.

| Attribute cache | Concurrency | Where | files/s (pool 1,024 IOPS / 64 MiB/s) | files/s (pool 8,192 IOPS / 128 MiB/s) |
|---|---|---|---|---|
| `actimeo=0` | 1 | Cold cache | 55.0 | Not measured |
| `actimeo=0` | 8 | Cold cache | 102.9 (capped) | 292.5 |
| `actimeo=0` | 8 | Warm cache | 102.9 (capped) | 855.9 |
| `actimeo=0` | 8 | Origin | 196.6 | 167.9 |
| `actimeo=0` | 32 | Cold cache | 102.9 (capped) | 581.5 |
| `actimeo=0` | 32 | Warm cache | 102.9 (capped) | 855.0 |
| `actimeo=0` | 32 | Origin | 775.4 | 667.2 |
| Default | 1 | Cold cache | 53.7 | Not measured |
| Default | 1 | Warm cache | 345.3 (capped) | Not measured |
| Default | 8 | Cold cache | 323.6 | 291.2 |
| Default | 8 | Warm cache | 340.4 (capped) | 3,111.6 |
| Default | 32 | Cold cache | 328.6 | 579.9 |
| Default | 32 | Warm cache | 322.6 (capped) | 3,021.6 |
| Default | 32 | Origin | 2,027 | 2,108.2 |

- A cold cat at concurrency 1 took p50 18.0 to 18.4 ms per file regardless of the attribute cache setting. The RPCs were 10,000 each of LOOKUP and READ, and `actimeo=0` used about 3.3 times the RPCs of the default (100,000 against 30,206). The difference is almost all GETATTR.
- The cache with `actimeo=0` (concurrency 8 and 32, cold and warm) that was capped at 97 seconds in total at 1,024 IOPS shrank to 11.7 to 34.2 seconds at 8,192 IOPS. Only the value changed in the same procedure, so the cap comes from the pool setting.
- At 8,192 IOPS too, files/s of the cold cache from concurrency 8 to 32 roughly doubled and did not quadruple. The limit for cold reads looks like the round trip to the origin, not the attribute cache (inference, not confirmed).
- Raising the pool failed when 8,192 IOPS and 512 MiB/s were specified together (`resource pool is currently exhausted`) and succeeded when only IOPS was raised stepwise. The throughput stayed at 128 MiB/s and did not reach the planned 512 MiB/s.
- What is not shown: the absolute value of files/s on the cache, throughput, sizes other than 4 KiB, more than 10,000 files, and concurrency above 32. Why the warm `actimeo=0` cache gave about 855 files/s (about 8,560 RPC per second) at both concurrency 8 and 32, above the setting of 8,192, was not confirmed.

### Points to check by use case

This summarizes the points that the S3-Burst-on-ONTAP-Files verification record organizes by use case. The sources are public documents and a blog post from NetApp and Google Cloud, which the source record read in full on 2026-12-19. This repository did not re-read the sources.

| Use case | Points to check | How the measurement handles it |
|---|---|---|
| Many small files | Time per file, files per second, the number of metadata operations, and the difference between cache hits and misses | Measured with 10,000 files of 4 KiB ("Reading many small files" above) |
| Large files | Throughput, the size of the cache (10 to 15% of the origin according to the Google Cloud NetApp Volumes documentation), the limit per service level, and the VPN bandwidth on a miss | Not measured. Only the conditions |
| Reading right after a write | The time until it is readable after the write is committed on the origin, and whether write-back is used | 64 B measured over NFS and SMB. The NetApp documentation says write-back suits reading right after a write, but this was not confirmed when writing 64 B new files one at a time |
| Reading from a remote site | The distance between the cache and the client, and the delay of the first access (a miss) | Only one pair within one Region. A remote site was not measured |

The sources are the NetApp FlexCache [overview](https://docs.netapp.com/us-en/ontap/flexcache/index.html), a NetApp [blog post](https://www.netapp.com/blog/transform-eda-workflows-flexcache/) (a general statement from the vendor that metadata operations account for 60 to 80% of I/O in workloads with many small files, not a measurement of this configuration), the Google Cloud NetApp Volumes [planning page](https://docs.cloud.google.com/netapp/volumes/docs/configure-and-use/volumes/cache-ontap-volumes/plan-flexcache-volumes), and the NetApp write-back [use cases](https://docs.netapp.com/us-en/ontap/flexcache-writeback/flexcache-write-back-use-cases.html). The Google Cloud NetApp Volumes planning page says the size of the cache should be 10 to 15% of the origin, and describes the throughput limit as 64 KiB/s per GiB of capacity for Premium and 128 KiB/s per GiB for Extreme. The pool in this measurement is Flex, and the formula for the Flex limit was not confirmed.

### What FlexCache testing did not measure

None of the measurements of 2026-12-17, 2026-12-18, and 2026-12-19 covered the following items. The classification column states whether the reason is technical difficulty, time, or being out of scope.

| Item | Reason class | Note |
|---|---|---|
| Why the Google Cloud NetApp Volumes NAS LIF does not answer ICMP | Technically difficult | From the client VM, ICMP did not reach the Google Cloud NetApp Volumes NAS LIF (5 attempts, all lost). The reason was not confirmed. It reached the FSx for ONTAP NFS LIF once the security group allowed the VM's range |
| The content of the traffic between the cache and the origin, and statistics of the ONTAP on the Google Cloud NetApp Volumes cache side | Technically difficult | They are not visible from the VM. The Google Cloud NetApp Volumes REST returned 400 and the CLI proxy returned `unable to parse command` |
| Reads of large files, and throughput | Time | Only reads of small files (4 KiB) were measured |
| More than 10,000 files, sizes other than 4 KiB, and concurrency above 32 | Time | The small-file reads covered only 10,000 files of 4 KiB at concurrency 1, 8, and 32 |
| Pool throughput above 128 MiB/s | Technically difficult | Specifying 512 MiB/s failed with `resource pool is currently exhausted` |
| Which kinds of operations QoS counts (why about 8,560 RPC/s exceeded the setting of 8,192 IOPS) | Time | Not confirmed |
| Higher concurrency for the visibility of 64 B writes | Time | The 64 B measurements use concurrency 1 |
| Write-back with large files, repeated writes to the same file, concurrency, SMB, and reads of many small files | Time | Write-back was measured only for NFSv3 writes of new 64 B files, one at a time |
| The cycle at which write-back writes reach the origin | Time | The idle-wait measurement used n=2 for each wait |
| Whether the interval of about one second over SMB comes from `actimeo`, a check that changes the writer's cycle, and other mount options such as `closetimeo` | Time | `actimeo` was not changed in the 2026-12-19 capture. The phase explanation was not confirmed |
| Running `cluster peer modify -auth-status-admin use-authentication` | Out of scope | It requires placing the same passphrase on both sides |
| The behavior of the API and CloudFormation without the resource policy of the secret | Time | The secret at measurement time had the policy |
| The cause of the spread (4 to 12 minutes) until the AWS API shows available | Time | The update interval of the AWS API state was not confirmed in public documentation |
| The condition under which an SVM peer created from ONTAP appears in the AWS describe call | Time | The longest observation was about 5 minutes (`NONE`), and it did not appear in that time |
| Kerberos on the origin side (FSx for ONTAP), Kerberos for `smbclient`, the minimum set of ports needed to join AD, and why the total server-side latency of `smbclient` increased after joining AD | Time | Kerberos was measured on the cache only. The ports were confirmed only with 15 kinds allowed together |
| Multiple domains and trusts, and large loads over SMB joined to AD | Out of scope | One domain, 64 B measurements only |
| With Google Cloud NetApp Volumes as the origin: SMB, concurrency, sizes other than 64 B, and the time of the write to the cache itself (including the transfer to the origin) | Time | Only NFS with 64 B, timed from after the write completed |
| For the visibility of 64 B writes, NFS with the default `actimeo` | Out of scope | The mounts used `actimeo=0`. The small-file reads were measured with both `actimeo=0` and the default |
| FPolicy and auditing on the cache | Out of scope | The measurement covers the time until a write becomes visible |
| A remote site, other Regions, and other service levels | Out of scope | Only the ap-northeast-1 and asia-northeast1 pair |
| SnapMirror | Out of scope | The measurement covers FlexCache only |

## SnapMirror and Reverse Resync

### SnapMirror and Reverse Resync run record

A SnapMirror relationship between FSx for ONTAP and Google Cloud NetApp Volumes (ONTAP mode) was created once, and after a Break it was resynchronized in the reverse direction (2026-09-29 to 10-06, `ap-northeast-1` and Google Cloud, HA VPN). An operator on the Google Cloud side ran the Google Cloud NetApp Volumes operations. The author of this repository ran and checked the FSx for ONTAP side.

| Stage | Date (UTC) | Side that ran it | Recorded result |
|---|---|---|---|
| SVM peer | 2026-09-29 | Created on the Google Cloud NetApp Volumes side, accepted on FSx for ONTAP with `vserver peer accept` | `vserver peer show` reported `peered`, applications `snapmirror, flexcache` |
| SnapMirror create and initialize | 2026-09-29 | Google Cloud NetApp Volumes side (destination) | Relationship with an FSx for ONTAP volume as the source and a Google Cloud NetApp Volumes volume as the destination. FSx for ONTAP kept a source-side destination registration |
| Break and write | Before 2026-10-06 | Google Cloud NetApp Volumes side | The destination volume was made writable and files were placed on it (as reported by the Google Cloud operator) |
| Reverse Resync | 2026-10-06 05:51 | FSx for ONTAP side, `snapmirror resync -destination-path <FSx for ONTAP SVM>:<volume> -source-path <Google Cloud NetApp Volumes SVM>:<volume>` | About two minutes later, `snapmirror show -instance` reported Google Cloud NetApp Volumes as the source, FSx for ONTAP as the destination, type `XDP`, policy `MirrorAndVault`, `Snapmirrored`, `Idle`, `Healthy true`. The last transfer was `resync`, 227.3 KB in 11 seconds, with one successful resync |
| Later state | 2026-10-24, 11-29 | FSx for ONTAP side (read only) | `snapmirror show` (ONTAP 9.18.1P6) and the Amazon FSx `DescribeSnapmirrorRelationships` call showed the same relationship as `Snapmirrored`, healthy, last transfer successful |
| Teardown | 2026-12-07 | FSx for ONTAP side | The source-side destination registration was released and the SVM peer was deleted |

Three things were not checked in this record. Files written on the Google Cloud NetApp Volumes side were not read back and compared on FSx for ONTAP after the Reverse Resync. The transfer time and size are from one run with less than 1 MB of data. It used ONTAP operations between ONTAP-mode clusters, not Google Cloud NetApp Volumes external replication (Standard, Premium, and Extreme service levels). The condition to confirm the first item is that, after a Reverse Resync, the destination volume on FSx for ONTAP can be mounted read-only and the hashes of the files written on the Google Cloud NetApp Volumes side can be compared.

> **Status: procedure not established**
>
> The control-plane ownership for FSx for ONTAP to Google Cloud NetApp Volumes create/initialize, Google Cloud NetApp Volumes stop/break, and Google Cloud NetApp Volumes to FSx for ONTAP Reverse Resync has not been established as a public, executable contract. This document therefore does not publish an unverified `snapmirror resync` or equivalent command as an execution step.

### Direction-specific SnapMirror diagrams

- [SnapMirror: FSx for ONTAP to Google Cloud NetApp Volumes](../../_assets/images/gcp-fsx-ontap-snapmirror-fsx-to-gcnv-en.svg) ([dark theme](../../_assets/images/gcp-fsx-ontap-snapmirror-fsx-to-gcnv-en-dark.svg))
- [Reverse Resync: Google Cloud NetApp Volumes to FSx for ONTAP](../../_assets/images/gcp-fsx-ontap-reverse-resync-gcnv-to-fsx-en.svg) ([dark theme](../../_assets/images/gcp-fsx-ontap-reverse-resync-gcnv-to-fsx-en-dark.svg))

The arrows show the data or relationship direction. Before execution, map the source, destination, operator, and post-state to the private record and fresh provider reads.

Minimum state mapping to resolve:

| Phase | Source | Destination | Required check |
|---|---|---|---|
| initialized | `<source-system>:<source-volume>` | `<destination-system>:<destination-volume>` | source/destination, role, mirror state, relationship status, health |
| synchronized | same | same | Actual ONTAP output mapped to predicates such as `Snapmirrored` and `Idle` |
| broken | Google Cloud NetApp Volumes destination | Google Cloud NetApp Volumes destination | Post-break write-enabled/read-only and provider state |
| reverse resync | Google Cloud NetApp Volumes | FSx for ONTAP | Authoritative operation, direction, post-state, and content evidence |
| final | Recorded identities | Recorded identities | Relationship state and file content must pass separately |

Names such as `healthy`, `transfer-state`, and `mirrorState` may be used only after mapping them to actual provider response fields. Do not accept a healthy result from another relationship as evidence for the target.

## Mutation approval procedure

This section is executed only after a separate approval and a passing read-only state check. These mutations were not run, because the 2026-09-28 read-only check found the cluster peer `Unavailable`.

### Create and initialize a SnapMirror relationship

Prerequisites are source and destination cluster and SVM peering, a `DP` destination volume, source and destination paths that match the recorded values, an approved policy and schedule, an owner, a rollback, and a transfer window. NetApp's procedure also requires cluster and SVM peering before relationship creation and verification with `snapmirror show` ([Create an ONTAP SnapMirror replication relationship](https://docs.netapp.com/us-en/ontap/data-protection/create-replication-relationship-task.html)).

```text
# Run on the destination cluster. Use the recorded values.
snapmirror create \
  -source-path <source-svm>:<source-volume> \
  -destination-path <destination-svm>:<destination-volume> \
  -type XDP \
  -schedule <approved-schedule> \
  -policy <approved-policy>

snapmirror show -destination-path <destination-svm>:<destination-volume>

# Initialize only after the relationship and roles match the recorded values.
snapmirror initialize \
  -source-path <source-svm>:<source-volume> \
  -destination-path <destination-svm>:<destination-volume>
```

Map predicates such as `Snapmirrored`, `Idle`, and `Healthy true` to the actual output for the target relationship. STOP when the cluster peer is `Unavailable`, an identity differs, the destination is not `DP`, or an active transfer exists.

### Stop, resume, and reverse external replication

Google Cloud NetApp Volumes external replication uses SnapMirror and supports create, stop, resume, reverse, and delete. When the external ONTAP side manages the relationship, the actual state must be checked with ONTAP `snapmirror show` ([External replication overview](https://docs.cloud.google.com/netapp/volumes/docs/protect-data/replicate-ontap/overview), [Manage your external replications](https://docs.cloud.google.com/netapp/volumes/docs/protect-data/replicate-ontap/manage-external-replication)).

```bash
set -euo pipefail
export GCP_PROJECT_ID="<gcp-project-id>"
export GCP_REGION="<gcp-region>"
export GCNV_VOLUME="<gcnv-volume>"
export REPLICATION_NAME="<replication-name>"

gcloud config set project "$GCP_PROJECT_ID"
gcloud netapp volumes replications list \
  --volume="$GCNV_VOLUME" --location="$GCP_REGION"
```

When `hybridReplicationUserCommands` is returned, save the ONTAP commands in the private record and execute those commands exactly. Do not infer or rewrite the source, destination, SVM, cluster, or direction from placeholders.

- **Stop**: request stop on the Google Cloud side. For an external ONTAP destination, verify `Snapmirrored` / `Idle` with `snapmirror show`, then run the returned `snapmirror break` command.
- **Resume**: request resume on the Google Cloud side, then run the returned `snapmirror resync` command only when its direction matches the new recorded state.
- **Reverse**: stop the replication first and start reverse on the Google Cloud side. When ONTAP becomes the new destination, run only the returned `snapmirror resync`, schedule, and modify commands.
- **Delete**: require stopped state, no outdated SnapMirror connection, and separate approval for cluster-peer cleanup when this is the last replication.

Do not run any of these operations while the current cluster peer is `Unavailable`.

### Create a FlexCache relationship

The AWS FlexCache procedure orders intercluster LIF and network checks, cluster peering, SVM peering, cache-volume creation, and `volume flexcache show`. For remote networks, confirm the route and intercluster TCP 11104 / 11105 first ([Creating a FlexCache](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/create-flexcache.html)). The current NetApp procedure also uses cluster peering, SVM peering, `volume flexcache create`, and `volume flexcache show` ([Create ONTAP FlexCache volumes](https://docs.netapp.com/us-en/ontap/flexcache/create-volume-task.html)).

The command shapes below create a Cache on FSx for ONTAP (the origin is Google Cloud NetApp Volumes in ONTAP-mode, or FSx for ONTAP). For a Cache on Google Cloud NetApp Volumes, create the cache volume with `gcloud beta netapp volumes create` ([Google Cloud NetApp Volumes public interface](#google-cloud-netapp-volumes-public-interface)) and run only the `cluster peer create` and `vserver peer create` commands that `describe` returns, on the origin FSx for ONTAP. Do not run `volume flexcache create`.

```text
# Run only after cluster peer is Available and intercluster LIFs are reachable.
cluster peer create -address-family ipv4 -peer-addrs <origin-intercluster-lif-1>,<origin-intercluster-lif-2>

# Run on the cache SVM side with the flexcache application.
vserver peer create \
  -vserver <cache-svm> \
  -peer-vserver <origin-svm> \
  -peer-cluster <origin-cluster> \
  -applications flexcache

# Accept on the origin side only after the provider actor and selector are established.
vserver peer accept \
  -vserver <origin-svm> \
  -peer-vserver <cache-svm> \
  -local-name <cache-local-name>

# Create on the cache SVM. Write-back requires a separate decision.
volume flexcache create \
  -vserver <cache-svm> \
  -volume <cache-volume> \
  -auto-provision-as flexgroup \
  -size <cache-size> \
  -origin-vserver <origin-svm> \
  -origin-volume <origin-volume>

volume flexcache show
```

STOP until `cluster peer show` reports `Available`, the SVM peer is `peered`, the application is `flexcache`, origin and cache identities match the recorded values, security style is deliberate, and the inverse operation is recorded. The current cluster peer is `Unavailable`, so FlexCache creation remains Open.

### Rollback and destructive-operation boundary

Before deleting a relationship, confirm that no transfer is active, client access is stopped, the owner approved the operation, and the inverse operation and post-state are in the private record. The published Reverse Resync procedure orders common-snapshot checks, direction changes, update, quiesce, break, delete, release, and re-sync of the original relationship ([Reactivate the original ONTAP source volume](https://docs.netapp.com/us-en/ontap/data-protection/reactivate-original-source-volume-task.html)).

- Do not run `snapmirror break`, `snapmirror delete`, or `snapmirror release` during an active transfer.
- Do not delete shared VPNs, routes, security groups, SVMs, volumes, or cluster peers unless the run created them and ownership is proven.
- Read the final state from both AWS and ONTAP after every approved mutation.

## Handling the 48-file result

> **Status: open**
>
> The conversation contains an observation of 48 files, 48/48 SHA-256 matches, zero failures, zero missing files, and DP read-only behavior. A retained record containing its run ID, environment, date, fixture method, and original manifest is not available to this public document. The result is therefore not promoted to `verified` here.

The following fields are required before promotion:

- `sample_run_id`
- GCP client, region, protocol, and NFS source/export
- AWS file system, SVM, volume, and region
- measurement date
- total files = 48
- successful hashes = 48
- failed = 0
- missing = 0
- extra = 0
- DP/read-only result
- original manifest or reproducible fixture specification

## Cleanup boundary

This document does not execute deletion of peerings, replication relationships, volumes, SVMs, VPNs, Cloud Routers, VGWs, routes, or security rules. Cleanup requires:

1. A fresh read of owner and exact resource identity from the private record.
2. Leave shared and pre-existing resources in place.
3. Stop when active transfer, dependencies, or peer relationships remain.
4. Obtain separate confirmation immediately before each destructive operation.
5. Record the provider inverse operation and post-state.

## Related documents

- [GCP / FSx for ONTAP preflight and sample validation](gcp-to-fsx-ontap-preflight-and-sample-validation.md)
- [Choosing between EFS and FSx for ONTAP](comparison/efs-and-fsx-for-ontap-selection.md): connections to ONTAP in other clouds, in decision rule R3 and the connection scope table
- [Evidence policy](../evidence-policy.md)
- [Localization workflow](../../agent/localization.md)
- [Data protection](../domains/data-protection/)
- [FSx for ONTAP S3 Access Points constraints](../../ja/domains/data-utilization/notes/s3-access-point-constraints.md) (日本語)
- [Google Cloud: external replication overview](https://cloud.google.com/netapp/volumes/docs/protect-data/replicate-ontap/overview)
- [Google Cloud: ONTAP communication prerequisites](https://cloud.google.com/netapp/volumes/docs/migrate/ontap/prerequisites-ontap-netapp-volumes)
- [Google Cloud: Create a FlexCache volume](https://docs.cloud.google.com/netapp/volumes/docs/configure-and-use/volumes/cache-ontap-volumes/create-flexcache-volume)
- [Google Cloud: Manage FlexCache volumes](https://docs.cloud.google.com/netapp/volumes/docs/configure-and-use/volumes/cache-ontap-volumes/manage-flexcache-volume)
- [Google Cloud: Peer clusters and SVMs](https://docs.cloud.google.com/netapp/volumes/docs/ontap/peer-clusters-svms)
- [NetApp TR-4743: ONTAP FlexCache and FlexGroup technical reports](https://docs.netapp.com/us-en/ontap-technical-reports/nas-containers.html)
- [NetApp TR-4015: data protection and disaster recovery technical reports](https://docs.netapp.com/us-en/ontap-technical-reports/data-protection-disaster-recovery.html)
- [AWS Blog: scalable replication with FSx for ONTAP and SnapMirror](https://aws.amazon.com/blogs/storage/highly-scalable-solution-design-to-replicate-data-using-amazon-fsx-for-netapp-ontap-and-snapmirror/)

<!-- lang-switcher:start -->
🌐 [日本語](../../ja/reference/gcp-to-fsx-ontap-peering-and-replication-open-items.md) | [English](gcp-to-fsx-ontap-peering-and-replication-open-items.md) | [🏠 Repository home](../README.md)
<!-- lang-switcher:end -->
