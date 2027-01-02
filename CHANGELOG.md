# Changelog

Notable additions and corrections. Follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

Corrections matter as much as additions in a knowledge base: a reader who acted on an earlier
version needs to know what changed. **Record demotions of an `evidence` tier here explicitly.**

## [Unreleased]

### Fixed

- **The EMS routes note (Japanese only) now records which events real operations produced on 2027-01-02, and corrects the aggregate-full row.** Measured on a first-generation `SINGLE_AZ_1` file system (`ap-northeast-1`, ONTAP 9.19.1P4D3, each once): filling the aggregate to 99% produced `monitor.volume.nearlyFull` at 93%, `monitor.volume.full` at 96% and `wafl.vol.full`, and never `aggr.full`; `wafl.vol.autoSize.fail` came from reaching an autosize maximum, not from a shortage of aggregate space; `passwd.changed` came from resetting fsxadmin through the Amazon FSx API and not from SVM administrator password changes; `iscsi.loginFailure` came from an invalid target name while a wrong CHAP secret produced `iscsi.warning`. Export-policy denials, SMB logon failures (wrong password, disabled, expired, password change required) and four SnapMirror failure injections produced no EMS event, and `secd.nfsAuth.problem`, `secd.cifsAuth.problem` and `snapmirror.copy.FailedErr` did not fire. The previous table marked these rows as sent by `event generate` only.
- **The ARP poller gains a webhook cooldown, and its note (Japanese only) records the Multi-AZ run of 2027-01-02.** Measured on a dedicated first-generation `MULTI_AZ_1` file system (`ap-northeast-1`, ONTAP 9.19.1P4D3, each once): `poll` every 2 minutes across a throughput-capacity failover (one poll timed out 4 seconds after the management LIF moved, the next recovered; an event recorded during the swap was read 10 minutes later), a 10-minute pause with all six events notified once on resume, `auth_failed` with no lockout, three real ARP detections (11 to 13 minutes after encryption began), the Ops Agent's 20-minute triage window (20 links, 7 investigations, 3,065 agent-seconds), and capacity and quota events from real volumes. fsxadmin cannot create a read-only ONTAP role (three routes refused), and a REST delete of the attack snapshot fails with job error 1638483 before and after `clear-suspect`. `WEBHOOK_COOLDOWN_MINUTES`, `LOG_REFERENCE` and `FS_SG_ID` are new settings. The measured-events table in the EMS routes note marks volume full, nearly full, autosize done and quota events as confirmed.
- **The ARP poller writes each notified event to its own log group, and the poller note records what the Ops Agent did with several detections sent close together.** On 2027-01-02 (`ap-northeast-1`, first-generation `SINGLE_AZ_1`, ONTAP 9.19.1P4D3, placeholder events, one run) four detections posted within one second became one investigation and three links decided about 10 seconds later; the investigation took 3 min 5 s and `ConsumedInvestigationTime` showed 250 seconds (about $2.1 at $0.0083 per agent-second); a fifth detection 17 min 54 s later was linked to the already completed investigation, which resumed and finished in about a minute. The function now logs one reduced JSON line per event and its webhook text names the log group and incident ID; the linked investigation queried that log group by the incident ID. Not separated: whether the reference mattered, because the first investigation found the same log group without it. The unmeasured table drops the multi-detection row and adds three (unrelated detections, a second detection after 20 minutes, the value of the reference). No heading was renamed.
- **The ARP poller note (Japanese only) now answers its AWS Ops Agent price row from the public pricing page and adds the quota and triage rules.** Read on 2027-01-02: an investigation is billed at $0.0083 per agent-second of work (idle time is not billed), accounts new to the service get a 2-month free trial, paid Support plans get monthly credits (30% Business Support+, 75% Enterprise Support, 100% Unified Operations), an agent space runs 3 investigations at a time by default (adjustable), and a new incident is compared with investigations created in the last 20 minutes and linked, skipped or started. The note applies them to its own runs as a calculation (about $1.7 to $2.2 for 3 min 20 s to 4 min 28 s, not a billed amount) and records that CloudWatch `ConsumedInvestigationTime` showed 254 seconds in the hour of the real detection, without having matched it to one investigation. The unmeasured table replaces the price row with the billed amount and adds one row for several detections sent in a short time. No heading was renamed.
- **The workload entry map (JA and EN) now has a row that leads to the design map of the App-Modernization Spoke, and a reachability question supports it.** The row sits in the protocols and access routes table for a workload that keeps its data on FSx for ONTAP while the application runtime and protocol change: it reads the journey map's stage 2 section first and the design map next. `reachability-questions.json` adds `wl-modernize-app-read-by-path`, whose targets are the journey map in both languages. `cross-repo-index.md` registers the design map's "copies no figures" sentence for the entry map as well. No heading was renamed.
- **The ARP poller note (Japanese only) now records what the 2026-12-29 Multi-AZ failover run showed about reading the management endpoint.** A host in the preferred subnet called the management endpoint's DNS name as fsxadmin 35 times from 12:44 to 13:46 UTC (`MULTI_AZ_1`, throughput change 512 to 256 MBps, management LIF moved about 12:54 and back about 13:06): every read succeeded, none returned HTTP 401 or 403, events recorded on the node without the management LIF were readable, and only `event config modify` (twice, right after each move, recovered within about 2 minutes) and checks aimed at the stopped node failed with HTTP 500. The calls were the private CLI passthrough from an EC2 host, not the poller's `/api/support/ems/events` from a Lambda, and the ONTAP version was not recorded, so the unmeasured table keeps the Lambda case and adds two rows (events raised during a failover, events raised while the poller is stopped). No heading was renamed.
- **The glossary (Japanese) maps the access point policy to the bucket policy, and the permission-check decision tree names both.** A page could be read as saying an access point has no resource-based policy to narrow access with, and a list of unsupported bucket-setting read APIs could be read the same way. The glossary adds three rows: access point policy, bucket policy (not used for an access point), and the bucket-setting read APIs. The decision tree row for object storage policies now names the bucket policy of a standard bucket and the access point policy. No heading was renamed.
- **The modernization journey map (JA and EN) now links the design map of the App-Modernization Spoke.** The design map reads cost, performance, accessibility, data protection and data utilization per path (SMB, SMB and NFS, NFS, S3 Access Points, ONTAP REST API, containers, analytics and RAG) and copies no numbers. The journey map gets a row under stage 2 and a row in the stage 2 index. `cross-repo-index.md` registers the sentence "このページは数値を写しません。" as a `retraction` probe, and `cross-repo-probe-contract.txt` was regenerated. No heading was renamed.

- **`guard_unverified_claims.py` now reads "not run" and "treated as a hypothesis" wording as an unverified claim.** A new document in another repository said that server-side copy, an access point on a clone, and reading a SnapMirror destination were "Not run here", "未実行" and "treated as a hypothesis". All three had been measured in this repository and a sibling one, and one of them (copy from an access point to a bucket) returned 403 under all nine conditions on 2026-12-21. The guard did not stop the write because its marker list had no wording for "never run" or "hypothesis". The list now includes `未実行`, `実行していない` / `実行していません`, `仮説として` / `仮説のまま` / `仮説段階`, `not been run`, `not yet run`, `not run here` / `not run yet`, a `Not run` that opens a line or table cell, `has not been run`, `treated as a hypothesis`, `remains a hypothesis` and `is a hypothesis`. It does not stop: frontmatter lines (`evidence: hypothesis`), a line that lists the evidence tiers, `仮説検定`, `仮説を立てる`, the instruction "do not run …", the documents the guard already exempts, and terms no Spoke covers. Terms that appear in more than 40 Spoke files (FlexClone, SnapMirror, S3 Access Points) still name no topic and are not matched by this change.

- **The ONTAP release-feature table now records the SSL post-quantum row as confirmed on the management endpoint (once), and adds the status of the IPsec PPK row (Japanese only).** On 2026-12-31 (ap-northeast-1, first-generation Single-AZ, ONTAP 9.19.1P4D3, FIPS disabled) the REST endpoint negotiated `X25519MLKEM768` once; SSH offered no ML-KEM key exchange. The IPsec PPK row stays unconfirmed: the role catalog lists the IPsec policy commands, AWS's PSK page does not mention PPK, and the `-ppk-identity` parameter was not tried. Two rows in the not-measured table state what would settle the PPK and FIPS-mode questions. No heading was renamed.

- **The EMS reach note (Japanese only) and `examples/arp-ems-mail-notification/` now describe where Multi-AZ notifications reach.** A failover test on 2026-12-29 (`ap-northeast-1`, first-generation `MULTI_AZ_1`, 1024 GiB, ONTAP version not recorded, 33 checks about a minute apart) found that only the node holding the management LIF delivered over TCP, and only to its own subnet: the preferred subnet before the failover and after the failback, the standby subnet during it. The note had said only that notifications stopped during a failover. A new section gives the per-node matrix and the design that follows: a receiver in each subnet, and `mail_server` and `proxy_url` switched on each failover and failback (the change failed with `ring "Management" is offline` right after the move). The example adds `EnableStandbyHost` (a second host in the standby subnet), the Multi-AZ phases (`maz-check`, `maz-dual`, `gen-node`, `mail-node`, `wh-node`, `dest-check`, `ems-cleanup`), a Squid rule that admits `198.19.0.0/16`, and gzip for the script sent through SSM Run Command. The Squid rule was applied by hand on the measured hosts; the template change itself has not been deployed. `verified_on` on the note is 2026-12-29. No heading was renamed.
- **`make all` now runs `unverified-conditions`, the check that every unmeasured claim names the condition that would settle it.** The check was a step in `ci.yml` but not a prerequisite of `make all`, so a commit that passed the commit gate failed CI after the push. `test_ci_gate_parity.py` also compares the other direction now: a target `ci.yml` calls that `make all` does not reach fails the test, with one recorded exemption (`knowledge-quality-status-ci`, the CI variant of a gate `make all` runs). The test was run against the old Makefile and fails on exactly `unverified-conditions`.
- **Japanese notes write the storage class as S3 Standard instead of translating it.** AWS names the class "S3 Standard"; eleven notes and comparisons used a translated form. Text quoted from other repositories in the cross-repo index is unchanged.
- **The tiering and cost comparison (JA and EN) notes that the FSx for ONTAP capacity pool request prices equal S3 Standard GET and PUT prices, and adds a separate reference table for 10 TiB in an S3 general purpose bucket (not readable over SMB).** Tokyo, Price List API read 2026-12-28; derived values with 128 KiB and 1 MiB objects. The S3 Access Points request price is listed as not checked. No heading was renamed.

- **The iOS Files app note shows the 2026-12-27 iPhone screens as three masked figures (VPN off, stale Shared entries, "Socket is not connected"), Japanese and English.** Server names, VPN endpoint IDs, IP addresses and a personal tag name are masked. No heading was renamed.
- **The FSLogix CA note, the DFS-R note and the block-storage AZ note (Japanese only) take in the 2026-12-27 re-measurement of file-server behavior.** Each observation once unless stated. VHDX lock release after a host crash: 188.6, 191.4, 191.5 s (FSx for ONTAP) and 206.7, 205.6, 200.4 s (FSx for Windows), 3 runs each, so the 3 min 30 s guidance now rests on six measurements. A CA share cut for 60 s succeeded on both, and at 120 s FSx for Windows succeeded while FSx for ONTAP had one failed write and FSLogix reattached. DFS-R could not be added on FSx for Windows Single-AZ 1 (access denied, cause not separated) or Single-AZ 2, as on Multi-AZ. Denying cross-AZ traffic to the preferred subnet for 5 minutes with FIS caused no failover on either service. The firewall-based test did not separate server from client. `verified_on` is 2026-12-27 on the two client-access notes. No heading or title was renamed.

- **The iPhone Files app note and the DFS exit note (JA and EN) replace the "not measured" statements that the 2026-12-27 re-measurement settled.** One iPhone (iOS 27.2.1) and one Windows client, ap-northeast-1, each observation once. Deleting DFS before rewriting Group Policy left H: and J: unusable, and the logon script recorded error 67. Removing the NetBIOS alias, CNAME and SPN left open connections usable for 5 minutes, and writing the DFS paths back switched H: at `gpupdate` and J: at re-sign-in. Opening the DFS path raised the referral count by 4, opening the alias path did not, and after the folder was deleted failed requests were counted nowhere. With the SPN the Windows client used Kerberos, and without it NTLMv2. Every iPhone session observed was NTLMv2. With the VPN off, the Files app showed a share list for a non-existent name and for a documentation address, and "Content Unavailable" only on opening the share. Right after a VPN reconnect it showed "Content Unavailable" while ONTAP held two authenticated sessions, and force-quitting the app recovered it once. No cause is claimed. `verified_on` is 2026-12-27 on both notes, and the disconnect location (Browse, Shared, eject icon) is added. No heading was renamed.
- **The tiering local-cache note now records capacity pool reads measured on a dedicated file system, and the tiering use-case reference (JA and EN) gives S3 Access Points latency for capacity pool data instead of listing it as not measured.** On a new first-generation Single-AZ 128 MBps file system in Tokyo (2026-12-28, one measurement, deleted afterwards), the first reads after tiering already came from the capacity pool, with no SSD-tier overwrite, unlike the shared file system on 2026-12-26. `CapacityPoolReadBytes` matched the bytes read. NFS 4 KiB random reads averaged 39.4 ms and S3 Access Points 64 KiB range `GetObject` 114 ms (SSD control 0.81 ms median and 50 ms). NFS re-reads ten minutes later still came from the capacity pool; S3 Access Points re-reads did not, and where they were served from is listed as not measured. The 1,024 GiB overwrite was stopped at 100 GiB, and the full overwrite stays in the not-measured table.
- **The FSx for ONTAP and EFS tiering measurement notes no longer present the "images" operation on FSx for ONTAP (313.2 ms) as a cold read.** CloudWatch showed zero capacity pool read operations on the `All` and `never` volumes during that minute (2026-12-25 10:03 UTC), so it was served without capacity pool reads (from blocks left in the primary tier or file server memory); the other six operations had capacity pool reads. The EFS note drops the 9.0 to 10.3 s against 0.3 s comparison built on it. The FSx for ONTAP note now says the 2.4 to 4.8 ms re-reads do not distinguish SSD from file server memory, that blocks left in the primary tier after tiering are reused until overwritten (per NetApp technical material), and that a cache-eviction step is not proof of a cold read without nonzero `CapacityPoolReadOperations`.
- **The ONTAP release-feature table marks four rows "not supported (AWS documentation)" instead of "unconfirmed" (Japanese only).** They are SVM FlexCache on an SVM-DR origin, ARP/AI with synchronous SnapMirror, tamperproof snapshot locking with synchronous SnapMirror, and SVM-DR destination changes. SnapMirror active sync stays unconfirmed: the AWS pages do not name it, and NetApp's active sync page does not list FSx for ONTAP. A read-only check (ONTAP 9.19.1P4D3, 2026-12-27) found a `Sync` policy that `fsxadmin` may use, which differs from AWS.

- **Tiering charts name what a high or low value measures.** Chart titles now say "IOPS", "monthly cost" or "throughput" as the subject, series use the measurement letters (C, D, E) in place of dates, and the Japanese text says キューの深さ instead of キュー深度. Plotted values are unchanged. Also added: diagram `ios-dfs-exit` and two masked iPhone Files app screenshot figures used by the blog series.
- **Japanese tiering text now says コールドデータ and ホットデータ instead of wording built on 冷えた (cooled) and 触れる (touched).** The Japanese AWS User Guide for FSx for ONTAP and NetApp's FabricPool pages use コールドデータ, ホットデータ, コールドブロック and 冷却期間, and the Hub's glossary already defined コールドデータ. About 20 notes, the comparison pages, the chart captions and the `fsx-tiering-per-volume` diagram were reworded, section anchors that carried the old wording changed (`#コールドデータの割合による月額の動き`), a glossary row for ホットデータ was added, and `make audit` now rejects the old 冷えた-plus-noun wording. Cache temperature is written コールド and ウォーム the same way.
- **`examples/vdi-fslogix/` no longer says the rebuild under a new `PREFIX` and `teardown.sh` were not run.** They ran on 2026-12-14: `deploy.sh` about 74 minutes, `post-deploy.sh` about 5 minutes, `teardown.sh` about 36 minutes with exit code 0. The README and the build guide had copied a status line written before that run. The build guide also no longer says CloudFormation's final backups were unconfirmed; it created them (7 on the rebuild's teardown), and `teardown.sh` deletes them.
- **The validators no longer skip every file when the repository, or `TMPDIR`, sits under a `.kiro` directory.** `iter_markdown`, the audit's `iter_files` and the heading-style walker matched excluded directory names against absolute paths, so a root under `~/.kiro/` produced an empty scan that looked like a pass. They now match below the root. Copies of these files in other repositories still carry the old check.
- **The transitive `dompurify` dependency of the diagram renderer is 3.5.2** (was 3.4.18, affected by GHSA-hrxw-jjj6-2g2j). Only the lockfile entry changed.
- **The file-storage comparison no longer says that mounting Amazon S3 Files from on-premises is unconfirmed.** The "use from on-premises" cell and the sources table now state what the S3 Files networking page says, read on 2026-12-22: AWS compute outside a VPC in the same Region can connect through S3 Files Endpoints on port 443, and on-premises and other-Region clients are not supported. The 2026-10-16 statement (no mention found in the overview, prerequisites, mounting, cross-account, quotas, performance, metering, pricing and troubleshooting pages) stays as dated history in one clause. The tier stays `documented`; the connection from outside a VPC was not tried here. No heading was renamed and no cross-repo probe string is touched. There is no English twin of the comparison page.
- **The console SnapMirror note no longer says an SVM peer must be created from both sides, and its title now says what stays true.** A check on 2026-12-21 (`ap-northeast-1`, first-generation `SINGLE_AZ_1`, one file system, two of its SVMs, no cluster peer, called through the Amazon FSx API, not the console) created the SVM peer from one side four times. It reached `PEERED` in 21, 8, 16 and 17 seconds, and the other side's SVM peer appeared by itself, with no acceptance, after 114 s, 208 s and between 5 min 39 s and 6 min 34 s. Until it appeared, creating a SnapMirror relationship was refused with `BadRequest` (no valid SVM peer from the destination SVM); creating the peer from the destination side too gave no duplicate error, and the relationship could be created about 41 s after the first call. Deleting one side removed it in about 12 s while the other stayed `PEERED` for over 4 minutes. `PeerSvmAlias` on an SVM peer inside one file system failed (ONTAP error 9896045). `console-snapmirror-needs-the-svm-peer-on-the-destination-side.md` keeps the 2026-11-22 observation as such and adds a section with the conditions, the numbers and the list of what was not tested: the console pickers and "Replicate volume", pairs of file systems with a cluster peer, a cluster peer that restricts the allowed SVMs, and the ONTAP version. The title changed from "…SVM ピアを宛先側から作らないと関係を作れない" to "…宛先側に SVM ピアがないと関係を作れない"; the file name is unchanged, and the section "SVM ピアの作成と、宛先側から作る必要" became "SVM ピアの作成と、宛先側の SVM ピアの必要" (no link or external anchor contract entry pointed at it). The tier stays `verified`; `verified_on` stays 2026-11-22 because the 2026-12-21 check covers only the SVM peer question, and `region` and `deployment_type` now list both environments. Link texts that quoted the old title, the data-protection hub row, the recent-updates row and the API-operations comparison row were updated. Not changed: the figure `fsx-console-snapmirror-planes` still reads "SVM ピア（両側に作る）" because regenerating it needs the icon packages, which are not available here (the note says so under the figure); the two cross-cloud FlexCache figures, which describe a different pair; and a sentence in another repository's portal design page that cites the earlier observation.
- **The tiering measurement in `ebs-multi-az-volumes-and-fsx-multi-az.md` no longer says the usage was read "right after the write".** The published article said about 60 seconds after the write and after a read-back, the note said right after, and the raw log was not found, so the time of the first read is not known. The sentence now states only what the record supports: the usage read after the write was 0.94 GB for the NFS volume and 1.07 GB for the LUN volume (1 GiB is about 1.074 GB), later both showed the full 1 GiB, and the time of the first read was not recorded. A line in the measurement-scope list says the same. The tier (`verified`), the date (2026-12-04), the Region and the policy (`ALL`) are unchanged. No heading was renamed.
- **Pages and figures now write the full name Google Cloud NetApp Volumes instead of the abbreviation "GCNV", which Google Cloud does not use.** Three section headings were renamed with it: the public-interface, write-back and Origin-write-time sections of `gcp-to-fsx-ontap-peering-and-replication-open-items.md` (JA and EN), and the in-repository links to them follow. The seven figures that carried the abbreviation in their labels were regenerated (JA and EN, light and dark). No claim, number, date, or evidence tier changed. Kept as written: the probe strings in `cross-repo-index.md` and the probe contract, which must match the cited files in other repositories byte for byte; one quoted sentence from `S3-Burst-on-ONTAP-Files`; one quoted error message; code identifiers; file names and URLs; and the tooling that generates the unpublished slide deck. The document paths cited from other repositories are unchanged, and none of the renamed headings is in the external anchor contract.
- **The Google Cloud NetApp Volumes peering open-items reference (JA and EN) defines server-side and client-side latency precisely and states the AWS API lag from its start point; the figure `ai-hpc-cross-cloud-mobility` draws each ONTAP system as cloud, cluster, SVM and volume.** Server-side latency is the time from sending a request to receiving its response, excluding waiting inside the client, so it includes the network round trip; the earlier wording "latency on the ONTAP CIFS server side" excluded it. The AWS API became available 2 min 28 s to 11 min 20 s after the Google Cloud NetApp Volumes side was created (4 min 22 s to 12 min 19 s after the AWS side was created), not "3 to 12 minutes after ONTAP", and the SVM peer became PEERED 1 min 24 s to 4 min 24 s after the accept. The figure's FlexCache lines now run between the Origin and Cache volumes in each direction, and its arrow labels and note say the same thing (three days, once each; once over NFS). The figure files (JA and EN, light and dark, SVG, PNG and draw.io) changed, so a post that pins their URLs must re-pin them.
- **`guard_irreversible_ops.py` treats a REST verb followed by a path without the `/api` prefix as mutating.** A helper script that takes the path as `/storage/...` (`ontap.py PATCH /storage/volumes/<uuid>/snapshots/<name>` with an expiry) was allowed, because the previous fix matched only `/api/...`. The verb is matched in upper case only, so prose such as "put /tmp/x" is not affected. The enable-only ask route accepts the same path form. The self-test gains a block, an ask and an allow case for it; the block case was allowed by the previous version.
- **`guard_irreversible_ops.py` asks, instead of blocking, when a command only enables snapshot locking on one existing volume.** The volume flag locks no snapshot; what cannot be undone is a locked snapshot (an expiry, or a snapshot policy with a retention period), and those stay blocked. The route admits one command with no chaining or substitution, no immutability term other than the flag, `volume modify` or a REST PATCH on one volume, and the value `true`. Disabling the flag, creating a volume with it, and enabling it together with an expiry stay blocked; the self-test gains those block cases and three ask cases. The same change closes a gap: a helper script that takes the REST verb as an argument (`ontap.py PATCH /api/...`) was not treated as mutating, so a snapshot expiry set through it passed every block pattern. It is now blocked.
- **The sovereignty note no longer says the same-Region SnapMirror recovery measurement (M5) has no published numbers.** The sibling's recovery measurement results now publish SnapMirror initialize and update values between two file systems in one Region and treat every row as a hypothesis, because the destination's transfer performance and load were not controlled. The JA and EN notes say that and do not compare those values with SnapMirror inside one file system. The list of what was not measured (Tokyo to Osaka and other cross-Region moves) is unchanged. The citation index probe moves from the sentence that said M5 and M6 had no numbers to the sentence that states the hypothesis scope, and the published probe contract is edited to match.
- **The cyber-resilience capability map (JA and EN) points to the sibling's forensics guide and forensics measurement results.** The pages are linked, not transcribed. The index gains four rows and the published probe contract two lines. Both probes name a section heading, because the pages' claims were not readable here, so a rewrite of the section body would not fire them.

- **The Tokenomics Foundation launch announcement moved** from `linuxfoundation.org/news/...` (now HTTP 404) to `linuxfoundation.org/press/...`. Both citing files point at the new address. The tracked row keeps its `last_checked` date, because only the address was confirmed, not the content its scope names.
- **The `protocol`, `size-boundary` and `aws-service` routes of `guard_unverified_claims` now also fire in a Spoke.** The route was skipped whenever the written-to repository lacked the locator page, which is every Spoke, so the guard stopped nothing where the claims were being written. `Route.in_spokes` opts a route in; it then checks the page in the guard's own copy of the Hub, and the block message gives the Hub URL and says a Spoke pins that link to a commit SHA. The `performance` route stays Hub-only, since it would change what Spokes may say about performance. A link or URL containing `verification-evidence-locator` clears the block, as before.
- **`guard_unverified_claims` now routes "unverified" claims about SMB, NTFS, `WINDOWS`, `mixed` security style, the 5 GiB and 50 GiB upload boundaries, multipart, Lambda, Athena, Glue, EMR, Bedrock and Transfer Family to a new locator page, [verification-evidence-locator](docs/ja/reference/verification-evidence-locator.md).** These words appear in too many Spoke files for the term search, so a Spoke's recorded results on them were never surfaced and a paragraph could say "not confirmed" over measured work. The routes fire only on a line that carries an unverified marker, and the paragraph clears them by linking the page, naming a Spoke, or `spoke-checked: protocol | size-boundary | aws-service`. The self-test covers both directions. The product-shaped-term rule is unchanged.

- **`retraction` names the verdict, not the cause, and the failure message offered "moved or
  retracted" as though those were the only two.** Four things produce the same vanished probe:
  withdrawn, moved, reworded, or — where the probe carries an absence ("not in the specification
  table", "not stated in public documentation") — **the absence stopped being true, which is the
  cited side learning something rather than retracting anything.** The message now names all four and
  says an edit is needed here either way. The `reread` case says plainly that an added measurement
  rewrote a range and the finding may still stand.
  - **The role vocabulary stays at two values deliberately.** A third would arrive at the published
    contract's readers as unrecognized, and a sibling repository has already wired a gate that fails
    on an unknown role — correctly. **The distinction belongs in the message, not in the interface.**
  - Reported by that sibling, from the concrete case: the day it establishes why SMB Multichannel
    stops at four channels, `そうなったのかは**確認していない**` disappears and this gate fails
    **labelled as a withdrawal, on progress.**
  - **Only the message changed.** No verdict changed, and the contract payload is byte-identical —
    the regenerated file differs in its comment header alone.
- **The writing-style detector (D25) now also flags the compounds that name the private record: `private ledger`, `private run ledger`, `run ledger` and `Environment ledger`.**
  Why: about 130 uses of those compounds reached six public GCP pages without a single warning, because D25 matched only `evidence ledger` and `証拠台帳`. The pages were fixed in the previous change; this one closes the gap so the wording cannot return unseen. Level stays `warning`, so no gate changes.
  - Matched in English and in Japanese prose (the Japanese pattern carries no word boundary, since Japanese characters count as word characters and a compound written right after a kana has none). Case is ignored.
  - Not matched, on purpose: a bare `ledger`, the ordinary Japanese word 台帳 for a register, and a sibling repository's document title (`delegation ledger`, `delegation-ledger.md`). Code spans, URLs and the tier-contract files stay excluded as before.
  - Measured on this repository: D25 findings were 1 before and 1 after, once the retired heading names quoted in the previous changelog entry were put in code spans. No reader-facing page gained a finding.
  - Six new unit tests. Run against the unchanged detector, 11 of their cases fail, so they do exercise the new patterns; the cases for ordinary uses stay silent on both versions. `docs/agent/writing-quality.md` lists the new forms in the D25 row and says what is left out.
  - **Sibling copies are older than this file.** All eleven sibling repositories carry one identical copy of `ai_style_rules.py` (1516 lines; this repository's file was 1570 before this change). That copy has rules D1 to D24 and no D25 at all, so a sibling's own audit cannot see any of this wording until its copy is replaced.
- **The word "ledger" (JA: 台帳) is no longer used as a label for the private record in reader-facing pages.**
  The word names a mechanism of this repository's maintenance process. It exists in neither AWS nor NetApp documentation, so a reader cannot look it up. Evidence tier: unchanged in every page (`documented` stays `documented`); only the wording changes.
  - `gcp-to-fsx-ontap-preflight-and-sample-validation.md`, `gcp-to-fsx-ontap-peering-and-replication-open-items.md` and `flexcache-cli-nfs-simplified.md` (JA and EN, 6 pages, about 130 places): "private (run) ledger" is now "private record" (JA 非公開の記録), and what a real value is compared with is "the recorded values" (JA 記録した値). A sentence that called a table a ledger now names the table.
  - **Headings changed** in the preflight page, JA and EN: `前提条件と台帳` is `前提条件と記録する値` ("Prerequisites and recorded values"), `Environment ledger` is `環境の値の記録` ("Recorded environment values"). Neither anchor had an inbound link in this repository or in the committed text of the eleven sibling repositories' main branches (checked 2026-11-03).
  - `cross-repo-index.md`: four explanations that said "台帳" for a sibling's document now say "the sibling's delegation record" and give its file name. The probe contract file is regenerated and unchanged.
  - `knowledge-quality-status.md` is regenerated from `tools/project_public_aggregate.py`, whose two sentences now say "private issue record" instead of "private Issue Ledger". The page's `generated_at` moves with it.
  - `accuracy-report.md` ("limits ledger", "source ledger" are now "limits table", "source table") and `CONTRIBUTING.md` (one phrase).
  - `scripts/build_gcp_peering_slides.py`: the same words in 15 slide strings (the deck is written to `.private/` and is handed to the GCP-side contact, so the pages and the deck should use one vocabulary). Rebuilt twice into temporary files, before and after: 25 slides and 220 text frames both times, 14 frames with changed text, and the longest line grew in 6 of them, by 1 to 3 characters. **Not checked: how the Japanese looks.** The LibreOffice on the maintainer's machine drops Japanese glyphs, so overflow of a text box is unverified until the deck is opened in PowerPoint. The existing deck was not overwritten.
  - Left as they were, on purpose. The ordinary Japanese word 台帳 for a register of accounts or configured items (ten places in four SMB-identity and assessment pages). Sibling repositories' document and file names, which are cited as names: `delegation-ledger.md`, `scope-ledger.md`, `evidence-ledger.json`, and the link text that repeats them. Code identifiers and data values: `issue_ledger.py`, `--allow-missing-ledger`, the category value `ledger-completeness`. The tier-contract wording in `AGENTS.md`, `docs/agent/` and the tools.
  - Not changed: `run` in "run ID", `sample_run_id` and "authoring run" is a field name or a process term here. The D25 detector still matches only the compound forms, so this wording would not have been caught; extending it is a separate change.
- **The FlexCache write-failure note (`flexcache-origin-permissions-and-peering-constraints.md`) is demoted from `verified` to `documented`, and the three observations in it are labelled `field-observation` with the date the records support.**
  Evidence tier change: note-level `verified` (2026-11-02, ap-northeast-1) to `documented`; `verified_on` and `region` removed. No retained record dated 2026-11-02 was found for the claims the note made, and no output of the permission change it described.
  - Central claim (an export-policy and the file's own UNIX permissions are separate layers, so a permissive export-policy does not let a non-owner write): now `documented`, from NetApp's page on file-based restrictions, which states that ONTAP evaluates export/share, Storage-Level Access Guard and file-level security and that the effective permission is the result of all three. The sentence that narrated what was found on a real volume now reads as an example. The Hub holds no run record of it.
  - Unauthenticated peer cannot be reverted (`-is-unauthenticated-access-permitted false` refused while an unauthenticated peer exists): `field-observation`, observed once on 2026-10-29 (ONTAP 9.18.1P6, FSx for ONTAP), error text recorded as gist, not verbatim. The `documented` statement beside it is unchanged and matches.
  - Argument spelling: the section "引数のバージョン差" claimed a version difference. Nothing retained supports one. NetApp's reference gives `cluster peer delete` the argument `-cluster` and `vserver peer permission create` the argument `-peer-cluster`, so the section is renamed to "ピアのクラスタ名を取る引数の綴りの、コマンド間の差" (the spelling differs by command). The observation that `cluster peer delete -peer-cluster` failed is `field-observation` (2026-10-29). **Heading changed**: the old anchor had no inbound link in this repository.
  - IPspace: the section claimed that only `Default` exists and that every SVM and intercluster LIF belongs to it, from `network ipspace show` on 2026-11-02. No output of that command is retained, and no AWS or NetApp page was found that states it. The section now claims only what the records show (a `cluster peer create ... -ipspace Default` that succeeded on 2026-10-29), names the two things it did not check, and points to `network interface show -by-ipspace`. An earlier draft of that pointer used `-role`, which NetApp's reference marks deprecated. **Heading changed**: the old anchor had no inbound link.
  - `netapp-primary-sources-map.md` (JA and EN): two sentences called the note "confirmed on real hardware". They now describe it as a triage from primary sources plus cases observed once.
  - Not changed: `flexcache-cli-nfs-simplified.md` is introduced in the same sentences as another repository-confirmed source. Its tier was not re-examined here.
- **The GCP procedure pages no longer call the Google Cloud NetApp Volumes cache-creation interface undetermined: it is recorded from Google Cloud NetApp Volumes' public documents, and what stays open is the real-environment evidence.**
  Evidence tier: unchanged (`documented`). Nothing here is promoted to a run result. The Hub still holds no run record of a Google Cloud NetApp Volumes cache being created.
  - What Google Cloud NetApp Volumes documents, read on 2026-11-03. A Cache on Google Cloud NetApp Volumes is created with `gcloud beta netapp volumes create` and `--cache-parameters` (origin cluster, SVM, volume, intercluster LIF IPs). `gcloud beta netapp volumes describe` returns `cacheParameters.cacheState`: for `PENDING_CLUSTER_PEERING` and `PENDING_SVM_PEERING` it returns the `cluster peer create` and `vserver peer create` commands to run on the origin, and `PEERED` marks the cache as created. Peering times out after one hour. A cache is deleted like any other volume, after disabling write-back if it is enabled. For an ONTAP-mode origin, the peering follows Google Cloud NetApp Volumes' ONTAP-mode procedure and `volume flexcache create` runs on the destination cluster. The origin needs access-time updates disabled, and a cache does not support NFSv4.2.
  - `gcp-to-fsx-ontap-peering-and-replication-open-items.md` (JA and EN): the two FlexCache rows of the topology table no longer say "provider interface unresolved"; the FlexCache status callout separates "interface documented" from "no run record"; a new section "Google Cloud NetApp Volumes の公開インターフェース" / "Google Cloud NetApp Volumes public interface" lists the documented create, check and delete operations per direction with Google Cloud NetApp Volumes' stated conditions and the one-hour timeout; the relationship-creation section says which direction its ONTAP command shapes apply to (a Cache on FSx for ONTAP) and that a Cache on Google Cloud NetApp Volumes is created with `gcloud` and only the returned peering commands run on the origin. **New anchor**: `#gcnv-の公開インターフェース` (JA) and `#gcnv-public-interface` (EN).
  - `gcp-to-fsx-ontap-preflight-and-sample-validation.md` (JA and EN): the FlexCache creation step now documents the inverse for a Google Cloud NetApp Volumes cache and replaces "GCNV cache create interface unknown" in the stop conditions with "Google Cloud NetApp Volumes FlexCache not enabled in the target project", since the release notes call it allow-listed GA; the peering step points at the documented generated commands for a Cache on Google Cloud NetApp Volumes. The source lists gain Google Cloud NetApp Volumes' create, manage and peering pages.
  - Still open, and stated as open: whether the syntax Google Cloud NetApp Volumes returns is accepted by the ONTAP version of FSx for ONTAP, the cache owner and resource identities, the read/write mode, and the post-create state in a real environment.
  - Not changed: the "Open: creation interface / post-state" label on the four direction figures, which says the creation and post-state are not confirmed in practice and remains true; the replication-side items (hybrid peering, SnapMirror, Reverse Resync), whose interfaces were not re-read here; and the 48-file result.
- **FlexCache between FSx for ONTAP and another cloud's ONTAP service is no longer written as "unverified" and "not measured in a Spoke"; the vendors' own documents are read and the four directions are separated.**
  Evidence tier change: the statements move from unverified to `documented` for four configurations (Origin → Cache: FSx for ONTAP → Google Cloud NetApp Volumes, Google Cloud NetApp Volumes → FSx for ONTAP, FSx for ONTAP → ANF, ANF → FSx for ONTAP). None is `verified`. The Hub still holds no test record of any of them in a publishable form, and neither does a Spoke; the text now says exactly that instead of "unverified".
  - What the documents say, read on 2026-11-03. AWS lists three FlexCache configurations (on-premises ONTAP → FSx for ONTAP, the reverse, FSx for ONTAP → FSx for ONTAP) and none involves another cloud. Google Cloud NetApp Volumes: an Origin may be a FlexVol or FlexGroup on an ONTAP cluster, but only Flex Unified ONTAP-mode volumes (GA 2026-04-17) can be an Origin; every other Google Cloud NetApp Volumes volume is a Cache only. ANF: the configuration page lists on-premises ONTAP, Cloud Volumes ONTAP and Amazon FSx for NetApp as Cache origins (a sentence added on 2025-11-06 and still present), Cache volumes went GA in 2026-05, the origin cluster must run ONTAP 9.15.1 or later, and only the REST API is supported. No page read says an ANF volume can or cannot be an Origin, so that row reads "no statement", not "unsupported".
  - Where the old wording came from. `cross-cloud-analytics-without-extra-copies.md`, `where-genomics-pipeline-data-lives.md`, `ai-workload-data-layer.md`, the data-utilization README, `industry-resource-map.md` and two figure notes said "unverified", and the decision tree gave "no Spoke measurement and no one-sided environment available" as the reason. The "no one-sided environment available" half was never established by anything in this repository, so it is dropped. Each place now says the vendors' documents describe it, direction by direction, and no publishable test record exists.
  - `cross-cloud-analytics-without-extra-copies.md`: the section "引ける範囲と未確認の範囲" is renamed "構成ごとの確認状況" and gains a four-row direction table; a new section lists every page read with its date. **Anchor changed**: `#引ける範囲と未確認の範囲` is now `#構成ごとの確認状況`. Nothing in this repository linked to the old fragment, and a search of 13 sibling checkouts (committed content; only S3-Burst and the lakehouse repository were refreshed first) found no mention of the note.
  - Figures `ai-hpc-cross-cloud-mobility` and `genomics-hpc-data-layers` (JA and EN, light and dark) are regenerated. Their bottom frame and notes no longer say "unverified"; they still draw no line to the other cloud, because a line would assert a working configuration.
  - `file-protocol-resource-map.md`: the exclusion row for the Azure NetApp Files cache pages said no claim here rested on them. A claim now does, in the cross-cloud note, which lists those pages with their read date; the row says so. The 119 and 19 counts are unchanged.
  - `cross-repo-index.md`: two rows on the Spoke's verification-status table (the "Cache possible?" rows of 2026-09-20), and the published probe contract regenerated.
  - Not changed: the claim that a FlexCache volume cannot take an S3 Access Point. The Spoke measured the refusal on ONTAP 9.18.1 in two Regions and the Hub notes already said so. The GCP procedure pages still list "provider interface undetermined" for cache creation; Google Cloud NetApp Volumes now publishes that interface, and those pages are not edited here.
- **The write guard no longer reads the word "measured" as a missing measurement.** The pattern that marks a performance claim as "not measured" matched "measured" with or without "un", so a line that reported a result beside an unrelated "unverified" sentence was flagged. Only "unmeasured", "not measured" and the Japanese 未測定 forms count now. Two self-test cases cover the English and the Japanese wording, and the English one fails on the old pattern. The guard's findings over this repository's existing documents did not change with this fix, since none of them depended on the positive word.
- **Eight rows and bullets that quote a sibling repository's own "untried" or "unconfirmed" statement now link that statement where it is quoted.**
  The write guard added with the Spoke search flagged them, because each names the source ("the cited source", "the primary source") without linking it in that row or bullet. No claim changes.
  - The SMB Multichannel channel-count rows in `a-single-connection-measures-the-client.md` (JA and EN), `file-storage-options.md`, `throughput-levers.md` and `fsx-ontap-fit-conditions.md` link the per-protocol measurement results they quote. `fsx-ontap-fit-conditions.md` had no link to it before, so it gains three citation rows; the probe strings are the ones the other pages already use.
  - The Citrix ShareFile bullet in `saas-source-migration-scoping.md` (JA and EN) links the primary source whose unconfirmed item it repeats, and registers one probe per language.
  - The limits page's "documented ceilings, not measured throughput" note points at the performance evidence map for the measured values.
- **The Amazon S3 Files row of the performance evidence map follows the sibling record's current state, and the SMB window-length note on the file storage options page now states the sibling's closed finding.**
  - `performance-evidence-map.md` (JA and EN): the last column of the Amazon S3 Files (filesystem performance) row said the cited document disagrees with itself about the client-count test. The cited document no longer does. The row now says that S-3 was run in part, that no clean warm vs cold comparison could be taken because the method was invalid and the question remains unresolved, and that S-4 ran 1 to 8 hosts with 9 or more unmeasured. No measured value is transcribed.
  - `cross-repo-index.md`: one new probe on the same cited document, for the sentence that leaves the S-3 comparison unfinished. The existing probe for the FSx for ONTAP file path is unchanged, since it guards a different claim. `cross-repo-probe-contract.txt` was regenerated with `--write-contract`.
  - `file-storage-options.md` (JA): "the reason it is 12.4% below the 300 s value is unconfirmed" is replaced by the cited source's current record: the gap did not reproduce when remeasured on 2026-09-20, the remeasured long window did not reach 900 s, and the size of the original pair remains unexplained. The sentence links to the source section and carries no new number. The page has no EN counterpart, and no other Hub page carries this statement.
- **The Amazon S3 Files and FSx for ONTAP rows of the file storage options page are limited to what their sources measured.**
  - The "Amazon S3 Files" row of the limits table said the local proxy limit "cannot be exceeded". It now says that in the measurement (up to 16 streams) a single client did not exceed it, states that the total across more clients is a separate question, and links the sibling's 1 → 8 client section (`c5n.2xlarge`, one sample, nothing measured beyond 8). No figure is copied. The links are registered in `cross-repo-index.md` with one probe each, and `cross-repo-probe-contract.txt` was regenerated with `--write-contract`.
  - The FSx for ONTAP row "readers share the purchased capacity" said adding readers does not increase the total. The linked note measured S3 Access Points reads on a 128 MBps configuration at one point, 1 → 2 clients, and says not to read it as a general rule; the row now says that, in the past tense. The third cell no longer says it was "a question of the purchased capacity": the note's own record puts the total at about 590 MB/s on a 128 MBps configuration, about 4.6 times the purchased value, so the cell now states what was observed (the total did not grow, each client's share halved), that the purchased value was not the ceiling, and that this single point does not separate what sets the total. This also removes the disagreement with the SMB section of the same page.
  - "Throughput 384 MBps" in the minimum-configuration row and its source line now names the generation: 384 MBps for a second-generation file system with one HA pair, 1,536 MBps per HA pair for two or more, 128 MBps for first generation (AWS Quotas page, read 2026-10-16).
  - The paragraph on the roughly 450 MB/s ceiling now states the measurement date (2026-09-02, linked to the sibling section that records it and registered in `cross-repo-index.md`) and that the sibling record does not name the Region for that run, and notes a separate record on the same instance type with a different date, data size and load condition (16 streams against 64 threads). The two are not a like-for-like comparison and the paragraph says so. The 784.4 MB/s record is labeled a single sample, as it is in the sibling record.
  - The "use from on-premises" row no longer says "same as the left" for Amazon S3 Files, which pointed at the Amazon EFS cell (Direct Connect / VPN). The AWS pages read on 2026-10-16 (overview, prerequisites, mounting, cross-account tutorial, quotas, performance, metering, pricing, troubleshooting, and the AWS Storage Blog on cross-VPC and cross-account access) state a same-VPC requirement and describe VPC peering and Transit Gateway for other VPCs, and none of them mentions mounting from on-premises, with Direct Connect or VPN, in either direction. The cell now says that this is not confirmed in the AWS documentation and that this does not mean it is unsupported; the other columns that said "same as the left" now spell out "Direct Connect / VPN" so their meaning is unchanged. The pages read are listed in the sources table.

- **Validators no longer walk into `.agents/`.** `.agents` has been gitignored since the agent task scratch directory was introduced, but it was missing from the shared skip list in `tools/frontmatter.py`, so a worktree holding one failed `scripts/tests/test_ignored_dirs.py` and the three gates that read the list (`make lint` through the frontmatter and heading-style checks, and `make links`). The entry is now in the list, which is the same remedy as for `.venv`. Published documents and the audit's findings are unchanged: `make audit` already skipped the directory through `git check-ignore`.
- **The block note's second heading no longer says "the same configuration", the citation index names the current headings, and the source's 5 and 10 Gbps sentence now has a probe.**
  - `paths-are-the-failover-mechanism.md` (JA and EN): the second heading claimed the same configuration across deployments. The body supports less, that the requested parameters and the negotiated result (`--nr-io-queues=1`, NCQA/NSQA both 1, one controller) were the same. The cited source records ONTAP 9.18.1P5 for F-1 and 9.18.1P6 for F-4 and F-5, gives none for F-2, and measured F-2 on a different file system from F-4. The heading now reads "multiplicity-1 with the same requested parameters and negotiated outcome landed at a different position when remeasured on another deployment" in EN, with the matching JA wording.
  - **Anchors changed.** JA `#同じ構成の多重度-1-が別のデプロイで測り直すと別の位置に出たこと` is now `#要求パラメータと交渉結果が同じ多重度-1-が別のデプロイで測り直すと別の位置に出たこと`; EN `#that-the-same-configurations-multiplicity-1-landed-at-a-different-position-when-remeasured-on-another-deployment` is now `#that-multiplicity-1-with-the-same-requested-parameters-and-negotiated-outcome-landed-at-a-different-position-when-remeasured-on-another-deployment`. Nothing in this repository linked to either old fragment, no sibling repository's `main` does (the siblings link the note by path only), and the anchor contract lists the note as path-only, so it needed no `--write`.
  - Two citation-index rows described the earlier headings in history-sounding wording a reader could not search for ("the heading read as moved on remeasurement", "if the block lands at the same position"). They now name the current headings and link them, so a later rename fails `make links` instead of leaving the row stale. Their probe strings and what they watch are unchanged. One sentence in the second row is narrower: the measured "about twice" is now limited to the deployment that landed at the 1,135 MB/s position, as the note's current text says.
  - The source sentence that puts 4.73 Gbps and 9.08 Gbps at the documented single-flow 5 Gbps and 10 Gbps positions had no probe, although the block notes (JA and EN) and the throughput decision tree transcribe it. Each of the three now has an index row (`retraction`; the sentence is a pairing of two observed values with two positions, not a minimum or maximum over a measured set). The published probe contract gains one line. The single-connection notes do not state the correspondence, so they got no row. The rows say the probe watches the source's sentence only, not the AWS statement behind the 10 Gbps side, which this repository still has not checked.
- **The block note's two headings follow its two-position body, the single-connection notes register their own probes, and the decision tree states the source's 5 and 10 Gbps correspondence.**
  - `paths-are-the-failover-mechanism.md` (JA and EN) had headings that predated the body's two-position record. "Block not landing at the same position" is now "Block values landing at two positions across deployments", and "the same configuration's multiplicity-1 swung 1.92× on remeasurement" is now "the same configuration's multiplicity-1 landed at a different position when remeasured on another deployment". The 1.92× is left out of the heading because the body now places it as the earlier reading.
  - **Anchors changed.** JA `#ブロックが同じ位置に来なかったこと` is now `#ブロックの値がデプロイごとに-2-つの位置に出たこと`; EN `#block-not-landing-at-the-same-position` is now `#block-values-landing-at-two-positions-across-deployments`. The JA `1.92 倍` heading and its EN counterpart changed their fragments too, and nothing linked to either. The four internal links (the throughput decision tree twice, the single-connection note once per language) and the note's own two links were updated in the same change. No sibling repository's `main` links to either old fragment, and the anchor contract lists this note as path-only, so it needed no `--write`.
  - The single-connection notes (JA and EN) now carry their own citation-index rows for "what decides the position is not confirmed" and "the two protocols land at the same position within a deployment", so a rewrite of either source sentence names these notes as well as the block note. The published probe contract is unchanged, since it folds duplicate strings.
  - The decision tree's block row now says the cited source's F-5 section puts the two positions at the documented single-flow 5 Gbps and 10 Gbps positions without saying which position a deployment gets, and that the AWS statement behind the 10 Gbps side is not checked here. Previously a reader of the tree alone could take the source to give no such correspondence. The row's existing probe now names this sentence as well.
- **The block notes now write the single-connection value as the cited source records it, two positions that depend on the deployment, and "about 5 Gbps" is limited to file protocols where it was still unqualified.**
  - The cited source puts the block multiplicity-1 value at about 591 MB/s (4.73 Gbps) or about 1,135 MB/s (9.08 Gbps) depending on the deployment, at the same position for iSCSI and NVMe/TCP within a deployment, unchanged when the NVMe/TCP connection is redone, and does not say what decides the position. `paths-are-the-failover-mechanism.md` (JA and EN) predated that record. It described the 1.92× between two measurements as a re-measurement whose environment difference had been ruled out by a control, put the block value at about double the file side, and gave "a fifth of the expectation" at 16 sessions as a general result. Each is now scoped to the deployment it came from, and the 591 MB/s position (94.6–94.7% of the 625 MBps divisor, the same position as the file side's single connection) is stated beside the 1,135 MB/s one. The "add one session" instruction stays withdrawn, with the reason corrected: its premise held in some deployments and not in others. The note's tier is unchanged and the transcribed values stay `documented`.
  - The single-connection note (JA and EN) states the two positions in its block section. It marks "block spreads across two nodes" as an expectation set before the measurement that the source's per-path byte counts do not support, and records that the source's pre-decided rule for a value inside 500–592 MB/s (three rows to four) is not applied in its current text. The table stays at three rows, and the unmeasured table gains a row for what decides the position, marked as a record in the source's F-5 section rather than an item in the source's own unmeasured table. The statement that the source leaves the table at three rows now carries "as of 2026-10-15".
  - "On FSx for ONTAP a single connection stops at about 5 Gbps" was unqualified in the single-connection note (two places per language), the file storage options table (two places) and the file-protocol resource map. Each now says file protocols (NFS and SMB). Sentences that quote AWS's per-flow figure, or that point at the two named NFS and SMB measurements, were left as they were.
  - The decision tree and the lever table said "confirmed 2026-09-05" for text that now includes the source's later record. They now give the date per source (AWS and NetApp pages 2026-09-05, not re-read; cited measurements 2026-10-15), and the comparison index shows both dates for the lever table and the file storage options table.
  - The probe that pinned "the environment difference was ruled out by a control" stays, with its description changed to the source's earlier reading. Probes on the deployment-property statement, the same-position-within-a-deployment statement, the reconnect result, the 16-session ratio between deployments, the per-path byte count and the pre-decided rule are added to the citation index and the published contract. The single-connection notes watch the source's sentence "the three single-connection rows fall within 500–592 MB/s" as a whole, so a rewrite from three rows to four with the range unchanged also fires it; the shorter range string alone stays silent in that case.
- **The "about 5 Gbps" branch of the throughput decision tree is limited to file protocols, and the SMB Multichannel statements follow the cited source's current record.**
  - `measured-throughput-triage.md` applied "about 5 Gbps" to every FSx for ONTAP single connection. The cited source's file-protocol measurements (NFS, SMB) are what support it. For block (iSCSI, NVMe/TCP) the source observed the single-connection value at two positions depending on the deployment and does not say what decides which one, so the tree now has a block node that says so and points to `paths-are-the-failover-mechanism.md`. No reason is supplied that the source does not give. The tree's "does not answer" table gains a block row and links the S3 Access Points question to the performance evidence map.
  - `throughput-levers.md`, `file-storage-options.md`, `fsx-ontap-fit-conditions.md` and the single-connection note (JA and EN) said the reason the channel count stopped at 4 was unidentified, and that raising `max_connections_per_session` did not help. The source's unmeasured table (2026-09-20) records the client-side `ConnectionCountPerRssNetworkInterface` (value 4) as where the 4 comes from, shows `max_connections_per_session` left at its default of 32, and says neither adding NICs nor raising that value has been tried. The text now says that and does not call the cause established. The tier stays `documented`.
  - The SMB row of the lever table now states that the NFS value it sits beside is 16 connections and the SMB value is 4 channels, so the pair is not read as a protocol ranking.
  - Two probes that pinned the old "unconfirmed" wording are removed. Probes on the 2026-09-20 record and on the block observation take their place in `cross-repo-index.md` and the published probe contract.
- **The observability module no longer calls the sibling's Terraform monitoring a direction: the module is released and verified**.
  The JA and EN observability READMEs and `llms.txt` said the sibling's monitoring design page described "the Terraform direction". The sibling has since released `terraform-fsxn-monitoring-dashboard-v0.1.1`, a Terraform module for the CloudWatch dashboard and alarms. Both READMEs now state it with the verified scope (sample runs on one first-generation file system with one HA pair in `ap-northeast-1`) and what stays unverified, name the tag to pin, and link the Release page, the module README, the published minimum IAM policy and the screenshot record. Both also gain a Read first row, the JA decision tree lists the Japanese README beside the monitoring design index, and `llms.txt` gains a module entry. CloudFormation stays the primary AWS-native path.
  - The links to the module README, the IAM policy and the verification record use `blob/main`, following the cross-repo index convention, so a later change on the sibling's `main` still fires the probes. The prose labels those links as the current version and names the tag to pin separately; the Release page is the only tag-pinned link.

- **Tamperproof Snapshot licensing is no longer marked unverified: the cost side now has an AWS source.**
  `snaplock-and-layered-ransomware-readiness.md` said no AWS statement on licensing had been found. AWS announced on 2025-03-05 that FSx for ONTAP no longer charges SnapLock licensing fees, across all Regions and for new and existing SnapLock volumes. The note now cites that What's New entry, states that it names SnapLock volume data rather than Tamperproof Snapshot (so "no additional charge" joins two statements), lists the repository owner's confirmation beside it, and keeps the retention and blast-radius statements in the same callout because no charge does not make locked Snapshots reversible.

- **The two High-file-count notes now link the sibling's TR delegation ledger, not only its tracking issue.**
  `directory-size-is-capped-separately-from-file-count.md` and `file-count-fit-depends-on-namespace-shape.md` (JA and EN) pointed only at S3-Burst-on-ONTAP-Files issue #235, because the ledger was not yet on that repository's `main`. It now is, so the ledger is linked as the record of what was delegated here and what stayed there. The issue link stays, since it is where the unmeasured items are tracked.

- **Performance notes now use the fixed question-to-verification reading structure without changing their benchmark evidence.**
  - Existing substantive heading text remains unchanged at a lower heading level, so its generated fragments stay stable.
  - The CloudWatch note keeps the former H1 fragments as explicit aliases. The external-anchor snapshot adds the new structural headings; it removes no existing fragment.
  - The three verification commands expose only configuration, one ONTAP setting, or arithmetic over supplied sums. They do not create a new benchmark result.

- **S3 Access Points access and CloudWatch metric claims were narrowed to the scopes established by current AWS pages and controlled measurements.**
  - An Internet-origin access point is reachable through an S3 gateway endpoint from an in-VPC subnet whose route table selects the S3 prefix-list route. Gateway endpoints do not route traffic entering over VPN, Direct Connect, Transit Gateway, or peering; those callers use an Interface endpoint for a private path.
  - Same-account ownership constrains access point creation, not every later data request. Cross-account use requires both the access point policy and the caller's identity-based policy to allow it.
  - The existing AD/domain-controller and `HeadBucket` statement is now `open`: public pages establish identity resolution and name-service reachability, but the tracked record does not establish the previous universal runtime claim. The same correction now covers the workshop prerequisite.
  - Amazon S3 documents opt-in request metrics filtered by Access Point, but whether that configuration applies to an Access Point attached to an FSx for ONTAP volume remains `open`. Aggregate `AWS/FSx` telemetry and CloudTrail S3 data events are separate signals.
  - p99 unavailability is scoped to the volume read/write/metadata operation-time/count pairs whose valid statistic is `Sum`. Other file-system and second-generation metrics expose other statistics and per-`FileServer` or per-`Aggregate` series; `Maximum` is one monitoring choice rather than the only telemetry path.
  - The externally cited H1 anchor changed from `#p99-は-cloudwatch-のメトリクスからは出せない` to `#ボリュームの操作時間メトリクスから-p99-は出せない`; the anchor contract records the change. The citing repository must update its fragment when this commit becomes reachable.

- **A note said the behaviour of an ANA-enabled kernel was unconfirmed. It had been measured, and this
  side did not know.** `paths-are-the-failover-mechanism.md` carried "not confirmed in this
  verification" for the case where `CONFIG_NVME_MULTIPATH` is set, while a sibling had measured it
  against the same file system, namespace and filled data, with the kernel's ANA support as the only
  difference between the two clients.
  - **The citation is `documented`, not a promotion to `verified`.** The environment belongs to the
    repository that measured it, and this one does not re-measure.
  - **Half of the original statement still stands and is now said separately.** What was measured is
    the merge into one device and the read figure. **The failover gap on such a kernel has no
    measurement on either side** — the 412.741 second figure here has no counterpart. Recording the
    promotion without that would have retired a known gap by wording.
  - **`make cross-repo-external` could not have caught this.** It verifies that a cited string still
    exists at the far end, not that a statement on this side went stale — a blind spot the citation
    index already documents. Found by re-reading. **No new gate is proposed**: the judgement is
    text-dependent, and a detector here would report coverage it does not have.

- **The access point compatibility table was deferred to entirely, so four absences that break a
  pattern were nowhere in this repository.** The constraints note said "check the list of supported
  operations" and sent the reader off-site. **The table was read in full on 2026-09-14** and the rows
  that change a decision are now recorded, with the date.
  - **Conditional writes are not supported**, so `If-None-Match` / `If-Match` optimistic concurrency
    does not exist on this route. Preventing an overwrite race moves to the application or to a
    file-side lock. **This is the absence most likely to be assumed present**, and it was missing here.
  - **Object Versioning, Object Lifecycle and Object Lock are not supported** — generations go to ONTAP
    snapshots, tiering is a FabricPool setting rather than a lifecycle rule, and WORM means SnapLock,
    which is irreversible and needs an approval naming the retention period.
  - **Integrity verification does not carry over.** The ETag is a content hash but **not an MD5
    digest**, and a checksum supplied on upload is used in transit only: **not stored, not returned in
    the response, not used to verify on download.** A pipeline that verifies by comparing ETags or
    re-checking checksums is rebuilt, not ported.
  - **`CopyObject` and `UploadPartCopy` are confined to same-Region copies within one access point**, so
    copying to another access point or to an S3 bucket is not that call.
  - The full table is deliberately **not transcribed**: AWS states it is a partial list, so a copy would
    be neither complete nor maintained. Only decision-changing rows, plus the date checked.

- **`Presign` is listed as Supported, and this repository said nothing about presigned URLs at all.**
  Short-lived, credential-free access is available on this route, which is an option for the
  browser-facing designs the 02-design note enumerates.
  - **The row moved.** A sibling measured `PutObject` / `HeadObject` / `GetObject` succeeding on
    2026-08-19 while the table then said unsupported, and recorded advice conditional on that state.
    The condition has lifted, **but the measurement predates the table change**, so this is recorded as
    a documented capability that is unverified here rather than as a verified one.
  - **The resource map now says the table's rows move**, not just that it is partial. A record of a
    measurement disagreeing with the table has to be read against the table's state at that time.

- **The 50 GiB object-size limit was recorded as a property of the route when it binds only writes.**
  AWS states it plainly — `Maximum object size is 50 GiB for uploads, but you can download objects
  larger than that` (checked 2026-09-14) — and four places here said or implied that objects above it
  cannot be handled over the S3 Access Point at all.
  - **That removed a documented escape hatch.** A file larger than 50 GiB created over NFS or SMB **is
    readable over the S3 API**, measured at 50 GiB + 1 byte with a full GET, plus range GETs at both
    ends, with a 1 GiB control in the same session so that a failure could not be read as "too large"
    when it would have meant "the route was broken".
  - **The 537 seconds that GET took is not a read-throughput figure.** The file was sparse
    (`truncate`, `blocks=0`), so the size limit was exercised while the disk was not, and the cited
    record also notes its ONTAP version was never captured.
  - Corrected in the constraints note, the limits table, the assessment inventory checklist and the
    migration scoping note.

- **A unit note said the documentation reads "50 GB" against a binary measured value.** The page now
  reads GiB — the discrepancy was raised with the vendor and the correction has landed, so the note
  was describing a state that no longer holds. **The 5 GiB single-`PutObject` limit is the one with no
  locatable public page**, which is a different problem and now stated as such.

- **The pre-production checklist said a volume's security style is changeable, without qualification.**
  That holds for an ordinary volume and is **false for a FlexCache Cache volume**, where the style is
  the Origin's and neither settable at creation nor changeable afterwards. A reader taking the row at
  face value would plan a change that has no route. The row is now scoped to ordinary volumes and the
  FlexCache case is listed as irreversible, with the note that its refusal returns as a success.

- **A section claimed no block throughput figure existed in this repository or the cited source.** Two
  do, at a multiplicity of one. The claim was true when written and was not revisited when the
  measurement landed.

- **A 20× measurement artifact was stated as a generalization without its counter-example.** Measuring
  a visibility delay by launching a CLI once per request cost 873 ms against 44 ms for a persistent
  session — but in the opposite direction the same difference is 14 ms against 8 ms, six milliseconds.
  **The cited source isolated the startup cost in the slow direction only and says so.** Carrying 20×
  as a correction factor would be reading a bound it does not claim. The three measurements of that
  direction (7 / 8 / 14 ms, differing only in connection reuse) and which one to cite are recorded.

- **`switcher-check` checked one step of a two-step fallback order.** A reader falls back to their own
  language, then English, then Japanese. The check asked only whether the page's own language had a
  copy, so a page in one of the six secondary languages linking at a Japanese note whose English copy
  existed passed. **Forty-eight links sat on that unchecked step**, forty-two of them for as long as
  the rule had.
  - **The reader is the argument.** They were sent to a language they had not chosen while one they
    were likelier to read was already there — the same outcome the rule exists to prevent, one step
    further out.
  - **The second step tests for a file rather than a path that exists**, which is not incidental. Once
    one leaf is translated the language's directory exists while its hub `README.md` deliberately does
    not, and a presence test reported four bare-directory links as needing to point at files that were
    never created. That false positive is one `localization.md` already warns about, and it appeared
    within a minute of the first implementation.
  - **Confirmed by failing first**: one of the forty-eight was reintroduced deliberately and the gate
    reported it, then passed once reverted. `test_doc_gates.py` gains two cases — the fallback step
    rejecting a Korean page that links past an English copy, and the bare-directory link staying
    allowed, so a later refactor cannot buy the first by reintroducing the second.
  - **This closes the ordering weakness recorded with the previous change**, where the forty-eight were
    corrected while the gate that would catch a recurrence still scanned one tree.
- **Forty-eight links in the six secondary languages pointed at Japanese pages that exist in English.**
  Six belonged to the note translated here; **forty-two were pre-existing.** `switcher-check` reports
  this class of error, but scans `docs/en/` only, so the other six language trees were outside it.
  - **All forty-eight were repointed** at the English copy with `(English)` rather than `(日本語)`.
    A residual scan across all seven non-Japanese trees now reports zero.
  - **They were fixed together rather than six at a time** because the stale links sit in the same
    table rows as the six: correcting one link in a row and leaving its neighbour stale is worse than
    either state on its own.
  - **The ordering is the reverse of the marker fix, and that is a weakness.** There the gate went in
    first and caught the content; here the content is corrected while the gate that would catch a
    recurrence still scans one tree. Extending its scope to the other six languages is the next
    change, not a completed one.
- **The `(日本語)` rule was enforced in one direction only, and seventeen links sat on the unchecked
  side.** `ja-markers` asked whether a marker was missing on a link into Japanese prose. Nothing
  removed the marker once the translation arrived, so seventeen links across seven files under
  `docs/en/` said `(日本語)` while pointing at English prose that existed.
  - **Neither existing gate could see it.** This checker only tested for absence, and
    `switcher-check` only reports a link aimed at `ja` when `en` has the file — these were aimed at
    `en` already. **The rule and its inverse were one rule with one gate.**
  - **The effect is the failure the marker exists to prevent, reversed.** An English reader who
    believes the label does not follow a link to English prose. `docs/en/domains/cost/README.md` had
    it on all five of its question rows.
  - **The check is in the same file as the forward one**, because two files enforcing one rule is how
    they drift apart — the reason `localization.md` already gives for not widening this pattern into
    `switcher-check`'s territory. It resolves the target on disk, since "already translated" is a
    question about what exists, and considers `.md` targets only so that directory links stay
    `switcher-check`'s concern.
  - **Confirmed by failing first**: the new direction reported all seventeen before any were fixed,
    and `scripts/tests/test_doc_gates.py` gains a break case so a future refactor cannot quietly drop
    it. Eight selftest cases cover the inverse, including an anchored link, a target that does not
    exist, and a fenced example.
- **A whole module arrived under a subject that says nothing about it, and its authoring record was
  the part that did not survive.** The client-access module — 40 files — is in `main` inside the squash
  of the SnapMirror-over-S3 note (#240), because that branch was cut from the module's still-open
  branch instead of from `main`. The squash kept the note's message, so `git log` attributes the module
  to a subject about reading a replication destination over S3, and `git log --oneline -- <path>` on
  any of those 40 files answers with it.
  - **The content was verified present before anything was decided**: `git diff --stat` between `main`
    and the module branch reported only the **removal** of the note's own seven files, so the branch
    held nothing `main` lacked. Merging #239 would have changed nothing, and it was closed rather than
    merged.
  - **Reverting the 40 files was considered and rejected, on a mechanical ground rather than a
    tidiness one.** That commit mixes the module with infrastructure `main` now depends on:
    `audit_public_output.py` skipping paths git ignores — whose own message records that the previous
    behaviour was *stopping the gate* — `make powershell` in the Makefile and in CI, and the
    PSScriptAnalyzer pin that target needs. **Reverting to correct an attribution would have broken
    working gates**, and a partial revert of three infrastructure changes out of one commit is a
    larger risk than the misattribution it repairs.
  - **What was actually lost is reasoning, not code**: why a workgroup SMB server rather than Active
    Directory, why reachability is a separate opt-in template, the three failures found by running the
    example after the linters reported clean, and why the six notes stayed `documented`. It is now in
    the **Added** entry above and in the annotated tag `kept/pr-239-client-access-module`, which holds
    the commits independently of the deleted branch.
  - **That tag stretches what `kept/*` is for, deliberately.** `CONTRIBUTING.md` defines it for work
    that is *absent* from `main`; here the content is present and the message is absent. The stretch
    earns its place twice over: without it those commits become unreachable, and a later branch sweep
    reading only `CLOSED` would follow the rule for unmerged work, hold judgement, and wait for an
    answer nobody is coming to give. The tag body says which of the two cases it is.
  - **Neither gate could see this, and none is being added.** `make all` checks the tree, not which
    commit a file arrived in, and a branch cut from the wrong base produces a tree that is correct in
    every respect. The check that would have caught it is
    `git log --oneline origin/main..HEAD` before pushing — reading whether the commits about to enter
    a pull request are the intended ones. `AGENTS.md` already requires it. **It was not run**, which
    is the whole of the cause; a rule that exists and is skipped does not need a second rule.
  - **Two edits to the example's teardown existed only in the git index, never on disk, and how they
    got there is not established.** They were in no commit, no stash and no reflog entry; recovered
    with `git fsck --unreachable` after the unstage that discarded the index copy destroyed it, and
    committed separately from `main` as their own change. **The mechanism is the same signature this
    repository already documents** — `scripts/tests/gitenv.py` records a leaked `git add` from a test
    shelling out to git with the hook's `GIT_INDEX_FILE` still set, diagnosed from an
    `docs/agent/orphan.md` that was in the index and never on disk. What is different is that **the
    known path is closed and asserted**: every test in `scripts/tests/` calling git uses
    `scrubbed_env()`, the context-budget fixture refuses to run unless it owns its own git dir, and no
    test references `client-access` at all. So the writing path here is a **different one, still
    unidentified**.
  - **An earlier version of this entry said the edits were carried across by the `checkout -b` as
    staged changes. That is withdrawn, and the timestamps refute it.** The branch was created at
    02:09:35, and the loose object holding the improved script was written at 09:13:10 — seven hours
    later. `git add` hashes what is on disk at that moment, so the content did not exist when the
    branch was cut and there was nothing to carry. **Two sessions sharing one working tree fits the
    evidence and the single-session account does not**, but that remains the likelier reading rather
    than a finding: nothing observed names the writer. Recorded as open.
- **The S3 Access Point note told readers to measure `read_timeout` themselves, and the answer was in the
  public API reference all along.** It had left open whether `CompleteMultipartUpload` streams bytes during
  assembly or returns only once assembly finishes, because that decides whether a size-scaled timeout floor
  is needed. The Amazon S3 `CompleteMultipartUpload` reference states that Amazon S3 periodically sends
  white space characters while processing, specifically to keep the connection from timing out — so the
  response does stream, and no floor is required. The instruction to measure is withdrawn: it would have
  sent every reader to run an experiment that reading one page answers. This also settles the earlier "SDK
  defaults fail" claim, already withdrawn as an inference, as wrong on the substance too.
  Adds the consequence that matters more, from the same page: a request **can fail after the initial
  `200 OK` has been sent**, so a `200 OK` may contain either a success or an error, and the error response
  may be embedded in it. The SDKs detect that; code calling the API directly must parse the response body
  or it will read a failure as a success. This is documented Amazon S3 behaviour rather than anything
  specific to FSx for ONTAP. One item stays open — whether the service completes or aborts an assembly a
  client abandons, which the page does not cover — and it is now an edge case, since a default timeout does
  not fire.
- **Three inbound citations of this repository were unregistered, and the anchor contract could not
  express one of them.** Closes the inbound-gating decision: the register stays here, in the existing
  mechanism, rather than being mirrored on the citing side.
  - The sibling's issue reported **three** inbound targets. Its tree held **six** — it had since made
    every pattern reachable from a selection guide, and that guide cites this repository. Measured
    from a shallow clone: seven links, six distinct paths, of which `industry-resource-map.md`,
    `navigation.md` and `docs/en/README.md` were absent from the contract. **The register was three
    days behind the citing side.**
  - **One of the three is cited by fragment, at `#業種から入ったときの読む順序`** — the heading of the
    reading-order table. That is the same table #151 asks for a new row in, so it is now pinned before
    that work starts rather than after.
  - The contract was all-or-nothing: every anchor of a file, or the path alone. That file has **24
    anchors and one is cited.** Recording all 24 fires the gate on 23 renames that break nothing,
    which the tool's own docstring says is how a gate ends up switched off; recording the path alone
    leaves the cited anchor unprotected, which is the silent break the file exists to prevent. A cited
    subset is now declarable.
  - **A declared anchor that disappears is recorded as `<MISSING ANCHOR: …>`, not dropped.** Dropping
    it would leave the snapshot unchanged after the rename this gate exists to catch — the failure
    mode inside the guard against it.
  - Two break tests, and **neither makes the argument alone**: renaming the cited heading must fail,
    and renaming an uncited heading of the same file must pass. Pinning all 24 satisfies the first and
    fails the second; recording the path alone does the reverse. Registered as a mutation, because
    "just record every anchor" is the simplifying fix someone would ship.
  - 88 → 91 registered entries. **Declaration remains the mechanism and measurement is the audit**:
    this repository cannot watch every citing tree on every commit, so a sibling reporting a citation
    is still the only way one gets registered in time. What measuring establishes is how far the
    register drifts when nobody reports.
- **Seven of the eight languages defined an evidence tier differently from Japanese, and `AGENTS.md`
  — which is authoritative on any disagreement — carried the incomplete definition.** `docs/ja/evidence-policy.md`
  states that transcribing another project's measurement is `documented`, with three conditions of its
  own: every measurement condition transcribed, the source's own unmeasured gaps transcribed, and a row
  in the cross-project citation index so a retraction is detected. **English, Korean, both Chinese
  variants, French, German and Spanish said only "stated in vendor or AWS documentation."**
  - **Under the English reading, the note added earlier today was mis-tiered.** It cites a sibling's
    measurements as `documented`, which the Japanese policy requires and the English one appeared to
    forbid. Nothing was wrong with the note; the rule a non-Japanese reader was given was wrong.
  - **Neither gate could see it.** `make i18n-check` compares section structure and all eight files
    have thirteen sections. `make drift` compares numbers and identifiers, so a definition diverging
    in prose alone is invisible. The divergence was found by grepping for a path that translations
    keep byte-identical (`cross-repo-index.md`): present once in Japanese, absent in the other seven.
  - Scope was chosen against the localization rule rather than by preference. The tier definitions are
    first-touch material — "how to read the confidence signals" — so the row and the three conditions
    are promoted to all eight. **The worked retraction example stays Japanese-only**, being the deep
    technical material that the same rule keeps at ja.
  - `AGENTS.md` names the case and defers the three conditions to the policy document it already links.
    **That leaves 41 bytes of headroom against the size budget**, so the next addition there has to
    remove something.

- **A killed test run left a probe file that failed every later gate.** The gate tests write into
  `docs/` and `examples/` and clean up in a `finally`, which **does not run when the process is
  killed.** Two pushes in one session were refused by the pre-push gate over a leftover, and both were
  worked around by hand — **the wrong repair, because the next person has no reason to suspect a dead
  test run.**
  - `make sweep-probes` runs **first** in `make all`, in CI, and at import time in both gate test
    modules, so a poisoned tree heals instead of blocking. It reports what it removed.
  - **The name is the contract**: `zz-gate-probe*` under those two directories is a test artifact, and
    a test holds that no real content is named that. The search is bounded to two directories, because
    an unbounded delete keyed on a name pattern is a worse failure than the one being fixed.
  - Verified by reproducing the cause — killing a run mid-test, confirming the leftover fails
    `validate_frontmatter.py`, then confirming the next run clears it.
- **The sibling table claimed `CDK` for a repository that has none.** `ONTAP-Edge-to-Cloud-AI` is
  CloudFormation and SAM. Reported by that repository, which traced the claim to its own `AGENTS.md`
  holding "TypeScript for CDK constructs" as a convention **with no corresponding code**, and
  corrected the convention on its side.
  - Verified independently against its tree rather than taken on report: **0 `cdk.json`, 0 `*.ts`, 6
    `template.yaml`** at the paths named. Of the six, **one** declares
    `Transform: AWS::Serverless-2016-10-31`, so `CFn + SAM` is accurate and matches the vocabulary the
    `S3-Burst-on-ONTAP-Files` row already uses.
  - **Checking the rest of the column found a second error the report did not name.**
    `VMware-Migration-EC2-ONTAP` showed `—`, which reads as nothing to deploy, while it ships two
    CloudFormation templates that its own `cfn-lint` target covers. Now `CFn`. The other seven rows
    hold: `Agentic-Access-Aware-RAG` and `BLEA-FSx-for-ONTAP-Usecase` really are CDK (`cdk.json`
    present, 538 and 55 TypeScript files).
  - **A convention with no code behind it propagates as fact.** The claim was true of the sibling's
    stated intent and false of its tree, and nothing on either side compares those two.
- **The role-label rule reported labels that name no person, in two independent ways.** Both were
  found by a sibling repository, the second by asking a question about the first.
  - **An ordinary word sat in the path that needs no role token.** `観点` was deliberately kept out
    of that list — 「セキュリティの観点から」 is not a role label — but `視点` was left in, so
    「> **コストの視点からの補足**」 and 「> **運用視点の注意**」 were reported. `perspective` was in
    the same position: 「> **Cost perspective**」 is a topic. **Only one of the two ordinary words had
    been handled.** Both now sit behind the role-token requirement, where `観点` already was.
  - **`の視点` stays in that path, but only when it ends the label**, which is the shape of the
    construction. That keeps the one thing the token-free path is uniquely for: a label naming a
    *person*, whose name no role-token list can hold.
  - **The near miss is the part worth recording.** The first proposal moved `視点` out wholesale, on
    the reasoning that a personal name is the `pii` category's job. **`pii` has no personal-name
    rule** — it matches case numbers, ticket IDs, `/Users/` paths, addresses, IPs and resource
    identifiers. 「> **<a name> の視点**」 was matched only by the path being narrowed, so the change
    would have left it matched by nothing. Caught because the sibling asked what else covered the
    form before agreeing. **Nothing here would have reported it**: a gate stays green when a rule
    stops matching something no test names.
  - **The Japanese tokens had a prefix problem the boundary comment did not cover.** They carry no
    ASCII boundary class, which is right — Japanese attaches particles without a space — and says
    nothing about `エンジニア` sitting inside `エンジニアリング`. 「## エンジニアリングの観点」 and
    「## 担当範囲の観点」 were reported: a field and a scope. The guards are script-based rather than
    a list of compounds, because a list of compounds guesses at which nouns exist. Checking the rest
    of the list found no further members: `アーキテクト` is not a prefix of `アーキテクチャ`, and
    `レビュア` deliberately gets no guard because it would block `レビュアー`.
  - **The accepted residual is pinned by a test rather than left as a surprise.** A topic label
    ending in `の視点` (「> **コストの視点**」) is still reported. Position is a habit of word order
    and carries no information about whether a person is named. The surface is narrower than "any
    label containing 視点", and no neutral topic label this repository prescribes ends that way.
  - `scripts/tests/test_role_label_vocabulary.py` runs the audit end-to-end and **asserts the
    category**, which immediately found that its own helper read stdout while findings go to stderr —
    every finding read as absent. A sibling test file checks only the exit code, so it never had to
    know; its failure message printed an empty reason and is corrected here.
  - Three mutations registered: returning the ordinary words to the token-free path, dropping the
    end-anchor from `の視点`, and removing the Japanese prefix guards. Each is required to fail the
    subject-label test while leaving the person-label tests green.
- **The four API-dependent break tests skipped by default, and `make test` reported `OK` having run
  none of them.** Unauthenticated access to the GitHub API is 60 requests an hour against an address
  a hosted runner shares, and the CI step had no credential. `cross-repo-external.yml` already passed
  `github.token`; the test step is a second path to the same API and did not.
  - **The skip itself is correct and stays.** A sibling repository being briefly unreachable is not a
    defect in the change under review, and a gate that reddens for that gets ignored. The defect was
    that skipping was the *default* outcome rather than the exception.
  - Measured: locally the skip count moved between runs — 9, then 11, then 0 — with nothing changing
    but the quota. **A green run whose coverage depends on someone else's allowance cannot be read.**
    With a token the API skips went to zero and only the `.kiro/hooks` ones remained, and those are
    absent by design in CI.
  - Guarded from both sides in `test_gate_integrity.py`: the step running `make test` must carry a
    token, checked per step so one belonging to the *next job* does not read as covering it; and on a
    runner the token must be non-empty, because a misspelled secret reference expands to the empty
    string and would satisfy the first check while every network test still skipped.
  - Reported by a sibling repository, which hit the same silence in its own pre-commit hook.
- **Four gates in `make all` were called by no workflow, so they ran only when someone typed
  `make all`.** `headings`, `ja-markers`, `anchors` and `workflow-observability` — among them the
  Japanese heading rule `AGENTS.md` documents as a convention, and the externally-cited-anchor
  contract, whose whole premise is that **GitHub answers an unknown fragment with the top of the
  page, so the citing repository never observes the break.**
  - The state `diagram-fonts` and `diagram-flow` were in earlier, for the same reason: the gate set
    is written once as the prerequisites of `make all` and once as the steps of `ci.yml`, and nothing
    compared the two. **A Makefile comment claiming CI runs a target stays true-looking indefinitely
    while no check reads both files.**
  - `scripts/tests/test_ci_gate_parity.py` now fails when the sets diverge. It expands aggregate
    targets, so `lint` counts as covered by the six steps that run its parts, and it ignores
    comments — `ci.yml` contains the string `make all` inside one. The two exemptions, `markdown`
    and `secrets`, are named with the workflow covering each, and are asserted to still be part of
    `make all`, so a rename cannot leave a dead exemption excusing a real gap.
  - Verified in both directions: the test names all four against the previous `ci.yml`, and names
    `anchors` alone when that one step is removed again.
  - **A gate that exists and does not run is worse than an absent one, because the checklist credits
    it.** Reported by a sibling repository, which found the identical divergence in its own Makefile
    while implementing a hook that runs the gates.
- **A role token bounded on one side reported a country and missed the form that is normal in
  Japanese.** The list carried `SA\b`, and that one character produced a false positive and a miss
  at the same time: 「USA 市場の観点」 was reported, while 「（SA観点）」 was not. `\b` needs a
  non-word character, and Python counts CJK as a word character, so the particle-adjacent form never
  had a boundary to find.
  - **Checking the rest of the list found four more members of the same family**: `Lead` inside
    `Leadership`, `Admin` inside `Administration`, `Engineer` inside `Engineering`, and — the rule
    being case-insensitive — `SA` inside `Visa`. None names a person, so each was a heading the gate
    would have reddened for no reason. Fixing only the reported one would have repeated the lesson
    already recorded here, that one member of a family says nothing about the rest.
  - Every ASCII token is now bounded on both sides, with `s?` keeping the plural: `Engineers` names
    people and `Engineering` names a field, which is the same job-title-versus-field cut applied to
    word endings. The Japanese tokens stay unbounded, because an ASCII boundary around 担当 would
    block exactly the adjacent form this change exists to catch.
  - **`scripts/tests/test_cjk_word_boundaries.py` existed for this bug class and did not cover the
    rule that reintroduced it.** The role label now has a case there, and both directions are
    mutation-verified: restoring `SA\b` fails three cases, dropping `s?` fails two.
  - Reported by a sibling repository, whose own copy drew the job-title-versus-field line first —
    which is what made these false positives visible rather than acceptable.
- **The marker-width invariant asserted nothing.** `inert` and `load_bearing` were defined as
  `without <= with` and `without > with` — **exact complements**, so "both" could not occur and the
  assertion could not fail. **Proven, not reasoned: with `strip_markers` replaced by `return line`, it
  still passed.**
  - Restated in both directions over the corpus: **nothing counted survives removal, and nothing
    uncounted is removed** (by length, plus a direct check that code spans are untouched). Both
    directions fail when `strip_markers` is broken either way — 17 failures for one break, 1 for the
    other.
  - Reported by a sibling repository, which found the same weakness from the other side: **checking one
    direction is a partial check wearing the shape of an invariant**, since `neither` has its own harm —
    a marker never called inert and never load-bearing stays forever.
  - **It declined the corpus check for its own code, correctly.** One predicate means the relation holds
    structurally and a runtime check cannot fire. **This repository has a pair**, so the relation rides
    on two functions and a corpus check bites.
  - **And found its own limit immediately.** A mutation applying removal to the raw line **passes the
    corpus half** — no line in the tree carries both a code-span example and a counted marker. It is
    recorded as `must_pass` with that reason, and the crafted case carries the kill. Fifteen mutations.
- **"Is this a marker" was decided in three places, and a fourth disagreed with all of them.** Removal
  applied to the raw line while detection applied to the code-span-stripped one, so **a code-span
  example was removed although it was never a directive.** A width differing by one step produces a
  line that fails whether the marker stays or goes — the audit reports the violation without it, the
  budget reports an inert marker with it. **Each check correct alone; only the pair contradictory.**
  - `marker_categories()` and `strip_markers()` are now the single definition, paired so that whatever
    counts as a marker is what gets removed. **Extracted rather than aligned** — two copies get touched
    one at a time.
  - The selftest pins **the relationship, not examples**: "inert" and "load-bearing" never both hold,
    asserted over the whole corpus. A sibling reported that its own individual cases all passed for the
    entire period its equivalent contradiction existed.
  - **The extraction invalidated one mutation, as the sibling predicted.** The string it targeted moved
    into the new function and the harness reported `0 matches` — **unverifiable, not killed.** Re-pointed;
    fourteen mutations, all killed.
  - No contradictory line existed in the corpus. **The gate reported nothing** — this was found by
    applying a sibling's report to code, not by a failing check.
- **A marker inside a fenced block was still honoured as a directive.** A fence and a code span are
  one rule in two shapes — *this is code, not prose* — and only the code-span half was implemented.
  Both markers in that position sat in `CONTRIBUTING.md`, which documents the syntax, so **the
  documentation of the feature was exempting itself.**
  - Measured first: two markers, and **ignoring them produces no new finding.** 26 markers → 24.
  - Reported by a sibling repository, which found the identical split in its own heading detector,
    where a heading telling authors to add a marker went unreported. **The recorded rule was not
    missing; its scope was one step too narrow** — a different failure from forgetting to apply it,
    and the one that survives a review of "is the rule written down".
  - `FENCE` is imported rather than redefined. **Two definitions of "what is a marker" already
    disagreed once**, and the budget's fence-versus-inert asymmetry documented last release is now
    gone rather than explained.
  - Thirteen mutations, all killed.
  - **Not applicable here: reporting the processed line instead of the original.** The sibling hit
    that as a by-product; this audit prints `path:line` and category only, never the line text.
- **The workflow-observability guard shipped inert.** `git diff` ran with the inherited working
  directory; a hook process does not start inside the repository, git failed there, and **the empty
  result read as "no unobserved workflow was touched"** — a silent pass on every merge. It now takes
  the repository root from `__file__`.
  - Tested from inside the repository, where it worked. **The same mistake a sibling reported about a
    local pass versus a hosted runner**, one layer down: not a different machine, a different
    directory.
  - **The first test of the fix did not discriminate.** It compared the list from outside against the
    list from inside, and on a branch touching no workflow both are empty. The assertion is now on the
    `cwd` git is given, verified by removing the fix and watching it fail.
- **A mutation that skipped *after* being applied was reported as "not discriminated".** The skip
  guard existed only for the clean copy. In CI the clean run spent the API allowance, the mutated run
  was rate-limited, and the harness turned that into a **red gate about someone else's quota on a pull
  request that touched none of this.**
  - **"Not run" cannot be read as "did not detect" any more than as "detected".** Both directions now
    skip with the reason named, which is the rule this harness already applied to the clean copy.
- **A line that merely mentioned an allow marker in prose was honoured as one, and so was a marker
  shown inside a code span.** Every line documenting the markers exempted itself, and **appending a
  code-span marker to any sentence silenced the detector on that line.** The marker now requires the
  HTML comment wrapper, and code spans are stripped before markers are extracted — findings still
  match the original line, so a forbidden term inside a code span is still reported.
  - Measured before changing anything: one line in the tree relied on the loose form, and **no new
    finding appears.**
  - The loud half of the same defect was in the budget: **prose about a marker was counted as a
    marker**, so writing about one could fail `make allow-budget` with nothing wrong.
- **56 markers suppressed nothing, and an inert marker is not merely useless — it is headroom.** The
  line is exempt today and silently exempt for a real violation tomorrow. Most sat on `Amazon FSx`,
  which the detector already accepts as the service name. `make allow-budget` now reports them.
  **81 markers → 28; 42 entries → 24, with the audit still clean**, which is what proves they
  suppressed nothing.
  - The predicate is **"ignoring the marker increases the report"**, not "the report is unchanged".
    Reported by a sibling repository, which implemented the second form first: it finds only markers
    that suppress nothing and **misses one that invents a finding.** A rule written to hunt quiet
    failures will not look for loud ones. Pinned as a truth table, and a mutation restoring `!=` is
    killed. **Twelve mutations.**
  - **The bulk removal damaged three files in ways no gate catches**: `CONTRIBUTING.md` documents the
    syntax inside a fence, and `AGENTS.md` inside code spans where deletion left empty backticks —
    valid markdown. Both restored; the check now excludes fences and uses the audit's own extraction.

- **"Add one" had no unit, and the unit had already been shown to matter two sections earlier.**
  `docs/ja/domains/block-storage/notes/paths-are-the-failover-mechanism.md` told the reader to add one
  to the divided figure. **`nr_sessions` is per node and the SVM has a LIF on both**, so a bare "+1"
  is either twice the intent or not settable: paths move in even steps only. The instruction now
  names `nr_sessions` and states that paths increase by two. Reported by a sibling repository, which
  pointed out that the ambiguity this note resolves for "8 sessions" had returned in its own advice.
- **A probe whose firing has more than one meaning is now labelled as such.** `500〜592 MB/s に収まる`
  cites a range whose ends come from three single-connection rows, so **a fourth row moves it** — the
  gate cannot tell an added row from a withdrawn claim, and **repairing the prose automatically would
  record an extension as a retraction.** That probe is now recorded as a "re-read the section" signal,
  and the two probes on the same file that cite claims without a range keep the retraction-detection
  role. Keeping only one of the two was rejected: one cannot detect a retraction, the other cannot
  notice a widened range.
- **Prose enumerating a gate's contents drifted from the gate, and a sibling read the prose as the
  implementation.** An issue proposing the division of labour listed seven probe strings; two were
  later replaced, and the enumeration then described a gate that no longer existed. **The sibling
  reported one string as broken — it had never been registered at all.** The rule is now recorded:
  telling another repository what a gate checks is **a one-line reference to the registration table,
  never a copy of its contents**, and a failure is read from the registration rather than from a
  description of it.

- **Both external checks reported "the server did not answer" as "the link is broken".** A 5xx, a
  timeout, and a DNS failure all became a failure, so a run could fail over someone else's outage —
  and **a check that is wrong when nothing is wrong stops being read.**
  - `check_links.py` marks those verdicts `?` and does not fail on them. `check_cross_repo.py
    --external` now fails only on **404**, which is the case that means the cited file moved.
  - **Returning "fine" was rejected as the worse direction**: a permanently unreachable URL would
    then look verified. A sibling repository measured exactly that shape — github.com's HTML endpoint
    returns **504 persistently** for particular repositories on a hosted runner while the REST API
    answers immediately, and it had read a local pass as evidence about the runner.
  - This repository's blocking path asks `api.github.com` and `raw.githubusercontent.com`, so that
    504 does not reach it. **The category error was here regardless of that.**
  - The residual limit is recorded, not fixed: a citation undetermined every week looks the same as
    one that passes.

- **`pr-verify`'s stale-head guard was written in the source and enforced where no test could reach
  it.** The decision lived inside `main()`, so its tests asserted that the source *contained*
  `if local and local != head:` and `return 1`. **That cannot tell a behaviour from its spelling** —
  renaming a local would have failed them, and changing the behaviour while keeping the text would
  have passed. A mutation kills such a test trivially and says nothing.
  - `head_verdict()` is now a pure function. **Four source assertions became a five-row truth table**,
    including the two rows that were never exercised: an unknown local head must not invent a
    mismatch, and a detached HEAD has nothing to compare.
  - **Two mutations became possible**, and both are killed: dropping the stale verdict, and unscoping
    the comparison from the branch. Eight mutations total.
  - Reported by a sibling repository, which named the missing axis: **a prohibition is enforceable
    only if the code enforcing it can be reached by a test, and the fix is extracting a function
    rather than moving a comment.** It found the same shape in a rule that kept a baseline list
    shrink-only, enforced inside `main()` and verified once by hand.

- **A premise was transcribed after declining to transcribe the claim built on it.** The note said the
  parameters apply "because the volume is a NAS volume" — which presupposes a protocol restriction that
  **no source supports.** The sibling that reported it has withdrawn it: the wording came from a
  search-result snippet of a model document that cannot be opened, and **a snippet is not a source.**
  Confirmed here by re-reading both CLI pages — `show` (9.17.1) and `modify` (9.16.1) — where no
  protocol restriction appears. The note now says the restriction itself is unconfirmed, and that what
  is unknown is whether the counters see operations arriving over S3.
- **There are two always-enabled detection paths, not one.** The reference states that detection based
  on **file-level** high entropy is always enabled and independent of the volume-level parameter, in
  addition to the combined extension-and-entropy method already recorded.
  - **The consequence runs both ways, and the second direction constrains the measurement above.**
    Setting a parameter to `false` does not make an event unseen. And **a non-detection cannot be
    attributed to any particular parameter**, because the always-on paths run alongside. What the cases
    support is "no verdict emerged from this set of inputs within thirty minutes" — not "the rename
    input did not fire".
- **A clearer wording for the extension threshold**, from the `modify` page: "number of files observed
  with a new file extension not seen before". **It is a file count**, which is the misreading this note
  made and corrected, stated unambiguously at the source.

- **An ambiguous sentence was read one way and the reading was written as fact.** `for this duration`
  admits "within that period" and "sustained across that period", and the note asserted the second by
  concluding the input could not be exercised. **Under the first reading the condition was met** — a
  thousand files in seconds is inside 48 hours — and non-detection becomes a question of evaluation
  lag, which the measured 10-minute delay in `attack_probability` keeps alive.
  - Both readings are now stated with what each implies, and **neither is chosen**. What the case
    supports is only that it cannot settle the threshold question. **Writing "could not be exercised"
    sends an undetermined interpretation downstream as a determined one.**
  - **The retest design avoids needing the answer**: write for longer than `-duration-in-hours` and
    observe for longer still, so **either reading is satisfied**. Convergent with a sibling's plan, so
    results can be compared whichever side runs it.
- **The parameter table was presented as the set of detection inputs; it is the set of toggleable
  ones.** The same reference states that detection combining file extension and entropy is **always
  enabled and does not depend on these parameters**.

### Added

- **The clone measurement note records one run that creates a clone from a named snapshot through the Amazon FSx API, and the route note uses it (Japanese).** On 2027-01-01 (`ap-northeast-1`, first-generation `SINGLE_AZ_1`, one disposable 2 GiB parent volume), `CreateVolume` with `CloneConfiguration` (`ParentVolumeId` and the `SnapshotId` of the snapshot the default policy had taken) succeeded; the volume was `CREATED` after 54.4 seconds and an access point attached right after was `AVAILABLE` after 73.7 seconds. `describe-snapshots` also listed snapshots taken by the policy, by SnapMirror, by incident response and by ARP, each with a `fsvolsnap-` ID. The clone's `describe-volumes` showed the `CloneConfiguration` key with a null value. Creating a clone from an ARP snapshot was not run, and the route note lists the condition.
- **A new note compares the four ways to create a FlexClone and says where to start by workload; eleven existing pages stop describing the ONTAP CLI and REST API as the only way (Japanese; English where the English page existed).** `flexclone-creation-routes-and-workloads.md` covers the Amazon FSx console, the AWS CLI and API (`CloneConfiguration` in `CreateVolume`), AWS CloudFormation (`AWS::FSx::Volume`) and the ONTAP CLI and REST API, read from the AWS documentation on 2027-01-01. The FlexClone row of the data-access note, the IaC-boundary note (JA and EN), the dataset-branch misconception row, the LUN-copy table, the route table of the SnapMirror, snapshot and clone note, the data-protection comparison, the reproducible-research note (JA and EN), and the where-a-setting-is-created decision tree (new row and node) now say that a clone can be created from the AWS side since 2026-11-23, and that a clone created through ONTAP takes time to appear in the Amazon FSx API. Three procedures that keep the ONTAP CLI or REST example (LUN database, protocol change, AI verification snippet) gain a pointer. The workload entry map, the industry resource map, the data-protection README and the recent-updates table link the new note. CI/CD rows say that the Step Functions integration with Amazon FSx did not accept `CloneConfiguration` on 2026-11-29, as the Serverless Patterns record states.
- **A reference for choosing by cyber resilience requirement (Japanese only).** `cyber-resilience-fit-conditions.md` takes six inputs (data form, who must not delete, retention and irreversibility, isolation, deletion requests, RTO/RPO) and returns a first candidate. S3 Object Lock comes first for object data that needs only the S3 API; FSx for ONTAP, its S3 Access Points and the AWS Backup logically air-gapped vault each appear with their limits, a date and a tier per row. It also lists what must not be used as grounds.
- **A new note records that server-side copy from an S3 Access Point to a general purpose bucket returned 403 AccessDenied on 2026-12-21, and five existing notes point to it (Japanese only).** `access-point-to-bucket-copy-denied.md` states the nine conditions tried (`CopyObject` and `UploadPartCopy`, Internet and VPC origin, UNIX and Windows file system users, `ap-northeast-1`, first-generation `SINGLE_AZ_1`, ONTAP 9.19.1P4D3), the CloudTrail pattern (an internal `GetObject` with `invokedBy` set to `AWS Internal` is denied), that an ONTAP audit on an NTFS volume records nothing for the denied copy while the copy inside one Access Point is recorded, the earlier successes in CloudTrail (2026-12-06 and 2026-12-08), and that `GetObject` followed by `PutObject` matched on SHA-256. The cause and the date it changes are not stated, and no vendor reply is cited. The server-side copy use-case, S3 Files bridge, archive, constraints and test-environment notes each gain a dated pointer; the module README gains a question row.
- **The FSx for ONTAP tiering and retrieval measurement note (Japanese) and its chart state the Auto control's conditions instead of attributing the result to the 50% SSD threshold.** The Auto volume had a two-day cooling period and was observed 24 hours after the write; by the documented behaviour it was not due to move (data tiers 24 to 48 hours after the cooling period) and SSD use of 6.7% also kept Auto from tiering. The note now says the measurement did not test Auto's movement and that the read tests used volumes moved to the capacity pool with All and then switched to Auto.
- **The file-storage tiering cost comparison and the EFS and FSx for ONTAP selection guide (JA and EN) size FSx for ONTAP SSD for file metadata (3% of the data), and the sample patterns are one table per pattern with 10 and 100 TiB, Multi-AZ and Single-AZ side by side.** The AWS guide says metadata stays on SSD and is 1 to 3% of the data for files of 32 KB or more; the earlier estimates left it out. With it, FSx for ONTAP rises by about $115 a month at 10 TiB with 20% hot data, so on Multi-AZ EFS is lower at 20% hot data and in pattern A (NFS reference), while B and the Single-AZ results keep their order. The separate 100 TiB, Single-AZ and storage-efficiency tables are merged into the per-pattern table, two bar charts are added (monthly cost per pattern, and read times for the six cold-read operations), and the monthly-cost and cold-share charts are regenerated. The SSD space ONTAP reserves for itself (up to 16%) is still not included.
- **The file-storage tiering cost comparison and the EFS and FSx for ONTAP selection guide (JA and EN) add Single-AZ (One Zone for EFS) values next to every Multi-AZ estimate.** Two subsections give the general 10 TiB estimate, the cold-share table and patterns A to D at 10 and 100 TiB as Multi-AZ / Single-AZ pairs, with Tokyo Price List values retrieved 2026-12-29. FSx for ONTAP and FSx for Windows roughly halve on Single-AZ, while EFS One Zone lowers only storage, so FSx for ONTAP is lower than EFS in every pattern except C. EFS One Zone has no Archive and a fixed 3 GiBps read quota, which pattern D at 100 TiB exceeds. The 'not measured' list no longer names second-generation FSx for ONTAP or Single-AZ FSx for Windows.
- **The general 10 TiB monthly estimate in the file-storage tiering cost comparison and in the EFS and FSx for ONTAP selection guide (JA and EN) now writes 2 TiB a month instead of 0.2 TiB, the same as sample pattern A.** The EFS rows rise by about $129 (the $0.07 per GB write charge): configuration B goes from about $1,243 to about $1,372, so at 20% hot data first-generation FSx for ONTAP (about $1,351) is now slightly lower. The read volume at which EFS passes FSx for ONTAP in configuration A falls from about 8.5 TiB to about 5.0 TiB a month (first generation) and from about 33 TiB to about 30 TiB (second generation). The S3 reference rows, the capacity pool request table for tiering policy `All`, and the monthly-cost and cold-share charts are updated to match. Capacity pool request charges for the writes (about $2 a month) are listed as excluded.
- **New note on reading the same files over SMB, S3 Access Points and S3 Standard from one Windows client (Japanese only), with the measurement harness in `examples/smb-s3-read/`.** Tokyo, first-generation Single-AZ 128 MBps, one m6i.xlarge client, 2026-12-28, three repeats per cell. At concurrency 1 the first-read p50 was 6.2 to 13.6 ms over SMB (the read includes open and close), 40.8 to 49.9 ms over S3 Access Points and 34.9 to 77.7 ms from S3 Standard. SMB 8 KiB and 64 KiB cells at concurrency 32 and above are excluded from the comparison: the harness control met its pass condition in 2 of 4 pairs. The note also records why a first run on another SVM could measure only S3 (an existing ONTAP S3 server made the access point attachment fail; an existing FPolicy blocked file creation over SMB). Links from the performance READMEs, `llms.txt`, the iOS Files app note, the tiering cost comparison and four `S3-Burst-on-ONTAP-Files` records (cross-repo index and probe contract); the note path is registered path-only in `tools/check_anchor_contract.py`.
- **Sample patterns A and B in the file-storage tiering cost comparison (JA and EN) now write 2 TiB a month instead of 0.2 TiB, and a new subsection shows A at 0.2, 2, 6 and 10 TiB of writes.** The new value is the amount produced if the often-read 2 TiB were saved again once a month; no AWS document gives a general reference value, so it is stated as a placeholder. EFS Elastic bills $0.07 per GB written while FSx for ONTAP and FSx for Windows do not bill by write volume, so the EFS reference row passes FSx for ONTAP above about 1.7 TiB a month. The subsection also lists the documented EFS charges that grow with writes: metadata operations, the 32 KiB and 4 KiB metering minimums, EFS Replication and IA writes.
- **Sample pattern A (department file share) in the file-storage tiering cost comparison (JA and EN) now compares FSx for ONTAP with FSx for Windows, and keeps EFS only as a reference for NFS clients.** Office documents, PDFs and mail in a department share are opened by Windows clients over SMB, and the EFS quotas page states that use from Microsoft Windows isn't supported. Without storage-efficiency savings FSx for Windows on HDD is the lowest at 10 and 100 TiB; a new subsection applies AWS's documented typical savings (65% for FSx for ONTAP, 50% for FSx for Windows), under which FSx for ONTAP is the lowest. The 100 TiB FSx for Windows rows use two file systems because one holds up to 64 TiB. The savings rates are documented values, not measured on the test corpus.
- **The file-storage tiering cost comparison (JA and EN) scales the four sample patterns from 10 TiB to 100 TiB, with reads, writes and peak demand multiplied by 10.** FSx for ONTAP throughput capacity is chosen per peak demand: first-generation Multi-AZ up to 2,048 MBps in Tokyo, second-generation Multi-AZ at 6,144 MBps for the 5,120 MBps pattern. EFS uses Elastic where the 5,120 MiBps peak exceeds the default Provisioned quota. Only the large-file pattern changes which option costs less. SSD IOPS above the included level are not counted.
- **The file-storage tiering cost comparison (JA and EN) adds monthly costs for four sample patterns that combine storage, throughput billing and access to cold data, and the EFS measurement note lists the industries and uses behind its 19 file types.** The patterns are a department file share, full reads for analytics and RAG, mostly storage, and large files read at up to 512 MBps; each compares EFS (Elastic, Archive or Provisioned where it changes the result) with first-generation Multi-AZ FSx for ONTAP, with a per-item breakdown and the read time of a full 10 TiB read at 128 and 512 MBps. The figures are derived from the Tokyo Price List values retrieved 2026-12-28, not invoices.
- **The file-storage tiering cost comparison (JA and EN) adds throughput and IOPS billing, and the tiering use-case reference (JA and EN) adds the ways to use data stored on Amazon EFS with AI and analytics services.** The cost section sets EFS Elastic (reads $0.04, writes $0.07 per GB), Provisioned ($7.20 per MiBps-month) and Bursting against FSx for ONTAP throughput capacity (first-generation Multi-AZ $1.511 per MBps-month), with Tokyo Price List values retrieved 2026-12-28, a monthly-volume table, and the EFS Bursting baseline that counts only data in Standard. The EFS section states that EFS has no S3 API access to its files and lists four approaches with their costs: services that mount EFS, a DataSync copy to S3, moving the source of truth to S3 and using S3 Files, and a Bedrock Knowledge Bases custom connector. The reference also says what a read moves back to the fast tier instead of how data 'comes back'.
- **A performance note sets EFS IA and Archive, the FSx for ONTAP capacity pool and S3 Standard side by side on the same seven read patterns, and lists which of the repository's five tiering measurements can be compared.** The EFS and FSx for ONTAP values are the existing 2026-12-25/26 measurement (one t3.micro client, one corpus, one script). S3 Standard was measured on 2026-12-28 with the same generators, the same client type and the script translated to GetObject, HeadObject and ListObjectsV2 (three repetitions; bytes read equal for all seven). The order changes by pattern, e.g. an 8 MiB CSV read took 155.7-158.3 ms on EFS, 281.1 ms on S3 Standard and 810.2 ms on FSx for ONTAP, and 500 small files 22.4 ms per file on FSx for ONTAP, 37.8 ms on S3 Standard and 42.9-44.5 ms on EFS. The EFS and FSx for ONTAP measurement notes, the local-cache note, the tiering use-case reference (JA and EN), the performance module hubs and llms.txt point to it.
- **A reference page on where tiering is used and what it connects to** ([JA](docs/ja/reference/comparison/tiering-use-cases-and-integrations.md), [EN](docs/en/reference/comparison/tiering-use-cases-and-integrations.md)), with a figure. It covers on-premises ONTAP, new and existing FSx for ONTAP users, Amazon EFS, and the AWS services reachable through S3 Access Points, from sources read in full on 2026-12-26. Case figures are quoted, not reproduced. The tiering local-cache note now records the 2026-12-27 CloudWatch recheck of the 2026-12-25 operations (six of seven had capacity pool reads) and where the 2026-12-26 records are kept.

- **A new note, `layered-latency-triage-with-ontap-statistics.md` (Japanese only), shows how to split a slow volume's latency with `qos statistics volume latency show`.** Tier `documented`, from NetApp and AWS pages read on 2026-12-27. It explains Disk, Cloud (capacity pool), QoS Max and QoS Min, and quotes only NetApp's definitions for the rest. The commands ran read-only as `fsxadmin` on a Tokyo test file system, once each, while idle; the values say nothing about latency under load.
- **A new note, `snapshot-reclaimable-space-autodelete-and-visibility.md` (Japanese only), covers the space a Snapshot delete gives back, autodelete, and `.snapshot` visibility.** Tier `documented`, from AWS and NetApp pages read on 2026-12-27. `volume snapshot compute-reclaimable` shows the space before deletion. The autodelete `volume` trigger starts when Snapshots exceed their reserve and usage reaches a threshold (85 to 98%). In `volume snapshot policy show`, the Retention Period column is a SnapLock retention period; with snapshot locking, it blocks deleting Snapshots within it.
- **A new note, `snapmirror-keeps-source-savings-and-has-two-throttles.md` (Japanese only), covers SnapMirror's deduplication and compression savings and its two bandwidth limits.** Tier `documented`, from pages read on 2026-12-27. A DP (data protection, read-only) destination keeps the source's savings, except post-process compression under tiering policy `All`. One limit is per relationship; the global throttle applies per node. Both take KB/s. `options -option-name replication.throttle.enable` returned no entry on a Tokyo test file system (read only, once).
- **A note on storage efficiency defaults and the console's Enabled and Disabled (Japanese only).** Per AWS documentation, the console reports Enabled only when the ONTAP volume settings match four settings. On one Tokyo test file system, an Enabled volume had post-process compression off, and the AWS ONTAP CLI procedure sets it on. Volumes changed through ONTAP or moved from on premises report Disabled. The note gives restore steps.
- **A new migration note (Japanese only) explains why a large migration into tiering policy `All` stalls.** New data is written to the SSD tier first and tiered in the background. When data arrives faster than it is tiered, the SSD tier fills. AWS documents 80% SSD use as the ceiling, 90% as the point where cold reads stop returning to SSD, and 98% as the point where tiering stops and writes fail. A 2023 NetApp document gives four responses.
- **A note records one observation on a tiering policy `All` volume and how to tell where reads come from (Japanese only).** On 2026-12-26 (Tokyo, first-generation Single-AZ, 128 MBps, ONTAP 9.19.1P4D3), `CapacityPoolReadOperations` stayed at 0 over more than 7 hours of reads. The reads came from SSD blocks or the file server's memory cache, and the note could not tell which. It gives two ways to check: the CloudWatch metric, and `statistics show-periodic` at advanced privilege.

- **A new note, `smb-server-options-for-throughput-and-mac-clients.md` (Japanese only), lists the ONTAP-side SMB settings to read when SMB throughput is low.** Tier `documented`, from NetApp, AWS and Apple pages read on 2026-12-27 and a 2023 NetApp deck. It covers Large MTU, Multichannel and credits; `-max-mpx` applies only to SMB 1.0. A read-only check on a Tokyo test file system (ONTAP 9.19.1P4D3, one SVM) matched the documented defaults except the SMB credits setting (512 against 128). No setting was changed.
- **A note on what NFS and SMB clients see during a failover (Japanese only, tier `documented`).** AWS says failover is transparent to both. NetApp's 2023 Tech Deep Dive deck (page 414) says NFS I/O stalls and SMB returns errors. The note keeps both. On one test file system, NFSv4 lease read 30 seconds on six SVMs and grace read 60 on five and 45 on one; NetApp's documented default is 45. No failover test was run.
- **A note on per-qtree Quota setup and EMS events (Japanese only, tier `documented`).** Setup runs policy, assignment, rules, `volume quota on`, then `volume quota report`. NetApp's documentation says which changes need `volume quota resize` and which need re-initialization. A 2023 NetApp deck says that, as of August 2022 (ONTAP 9.10.1), Quota threshold crossings on FSx for ONTAP could not be detected through EMS. The ONTAP 9.19.1P4D3 test file system's catalog (one read) listed both soft-limit events but only two hard-limit events, both for tree quotas. Delivery was not tested.
- **A note on splitting volumes, FlexGroup, and the volume logical data limit (Japanese only, tier `documented`).** It lists the separate size, file-count, volume-count and `logical-data-limit` limits and compares splitting with a FlexGroup without ranking them. One read-only observation on ONTAP 9.19.1P4D3 (2026-12-27): FlexVol 1.25PB, two-constituent FlexGroup 2.50PB, one DP volume (a data protection destination) 4KB. A 2023 NetApp deck says 640 TB; a NetApp KB shows both values in ONTAP 9 output examples without naming a version, so the cause is not known.
- **A security-governance note on the two administration endpoints and on listing the commands a role can run (Japanese only).** `fsxadmin` and `vsadmin` connect to different endpoints. Read-only checks (ONTAP 9.19.1P4D3, 2026-12-27, one run each): the `fsxadmin` role list has 498 rows, 415 allowing access and 83 none, including `vserver context`. Running it once on one SVM switched the prompt without a password; NetApp's reference lists no password argument. SVMs without a `vsadmin` password were not tried. Tier `documented`.
- **A note on what ONTAP `df`, `volume show-footprint` and logical space reporting each count (Japanese only).** It maps each capacity question to a command and explains the rows of `volume show-footprint` from NetApp's CLI reference. Logical space reporting and enforcement are off by default: on 2026-12-27, 8 online read-write volumes showed `false` for both, and 3 offline volumes showed no value (ONTAP 9.19.1P4D3, first-generation file system). The 2023 NetApp deck's examples stay separate from current statements. Tier `documented`.
- **Measurement charts now state their setup, and the tiering None note shows how values change with throughput capacity and test length.** Each chart caption names the file system generation, tiering policy or SSD/HDD, throughput capacity, test length and repeat count. A new table puts the same FSx for ONTAP (`None`) tests measured at 512 MBps for 300 seconds next to 256 MBps for 60 seconds: 80 files gave 4,636 and 46,416 IOPS, and one file at queue depth 32 gave 77,912 and 4,154 IOPS. Which of capacity, length and repeats caused it is listed as not separated. One overview chart compares five representative tests across the four configurations.
- **A verified note measures FSx for ONTAP tiering policy `None` against FSx for Windows SSD on the same 21 tests, and a design sketch shows per-volume tiering policies in one file system (JA, with the comparison updated in JA and EN).** On the same day at 256 MBps, `None` gave 16,394 IOPS on 4 KiB random writes and 46,416 on 80 files against 3,112 and 3,124 on SSD, and showed no drop right after a write-back write (4,345 IOPS against 923). Five charts, one new diagram (`fsx-tiering-per-volume`) and the monthly-cost chart gain a `None` bar. Tiering policy `Auto` on SMB and a file system that holds all three policies at once are listed as not measured.
- **Two verified notes record how Amazon EFS and FSx for ONTAP tiering behaved when measured in Tokyo, with four charts.** On EFS, data moved to IA and Archive about 24 hours after a write, the first byte took 78 to 119 ms against about 3 ms from Standard, return on first access moved the whole file even for a 1 MiB read, a 64 KiB append moved the whole file to Standard, and files under 128 KiB were stored as 128 KiB (3.70 GB became 12.26 GB). On FSx for ONTAP, tiering policy All moved about 96% to the capacity pool right after the write, Auto with the default retrieval policy returned only the blocks read, promote cannot be set with Auto, and a volume with the on-read policy cannot be changed to All although the Amazon FSx API reports success. Each result is one or two runs, and the notes list what was not measured. The tiering comparisons now link to them.
- **A comparison of Amazon EFS and FSx for ONTAP covers what remains after protocols are settled (JA and EN).** It adds data freshness (DataSync schedules of at most once an hour, S3 Files, S3 Access Points), connection points to AI and analytics services, recovery points and restore granularity, tamper resistance, and billing units and tiering with Tokyo Region unit prices read on 2026-12-25, and says which criteria came from official comparisons and which it added. Monthly amounts are derived from unit prices, and no recovery time was measured.
- **A comparison of tiering and cost covers Amazon EFS, FSx for ONTAP, and FSx for Windows (JA and EN), and a verified note measures tiering policy `All` and FSx for Windows HDD against SSD.** FSx for Windows has no tiering, so its monthly cost does not move with the cold share; the document shows a 10 TiB estimate and how it moves with the cold share (Tokyo prices, 2026-12-22 version). The note ran the same 21 DiskSpd tests on 2026-12-25: tiering policy `All` gave a median latency of 25 to 30 ms at queue depth 4 and up, and HDD stopped at about 160 IOPS. Each condition is one run.
- **Measurement charts (bar, stacked bar, line) now sit above the measured tables in 8 documents, generated from JSON specs.** `tools/build_charts.py` writes SVG (light and dark, JA and EN) and PNG for blogs; `make charts-check`, part of `make all`, fails when a plotted value is missing from the table it summarizes. First set: tiering and cost, tiering policy All and HDD against SSD, multi-AZ block latency, write visibility, single-connection throughput, single-file I/O. The tables are unchanged.
- **Four notes record what the FSLogix, DFS and VDI comparison in `examples/vdi-fslogix/` found.** Client access: DFS-R could not add an FSx for ONTAP SVM or an FSx for Windows Multi-AZ file system to a replication group, and FSLogix containers on continuously available shares saw no I/O error across a 30-second disconnect and a file-server switch. Performance: SMB encryption and signing changed file I/O by at most 7% under this load, with different defaults on the two services, and the value of single-file I/O depends on the number of files and on how the previous write was cached, so the measurement order is part of the conditions. Each note links its record in `examples/vdi-fslogix/docs/` and states the environment. Japanese only.
- **`examples/vdi-fslogix/` now carries the results of the comparison:** the final report, the test matrix with every result, the DiskSpd results, the findings (F-001 to F-029), the documentation survey, the test plan, the cost estimate with the tag-based actual cost, and the VDI product scenarios. The scripts the results cite (DataSync, robocopy, DFS-R and alias checks, the documentation search, the cost model) moved with them. Run logs stay private because they hold resource IDs; questions prepared for the vendor and a critique of a published case blog were left out.
- **`examples/vdi-fslogix/` builds the FSx for ONTAP and FSx for Windows comparison for FSLogix, DFS and VDI in your own account.** Six CloudFormation templates, the setup and test scripts (build, logon and restore, failover, DiskSpd, throughput change, teardown), and four guides (build steps, architecture, prerequisites, RDS user-based licensing). First built on 2026-12-12 in `ap-northeast-1`; the README states what was run and what was not, and which three changes were made when the files moved here. Results and the measurement plan move in a later change.
- **The migration playbook records the SMB copy of 1,101 items from FSx for Windows to FSx for ONTAP with DataSync and robocopy.** One run each on 2026-12-12 (`ap-northeast-1`, first-generation `MULTI_AZ_1`, ONTAP 9.19.1P4D3). DataSync `NONE` replaced owner and DACL, `OWNER_DACL` dropped the SACL, `OWNER_DACL_SACL` kept everything, and `robocopy /COPYALL /DCOPY:DAT /B` matched on every item. Pinning the DataSync SMB version to `SMB3` failed with `mount error(95)`; `AUTOMATIC` worked. The measurement came from the local VDI validation project; its raw logs contain resource IDs and stay private.
- **The migration playbook now has measured behavior of rsync, robocopy and AWS DataSync (NFS) against FSx for ONTAP.** Each tool was run once on a first-generation file system (ONTAP 9.19.1P4D3, `ap-northeast-1`, 2026-12-22). `rsync -a` keeps owner, mode and mtime but not hard links, and `-aAXH` exits 23 on NFS v4.1 because POSIX ACLs and extended attributes cannot be set. `robocopy /COPYALL` needed the copy account in the SVM's `BUILTIN\Backup Operators` plus `/B`; without them it copied nothing and exited 0. DataSync accepted NFS v3 locations only. DataSync over SMB, SACLs and NFS v4.2 extended attributes were not run. The migration decision tree, the ACL preservation note and `llms.txt` point to it.
- **The S3 Access Point constraints note gains four client-tool results.** `aws s3 cp --no-overwrite` fails with `NotImplemented` because it sends `If-None-Match`. Incomplete multipart parts count toward file system usage, not volume usage, and `CompleteMultipartUpload` can fail on low free space (one observation, no control). `rclone check` can report `0 differences` without comparing content. rclone and s5cmd defaults meet the storage-class and copy-size rules. Six rows in the cross-repo index register the cited records.
- **The path-count note (JA and EN) now records what the third block-performance blog article no longer carries: a table of the three articles by reader, the response times derived for three sequential-read values, and the note that the size of one read depends on the workload.** The response times (about 397, 150 and 937 ms for 1,288.87, 3,407.60 and 546.02 MB/s) are marked derived: 512 threads divided by IOPS, where IOPS equals the MB/s figure because each read is 1 MiB; the cited results record the check of that identity (216.6 ms derived against 216.588 ms measured). The 88 and 11.7 KiB read sizes are in the cited results; the 4 to 5 KiB figure for random reads is recorded as a statement in the 2026-09-30 article with no record kept. The article's figure caption is not copied because the figure is not in this repository. No tier changed and no heading was renamed.
- **Details that three more rewritten blog articles no longer carry now have a home in the Hub, with no tier change and no heading renamed.** A new note, `cross-region-backup-copy-cost-model-and-recovery-details.md` (Japanese only, tier `documented`, linked from the data-protection README, `llms.txt`, a reachability question and the existing backup-copy note), records the arithmetic behind the backup-copy cost comparison with the unit prices and the date each was read (2026-08-29, derived values marked as such and not billed amounts), the crossover formula (about 4.8 TB), the restore-time estimates from the published rates (1 to 50 TB, not measured), the transfer-fee SKUs, the commands, the two IAM policy examples, a CloudFormation template that was never deployed, the RTO worksheet, validation plan, recovery runbook skeleton, error triage, product evaluation axes, a mini glossary, and the two dated, unreconciled statements about the `aws/backup` vault key. The note states why prices appear in it although the backup-copy note carries none, and marks the `CopyBackup` transfer fee as unconfirmed. An unsupported "about 1.9 times" figure in the original command walkthrough was replaced by the 3.4 times that the cost section computes. The S3 Files and Access Points copy note (`s3-files-and-access-points-bridged-by-copy.md`) gains the simultaneous-start method of the client-count test, the reading of the one 60-second window (two official pages in different words), the metadata-billing control (about 2.0 operations per 64 KiB object), the ten monthly-cost cells' summed "requests etc." and metadata-billing values (derived), the 2026-10-16 Price List re-read record (10 items, PUT prices excluded), the "how to measure" and "what you will not know" columns of the unmeasured items, and the official statement read on 2026-12-22 that on-premises and other-Region clients are not supported. Two rows were added to `cross-repo-index.md` for it. The SnapMirror, snapshot and clone use-case note gains the FlexClone section (use cases, comparison with pinning the application data to one volume, and how to choose), with two statements corrected by the 2026-12-22 reading: the AWS volume-creation API now lists `CloneConfiguration`, and the volume-count limit page now includes third-generation file systems. The glossary gains `CopyBackup` and junction path. Measurements that belong to the Spoke repositories (the AWS Transform minute-gap analysis, cost helpers, the AIMF phase 3 output, the AWSSDK.S3 version, the 1,769 MB Lambda memory, figure alt texts) were not copied here.
- **The Azure NetApp Files entrances note is now listed in `llms.txt`, answered by a reachability question, and linked from the file and protocol resource map (JA and EN).** A reader asking which FSx for ONTAP features are similar to the Azure NetApp Files object REST API, cache volumes and Blob access points now reaches the note from `llms.txt` in 1 hop (signposted). The resource map keeps its scope and points to the note in one added sentence. The English `data-utilization` README is unchanged because its questions 7 to 16 and 18 have no English translation yet, and the cross-cloud note has no row there either.
- **`make llms-length` keeps `llms.txt` entries within 1,000 characters and records the 18 entries that are longer.** Agents and crawlers that truncate long entries miss an answer placed late in a line. The gate fails on a new long entry and on a listed entry that grows, and also on one that shrinks until `python3 tools/check_llms_length.py --write` ratchets the record down. The 64,000-byte file budget only warns for now (the file is 80,027 bytes). Shortening the existing entries is separate work.
- **Details that three more rewritten blog articles no longer carry (the 12,000-character budget) now have a home in existing notes, with no tier change and no heading renamed.** The archive notes page (`archive-use-cases-and-integrations.md`, Japanese only) gains the four estimates of the approval validity for a restore wait (27.5 and 242.5 hours at `MapConcurrency` 1, 12.5 and 48.5 hours when the wait is made once; calculated from the AWS typical times, not measured), a section on the `DataReadBytes` unit and the `NetworkThroughputUtilization` definition (with the AWS metrics page read on 2026-12-21), the `DataWriteBytes` reading that is not confirmed, and why 113% and about 286 MB/s cannot be compared (72 MB/s was 58%, so the same denominator gives about 230%, calculated). A second section records the same-key 17 B write during a restore wait, the `olderThanDays` rewrite from 0 to 999, the `ATIME` selections (8 selections in 4 runs, each 3 files), the SnapMirror `MirrorAllSnapshots` measurement with the NetApp retention statement, the note that the first-removal procedure was derived and not run, and the single check that the `delete` function does not report a removed chain head. The access-point authorization note (Japanese and English) gains why the name `delete` is historical, that `CopyObject` without `versionId` copies the current version (API reference read on 2026-12-21), the NetApp statement that a workgroup CIFS server supports only NTLM (and that the page has no procedure for adding a local user to an ACL), the objects-per-minute figures of the 1,000-object ingests (26.5, 98.8, 99.7; calculated from the recorded times), and a not-measured row for the price of ingest. The KubeCon article's details (the AWS blog claims, the sandbox throttle annotations, the CNCF announcement) are not copied here; they go to the verification record of the Container-Datastore repository in a separate pull request there, and its custom AMI steps were already recorded in that record. No existing sentence was changed, so no probe or existing anchor is affected; the four new headings are recorded in the anchor contract.

- **A new note, `azure-netapp-files-entrances-and-fsx-ontap-equivalents.md`, sets Azure NetApp Files' three entrances to the same file data (object REST API with OneLake shortcuts, cache volumes, Blob access points) beside the FSx for ONTAP features that play a similar role (S3 Access Points, FlexCache).** Tier `documented`, from 13 Microsoft Learn pages read in full on 2026-12-22; nothing was run on Azure NetApp Files, and the note says so and marks every measured value as FSx for ONTAP only.
  - Where it is linked: the data-utilization README (situation table and question 19) and a pointer in `cross-cloud-analytics-without-extra-copies.md`. No heading in any existing note was renamed or moved, so no inbound anchor changes.
  - The Qiita article (an Azure NetApp Files design) is listed as an external pointer only. Each claim is taken from the Learn page, not from the article; its one design opinion (copy versus reference by data type) is attributed to it in a single sentence.
  - Two things the article states that the Learn pages do not confirm are left out: per-user filtering of Foundry IQ results for data reached through a OneLake shortcut (the OneLake knowledge source page says permission-aware retrieval excludes shortcut-derived content in preview), and Foundry IQ reading a blob access point container (no page read says so).
  - New to this reading and not in the article: cache origin volumes (an Azure NetApp Files volume as the FlexCache origin, preview, 2026-12). The cross-cloud note's "no statement" row for that direction is left as read on 2026-11-03 and now points at this.
  - One row added to the cross-repo index (and the probe contract regenerated), because the note links the S3-Burst FlexCache measurement record at a pinned commit. The cited sentence is the same one the cross-cloud note already depends on.
  - English counterpart: none. Notes are Tier 3 and optional in English (`docs/agent/localization.md`).

- **Details that three more rewritten blog articles no longer carry (the 12,000-character budget) now have a home in existing notes, with no tier change and no heading renamed.** The archive notes page (`archive-use-cases-and-integrations.md`) gains the cold-data public-source figures with their conditions (the population, the 90-day and 1-year windows, the 60-day to 7-year retention), the DataSync option check of 2026-12-13 (no option removes the source; `PreserveDeletedFiles` `REMOVE` removes on the destination side), the post-processing pattern of the AWS Storage Blog example, the 10 TiB of 256 KiB files calculation (about 42 million objects, about $17,000, derived), the `ApprovalValidityHours` worked example and the Bulk-versus-24-hour calculation, how to run checks 1, 2 and 5, the four conditions for allowing removal in operations, and the capacity pool Auto details. The "8 weeks" window that appeared in the published article has no source in the four listed documents and is recorded as unsourced, not asserted. The EBS Adaptive Volumes note gains the `gp3` / `gp3a` / `io2` / `io2a` performance measurement of 2026-12-04 (`fio` table and `dd` values, 3,000 IOPS volumes), the `io2a` prices (read on 2026-12-01), the monthly $18 for 3,000 IOPS (derived) with the advice to check IOPS with `describe-volumes` after creating a `gp3a`, and the reason category (out of scope or time) per unmeasured item. The two console SnapMirror notes gain the pre-announcement public-source check of 2026-11-22 and 2026-11-23 (registry Regions and registration dates, Cloud Control API reads, the template-reference redirect, the five update operation names), the 15-operation CloudTrail read / create / delete mapping and the signed-request check, the judgments written on 2026-11-22, the NetApp page for creating an intercluster SVM peer, the snapshot-policy caveats, and the user guide SnapMirror page claim with its date. The glossary gains queue depth, cold data and Cloud Control API.
- **Details that three rewritten blog articles no longer carry now have a home in existing notes, with no tier change and no heading renamed.** Server-side copy use cases (`s3-access-points-server-side-copy-use-cases.md`): the date of each check (2026-11-24, 25, 26, Japan time) in the environment table, the two `AWS_BACKUP_*` storage class names seen in the API reference on 2026-11-25 (not tried), the 64 KiB x 100,000 files cost example, the $122.88 minimum-duration amount, the metadata calculation intermediates, a section with the "until now" and "not checked" columns of the copy-in use cases, and the source of the AWS HiL estimate (up to 75% less egress cost a year, 8 rigs, about 400 TB first transfer; the statement was re-read on 2026-12-21 and is not a measurement here). The NFS/SMB read-time note and the S3 Files bridging note gain the runnable commands of their check procedures (timing loops, the `poll` function with its 120-second limit and `exit=124`, the `head-object` wait). The bridging note gains the cost shares per configuration (derived from prices of 2026-11-25, not measured, with the origin stated as the author's article of 2026-12-06) and the consequence if about 35 requests are billed per 4 MiB read (about $0.58 to about $20 a month, about 1%). The glossary gains six terms. The multi-AZ block note gains the `dd` versus `fio` difference (up to about 0.13 ms), the measured increases against the EBS formula (about 1.64 ms and 1.52 ms), the per-round iSCSI versus NFS gaps, and the 1 / IOPS conversion of the random-read times. The three sibling-repository citations already registered were not touched.
- **A governed cover figure for the Amazon FSx for NetApp ONTAP and Google Cloud NetApp Volumes FlexCache article (`crosscloud-flexcache-cover`, JA and EN, light and dark).** The title is at the left; at the right, an AWS Cloud group holding the Amazon FSx for NetApp ONTAP icon (Origin) and a Google Cloud frame holding the Google Cloud NetApp Volumes icon (Cache) are joined by one FlexCache arrow labelled HA VPN. It replaces the hand-made text-and-boxes covers, which had no `.drawio` source and so were outside the font and flow gates. The PNG is exactly 2000 x 840 (dev.to crops to 1000 x 420, Hatena resizes to 1200 x 504); content stays at least 100 px (in page units) from the left and right edges for social cards. `tools/build_diagrams.py` gains a `Text` element, a per-diagram export border, a page-size backdrop, per-diagram font sizes and a dark background override; the PNG export is trimmed to exactly twice the page with `sips`. Google Cloud NetApp Volumes has no product-specific icon in the Google Cloud icon packages, so the Storage category mark is used, as in the other cross-cloud figures.
- **The Google Cloud NetApp Volumes peering open-items reference and the cross-cloud note now carry the measurements of 2026-12-19 from S3-Burst-on-ONTAP-Files (one run per condition, tier unchanged at `documented`).** Added in both languages for the reference: authenticated cluster peers and SVM peers, the RPC breakdown of an NFS read, Google Cloud NetApp Volumes as the Origin over NFS, SMB joined to Active Directory, the split of SMB delay into server-side and client-side latency, reads of 10,000 files of 4 KiB with the pool IOPS cap stated, and a use-case section. The Japanese cross-cloud note now says that the direction with Google Cloud NetApp Volumes as the Origin has one NFS measurement, and its Figure 1 (`ai-hpc-cross-cloud-mobility`, Japanese and English, light and dark) draws that direction as a second line, with the caption, alt text and table updated to match. Probes for the new claims (client-side latency split, 9 RPCs of a cold read, Google Cloud NetApp Volumes as the Origin) are registered against the Spoke main. **Corrections:** dates of 2026-12-17 are Japan time (the "time basis not recorded" wording is removed); the row on unflushed data when a write-back cache fails is removed because no source states it, while the documented manual revoke of a delegation stays; wording about the CIFS server "contribution" is replaced by server-side latency and client-side latency; rows that are now measured leave the not-measured table.

- **A rebuildable test environment for S3 Access Points and copy tools: [`examples/s3-access-points-copy/`](examples/s3-access-points-copy/) and a Japanese runbook note.** One CloudFormation template (first-generation Single-AZ file system, SVM, UNIX and NTFS volumes, an S3 Access Point, a Linux client, three buckets, optional DataSync task), an idempotent ONTAP REST setup run on the client through Systems Manager, and a teardown that deletes volumes without a final backup and reads every step back. One live run on 2026-12-07 (UTC) in `ap-northeast-1` covered creation, the ONTAP setup, NFS and SMB mounts and S3 Access Points writes, and found three bugs that are fixed here: Run Command was sent an empty command, the NTFS access point failed because CLI shorthand kept an escaped backslash in the Windows user name, and `setup-ontap.sh` exited 0 on a failed access point. The teardown script was not run against the live stack.

- **An English version of the file-protocol resource map**, `docs/en/reference/file-protocol-resource-map.md`, with the same section structure as the Japanese file. Links to notes that exist only in Japanese carry the `(日本語)` marker, and the English citations of sibling-repository documents are registered in the citation index.
- **A weekly `source-freshness.yml` workflow** runs `make source-freshness-external`. The offline half of that check runs only inside `make all`, which runs only when somebody commits, so a 30-day row could pass its interval unnoticed. A failed run means a tracked row is past its interval or a URL no longer resolves.
- **Two tracked sources** in `external-sources.md`: the AWS Interconnect Regional Availability page and the Oracle announcement of OCI NetApp Storage Service, both with a 30-day interval.

- **Registered `docs/{ja,en}/reference/gcp-to-fsx-ontap-peering-and-replication-open-items.md` in the external-anchor contract** (`tools/check_anchor_contract.py`, path-only). `S3-Burst-on-ONTAP-Files` cites these as the Hub-side record of the FSx-for-ONTAP-origin → Google Cloud NetApp Volumes ONTAP-mode cache FlexCache peering direction; its gate refuses an unlisted citation target, so the path is registered here before the citation is written there.
- **A search of the sibling repositories' committed work, and a guard that stops a write from calling investigated work unverified.**
  Twice, a note here called something unverified or unmeasured while a sibling repository had already investigated it (NFS, SMB, block and S3 Access Points performance; then HealthOmics with S3 Access Points). The writer was an agent with no way to know, and the only safeguard was the maintainer remembering.
  - `make spoke-search Q='<term>'` (`tools/spoke_search.py`) searches every sibling clone's committed content at `origin/main`, never a working copy, after fetching refs not fetched within the hour. It prints evidence-ledger entries as id, tier and claim, then feature requests, limits and verification records, and names the Kiro memory scope to read for each repository.
  - `scripts/guard_unverified_claims.py` blocks a Markdown write that adds a "not verified / not measured" sentence when a Spoke recorded work on a product-shaped term in that paragraph, unless the paragraph names the Spoke. It is meant to run as a user-level `PreToolUse` hook; `tools/spoke_search.py --digest` is its prompt-time counterpart. Terms found in many Spoke files (FlexCache, SnapMirror, S3 Access Points) are not matched, and a performance measurement claim must name the evidence map or a Spoke instead. Run over the 831 lines of that kind already in this repository's documents, it flags 41; each is a place to check whether a Spoke's record applies, and none has been changed yet.
  - The three places a writer looks (`docs/agent/domain-knowledge.md`, `docs/agent/pitfalls.md`, the note scaffold) now point at the search first, and `scripts/tests/test_spoke_knowledge.py` runs both programs' self-tests under `make test`, with `GIT_DIR` pointing at nothing, since the pre-commit hook runs this suite with that variable set.
- **The S3 Burst row of the data utilization module (JA and EN) links the two follow-up posts.** Part 2 (ceilings of three paths) and the Amazon S3 Files speed and monthly cost article are added after the existing Part 1 link. The JA page leads with the Japanese posts and adds the English dev.to link; the EN page leads with the English article and marks the Japanese-only posts `(日本語)`. Blog URLs are outside the citation index. The root README and the language hubs are unchanged.

- **The reachability benchmark now reports a second verdict per question: whether the path is signposted.**
  A linked path only proves that a route exists, and `llms.txt` links nearly every note, so the linked verdict could not show a navigation change improving anything. A hop is signposted when the text attached to the link (the `llms.txt` item line, or the Markdown table row, heading, list item or paragraph holding it) contains a keyword from each of the question's keyword groups, one group per subject the question names; a question passes when some path within the hop budget is signposted on every hop.
  - Each question in `docs/agent/reachability-questions.json` now carries English and Japanese keywords, grouped by subject, written from the question's wording and a reader's vocabulary, not from current link text or the answer's file names. A group holds only names for its subject (synonyms, translations, singular and plural), not the subject's parts or properties, so a generic word such as read or destination cannot stand in for it. Requiring every subject keeps a line about another topic that shares a generic word (audit, technical report) from counting as a signpost. For a failing question the report names the first hop that lacks a signpost.
  - `make reachability-signposted` and `make reachability-signposted-external` run it. The baseline was measured before any navigation change. The Hub-internal half is now part of the commit gate (`make all`) and CI, since every Hub-internal question passed it both before and after the sibling section below; the external half stays opt-in, as the linked one does.

- **`llms.txt` now routes an agent to each sibling repository and to the Technical Report ledgers.**
  Before this, an agent starting from `llms.txt` reached sibling documents only through notes about other topics, so the benchmark's cross-repository questions (the Networking TR's peering requirements, the SMB Multichannel measurement, FPolicy and auditing on the FlexCache cache side, which TRs map to which workload) had a linked path but no signposted one.
  - A new "Sibling repositories" section has one line per sibling repository, written from that repository's own `llms.txt` or README: the four that publish an `llms.txt` are linked to it, the other six to their README. The three "Related repository" lines under Optional moved into it. The added prose restates no sibling number; the registration probes below pin a sibling string verbatim, as a probe must.
  - One line links S3-Burst-on-ONTAP-Files's TR scope ledger and delegation ledger, and the deployment guide section that holds the Networking TR's peering requirements. The S3-Burst line also links its per-protocol measurement results and its origin-versus-cache support matrix.
  - The cyber resilience line describes the repository only and points to the immutability rule in `AGENTS.md`; no template that enables SnapLock is linked.
  - The nine new links into sibling files are registered in `reference/cross-repo-index.md` with a probe each, and the probe contract is regenerated.

- **A workload entry map now leads from the workload to the note sections to read first, in Japanese and English.**
  `reference/workload-entry-map.md` (JA and EN) lists ten workloads in three groups — data shape and placement, protocols and access routes, protection and governance — and for each gives the note sections to read first, what to read next, and the problem it prevents.
  - Links only: no number, limit, or version is restated, and the page states once, near the top, that most linked findings are ONTAP-general `documented` with an FSx for ONTAP scope each note marks unverified. The EN page links an English note where one exists and the Japanese note with `(日本語)` otherwise.
  - Linked from the other-entry table in all eight hubs, the situation table in all eight navigation guides, the reference hub, `llms.txt` (Entry points), and the industry and modernization journey maps. The hub row that read "industry or workload" now says industry only, since it pointed at the industry map.
  - Not added to `docs/i18n-manifest.txt`: like the other maps it is a Tier 3 pair (ja + en) rather than first-touch material, so the six secondary languages link the English page with `(English)`.

- **`docs/agent/writing-quality.md` records the CodeQL `py/bad-tag-filter` false positive on the ai-style detector.**
  CodeQL reports a high alert on the detector's CommonMark comment-end regex (`-->`), assuming an HTML-sanitizer context. The detector classifies Markdown block boundaries over trusted repository docs, not untrusted HTML, so the alert does not apply. The note states that each repository dismisses it rather than editing the detector, which is kept byte-identical across the Hub and spokes; where no dismissable alert object exists, the pull request body carries the note. Recorded once at the source so each spoke does not re-decide.
- **`docs/agent/writing-quality.md` is now a registered external-anchor citation target (path-only).**
  S3-Burst-on-ONTAP-Files links the writing-quality criteria from its AGENTS.md as the shared source its documents follow. The citation is to the file, not a section, so the path is pinned and heading renames inside it are unaffected. Registered here first because the sibling's gate refuses a citation into a document this repository does not list as tracked.
- **New note (JA and EN) on ONTAP admin-plane hardening, from the security hardening TR (TR-4569).**
  `domains/security-governance/notes/admin-plane-protection-depends-on-several-controls.md` treats admin-plane protection as a set of independent controls — MAV, SSH key / MFA / login banner / account lockout, certificates (CA-signed, OCSP) and FIPS / TLS, LDAP signing and sealing, admin-action auditing, LIF roles and ports, and NTP — each `documented` as ONTAP-general and split per item into documented versus unverified for FSx for ONTAP's delegated `fsxadmin` admin. The MAV section states the teardown impact in place: because MAV gates volume and snapshot deletes behind designated approvers, a verification environment cannot be deleted unless the approvers convene. Sibling MAV configuration material is linked as documented, not verified, and the `fsxadmin` password generation finding is linked rather than restated. Data-path encryption (NFS over TLS, SMB signing) is cross-linked, not repeated. Linked from both security-governance module READMEs.

- **ONTAP-general findings from five NetApp Technical Report areas (FlexCache / FlexGroup, NFS, SMB, S3, Tiering), delegated by S3-Burst-on-ONTAP-Files.**
  Each value is `documented` as ONTAP in general; FSx for ONTAP behavior is stated only where an AWS page says it or a sibling measurement is linked, and is marked unverified otherwise. Sibling measurements are linked, not restated.
  - New note (JA and EN): `domains/performance/notes/flexgroup-balances-at-file-creation-not-afterward.md` — placement at creation, conversion from FlexVol without redistribution, enforced versus tested/recommended limits, SnapMirror member counts (TR-4571 and TR-4678, both October 2021; AWS volume pages).
  - `reaching-data-without-copies.md`: a section on FlexCache invalidation and consistency — delegations, locks, negative lookup cache, disconnected mode, sizing, and the difference between placing a Cache on a tiered aggregate and the Cache being tiered (TR-4743, ONTAP 9.11.1, August 2022).
  - `what-the-platform-gives-and-what-stays-yours.md`: NFS over TLS (ONTAP 9.19.1; not verified on FSx for ONTAP), SMB signing defaults and cost, SMB 1.0 and version handling (NetApp product docs and the Security hardening guide).
  - `file-protocol-resource-map.md`: NFSv4.x versions and feature differences (TR-4067, June 2023; TR-4962, April 2023). These rows are outside the 119 supplied URLs and the count is unchanged.
  - `file-storage-options.md`: ONTAP-general prerequisites for SMB Multichannel, CA shares, and oplocks (TR-4740, January 2019; TR-4887, April 2021). The relationship between the TR's Windows default of 4 and the observed 4 channels is not judged.
  - `s3-access-point-constraints.md`: TR-4814 describes the ONTAP S3 server, and its limits do not carry over to FSx for ONTAP S3 Access Points.
  - `tiering-policies.md`: Cache volumes and tiering, cooling period and read-back, storage efficiency, SnapMirror destinations, workloads `AUTO` does not suit (TR-4598, ONTAP 9.14.1, January 2024; TR-4695, April 2021). TR-4598 and the AWS page disagree on whether reading cold Snapshot-Only blocks brings them back; the existing table keeps the AWS statement.

- **Findings on high-file-count NAS workloads from a NetApp ONTAP Technical Report, delegated by the
  S3-Burst-on-ONTAP-Files repository as ONTAP-general material that belongs here.** The source is
  "High-file-count NAS workloads : ONTAP Technical Reports" (PDF generated 2026-09-30; it carries no
  version number or revision history), cited per page and section, together with AWS Prescriptive
  Guidance (PDF, initial publication 2023-08-29) for the FSx for ONTAP maxdir-size default.
  - **Two new notes in Japanese and English**:
    `domains/performance/notes/directory-size-is-capped-separately-from-file-count.md` (maxdir-size as a
    per-directory cap separate from inodes, names per directory, behavior at the cap, enumeration cost)
    and `playbooks/01-assess/notes/file-count-fit-depends-on-namespace-shape.md` (four separate
    estimates, and symmetric conditions for when FSx for ONTAP suits the workload and when other
    options deserve a look; other services are linked without figures).
  - **`counting-bytes-is-not-counting-files.md` gains a section in both languages** placing the AWS
    statement, the 2026-08-06 observation, and the TR side by side. The note keeps its `documented`
    tier. The TR's statement that the default inode plateau ended in ONTAP 9.13.1 is recorded only as
    untested reasoning about the observation, since the observation did not capture the ONTAP version.
  - Every TR value without an AWS statement — 288 bytes per inode, 2,040,109,451, the 4 GB cap, the
    about 2 MiB index threshold, enumeration cost, the FlexGroup ratio — is marked as not verified on
    FSx for ONTAP. No FSx for ONTAP User Guide page documenting maxdir-size was found (2026-10-01).
  - The configuration-specific behavior stays with the delegating repository and is linked as
    [its issue #235](https://github.com/Yoshiki0705/S3-Burst-on-ONTAP-Files/issues/235). Links to its
    delegation and scope ledgers follow in a separate change once those are on its `main`.

- **The block-storage domain's English translation batches (#279–#281) left one note out of the plan
  without deferring it, and this closes that gap alongside the four notes those batches did defer.**
  Batch 1's body said the remaining eight settled notes would land in batches 2–3, but 3 + 4 = 7, not
  8; `lun-layout-decides-recovery-granularity.md` fell out silently, met none of the stated deferral
  criteria, and had been stable since 2026-09-05. Filed and closed as
  [#284](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/issues/284).
  - **`docs/en/` gains** `lun-layout-decides-recovery-granularity.md`,
    `paths-are-the-failover-mechanism.md`, `what-block-monitoring-shows.md`,
    `when-shared-block-changes-the-design.md`, and `kubernetes-block-volumes-and-the-volume-limit.md`,
    completing English coverage for all sixteen block-storage notes.
  - Every link into these five that previously fell back to the Japanese copy with a `(日本語)` marker
    — across both READMEs, the quickstart, `navigation.md` in all 8 languages, the container-datastore
    decision tree, and two sibling-domain notes — is repointed to the new English page.
  - `docs/ja/reference/cross-repo-index.md` gains five rows: citation registration is keyed per citing
    file, so each sibling-repository claim the Japanese source cites needed its own row once an English
    citing file existed alongside it.
  - Two `allow:naming` / `allow:sales-vocabulary` markers carry over from the Japanese sources (an
    external article title quoted verbatim, and a source label naming an AWS configuration-example
    guide); the budget is updated. Two English phrasings tripped detectors that had nothing to match
    in the Japanese original: a `-to-` construction between two digits read as a region code by the
    i18n-parity literal check, and a sentence naming which side has the lower unit price used a word
    the sales-vocabulary rule treats as promotional. Both reworded rather than suppressed.

- **FlexCache had only one write mode here, and it was the default one.** The note described writes as
  acknowledged by the origin without naming that as write-around behaviour, so **write-back — and the
  constraints that swap in when you choose it — was absent.**
  - **A write-back cache reverts to write-around, silently, when the origin's free space reaches 20% or
    below.** No error; you notice through write latency. **The threshold is evaluated against both the
    origin volume's reported free space and the aggregate's available physical capacity**, so an
    overprovisioned origin trips it earlier than expected. A design that runs capacity tight cannot rest
    a performance assumption on write-back.
  - **A snapshot at the origin recalls outstanding dirty data from every write-back cache attached to
    that origin volume**, and may need several retries during a write-heavy window. Frequent snapshots
    and write-back are a poor pairing.
  - **Three operations evict a file from the cache**, each blocking further operations on it until the
    dirty data drains: renaming it, writing to an SMB alternate data stream (which evicts the *main*
    file), and changing any attribute outside the six that can be set at the cache. **An S3 key is the
    NFS path, so re-partitioning is a directory rename** — key design is not something to plan on
    redoing. SMB write oplocks are unsupported with write-back.
  - **Deciding the ONTAP version per layer leaves you short.** The access point needs 9.17.1 or later;
    write-back arrived in 9.15.1 but **9.17.1P1 or later is strongly recommended at both origin and
    cache**, and 9.15.1 is not recommended for production. Sum both layers before choosing.
  - **Two requirements converge on one shape**: AWS requires a FlexCache volume to be a FlexGroup, and
    the write-back guidelines recommend a single constituent for the whole volume — so a FlexGroup with
    one constituent. **And the creation path decides whether that succeeds**: creating the FlexGroup
    through the ONTAP CLI produced a FabricPool compatibility error while the Amazon FSx API worked, so
    a CLI failure is not proof that something is impossible.
  - **Validated range**: files under 100 GB and WAN round-trips within 200 ms, with no stated bandwidth
    figure. **Collecting through the access point cannot reach the size boundary** — objects stop at
    50 GiB — but writing from the cache side over NFS or SMB has nothing capping size.
  - **Both vendor pages were read in full on 2026-09-14** rather than transcribed from the sibling.

- **Three measured findings that had no route into this repository** (cited, `documented`).
  - **`iopolicy` is `queue-depth` where the AWS procedure instructs verifying `round-robin`.** The
    value is set by the udev rule `nvme-cli` 2.16-1.el9 ships, and the kernel default is `numa` — so
    the procedure's value is neither. **Recorded as an expected-output mismatch, not a performance
    problem**: the difference between policies measured 0.5%. A reader following the guide correctly
    sees a value the guide calls wrong.
  - **`nvmf_lif` returns no rows and `lif` does not count NVMe-oF**, so both tables a reader reaches
    for first are indistinguishable from an idle path. The per-path bytes are in `nvmf_tcp_port`,
    which attributed ±0 bytes to the non-optimized path across four workloads. **A 0-row result has
    to fail rather than be reported as zero** — otherwise "the table is empty" and "this version has
    no such table" look identical.
  - **The second-generation write ceiling has two published statements that disagree** (ja + en). A
    general rule of one third of the setting, and an exception table giving Single-AZ 1,024 MBps. The
    measurement matches the general rule at the value the page calls an exception (within 2.4% at
    6,144 MBps) and misses it by 2.60× where the general rule should apply (1,536 MBps). **Which
    figure is correct is not decided here or in the cited record.**
- **The AL2023 kernel evidence widened from one lineage to three.** This repository had measured
  6.18.44; the cited record read the config out of the `amazonlinux` repository packages for
  6.1.186-228.374, 6.12.103-127.188 and 6.18.48-107.148, all unset. **The pre-build check is still
  required** — three matching lineages make it less likely to be a waste of time, not skippable.
- **`multiprotocol-identity`: an SMB error string does not name its cause** (ja + en). Three generic
  client messages each mean a missing piece in a different layer, and **the most misleading one reads
  as a credential problem when the account does not exist in the domain** — so the time goes into
  doubting the secret's value. **A secret existing is not an account existing.**
  - **`The network name cannot be found.` means the share does not exist**, and a volume's junction
    path is not a share name: SMB reaches shares, so creating a volume creates no name that reaches it.
  - **The default administrative shares are not a data share.** `ipc$` cannot be used, `admin$` has not
    been created by default since ONTAP 9.8, and `c$` resolves but maps as an administrator — which
    bypasses part of the permission evaluation and makes the mapping account part of the result.
  - **A newly created share defaults to Everyone / Full Control**, which proves connectivity and is
    useless for measuring permissions.
  - **Read identifiers from the API that owns them.** Separators are mixed within a single
    environment — hyphens in an SVM name, underscores in a volume name — so deriving one from the other
    was wrong. An ID is not a name.

- **Which ONTAP features were measured to work through an S3 Access Point, and the two failures that
  are shaped like successes.** qtree, tree quota, FlexClone at volume and file level, and FlexGroup
  were all exercised with controls, including attaching an access point to a clone and cloning a
  FlexGroup that has one.
  - **A quota rejection arrives as HTTP 507 `InsufficientCapacity` naming the file system's capacity.**
    The file system was not full; a qtree file-count quota was reached. Raising the limit from 10 to 50
    let the same rejected PUT through. **An operator reading that response would size up the file
    system.**
  - **A file-level clone that creates nothing still returns 202** with a job UUID that cannot be
    resolved, while volume create and volume clone return resolvable jobs in the same session — so it
    is not permissions. Judge it by looking at the destination file. **Same shape as the FlexCache
    security-style refusal below.**
  - **An internal `____NTAP_S3_MAPPING` directory appears on a volume with an access point** and is
    visible over NFS and SMB, so anyone browsing the collection volume will see it.

- **A purchased ceiling and an elastic one grow in opposite directions, which changes the unit of
  capacity planning.** Run from one host, the FSx for ONTAP S3 Access Point read reached 585.3 MB/s;
  run from two at once, the combined figure was 592.5 MB/s — **the total did not move and the per-host
  figure halved.** The same test against Amazon S3 went 649.3 → 1,308.9 MB/s, 2.02×, with the per-host
  figure unchanged.
  - **So the 649 MB/s visible from one host was that client's ceiling, not the service's.** For
    FSx for ONTAP you plan per file system; for an elastic service you plan against the clients' own
    bandwidth. It is the same "unit of sharing is the HA pair" finding seen from the reader count.
  - **The write setting is not the read ceiling.** On the same 128 MBps configuration, an 8 MiB write
    at concurrency 16 reached 129.5 MB/s — the setting — while the read reached 579.3 MB/s, **4.5× what
    was purchased.**
  - **One host and two is the whole of it.** Three or more, directions other than read, and other
    configurations are not in the record, so the halving is a single observed point rather than a rule.

- **A warm-versus-cold difference that was explained by cache state turned out not to exist.** The
  cited source recorded a file-path read as warm 1,164.1 / cold 751.0 MB/s, a ratio of 1.55, and
  **retracted both.** Both read files written from `/dev/zero`, and **ONTAP returns zero blocks without
  going to disk.** Changing only the data to incompressible gave warm 297.8 against cold 297.2 — a
  ratio of 1.00.
  - **The conclusion survived and its reason did not.** Not "a warm cache was being measured" but
    "read performance was not being measured at all." **Confirm the test data is incompressible before
    attributing a difference to cache warmth** is now a row in the countermeasures table, because a
    cache explanation is exactly what the retracted figures had.

- **An unsupported mount option can hang rather than fail.** Passing `nconnect` to Amazon S3 Files
  neither errored nor was ignored — **the mount hung, timing out at 90 seconds.** The comparison
  matrix has said "unsupported" for that option all along, which a reader may read as "specifying it
  fails". Use `timeout` when testing one.
  - **And the reason the option cannot help is structural, not a gap in support.** The mount peer is
    `127.0.0.1` — a local `efs-proxy` — so more connections would be connections to a local process.
    Streams measured 67.9 / 264.3 / 451.3 MB/s at 1 / 4 / 8 and **did not rise at 16.** 450 MB/s is
    3.6 Gbps, below the single-flow ceiling, and the CPU during the run sat in `efs-proxy`. **The
    remedy is a larger host, not a mount option** — so it is now a row in the table of where a ceiling
    sits, alongside the purchased-capacity one.

- **A second way a volume split fails to give independence, and it points the other way.** The design
  note recorded one exception — a SnapLock audit log volume locking the whole file system — and called
  it the only one. **FlexCache is the second: the Cache volume's security style is the Origin's, and
  there is no route to choose it on the Cache side.** It cannot be passed at creation
  (`Unexpected argument "nas".`) and cannot be changed afterwards
  (`security-style` is refused for FlexCache volumes), so changing it means a different Origin.
  - **This one crosses the file system boundary.** One choice made while creating the Origin decides
    the character of a Cache in another cluster, so splitting file systems does not separate them.
  - **The refusal returns in the shape of a success.** The modifying PATCH returns a job UUID and
    succeeds at the HTTP layer; the refusal appears only as the job's `state: failure`. **Confirming
    an irreversible field from a return value records a refusal as an application** — so the
    verification steps now require reading the value back.
  - **What makes the finding an inheritance rather than a default is the control.** The Cache SVM's
    default is `unix`, so a UNIX Origin proves nothing; a plain volume with no style specified was
    created to read that default, and an NTFS Origin's Cache came out `ntfs`.
  - Transcribed from `S3-Burst-on-ONTAP-Files`, both clusters ONTAP 9.18.1P6 in `ap-northeast-1` on
    2026-09-13. **The unmeasured ranges travel with it**: an on-premises Cache, `mixed`, whether the
    ONTAP CLI refuses the same two ways, and whether an NTFS Cache is actually reachable over SMB.

- **The reason the single-connection table stays at three rows is now linked, not just asserted.**
  The measured block figures are iSCSI 1,135.19 MB/s and NVMe/TCP 1,135.88 MB/s at a multiplicity of
  one, roughly 1.8× the EC2 single-flow ceiling.
  - **They are still not added, and that was settled before the measurement ran.** The cited source
    tabulated four possible landing points and how the sentence would be rewritten in each, in
    advance, so that the wording could not be chosen to suit the number that came out. That table
    lives in `block-protocol-matrix-plan.md`, which this repository had never cited.
  - **Two probes now point at it**, one at the pre-decision and one at the rule that landing in the
    same range is not evidence of the same ceiling — the error the source made once with EFS.

- **The prediction that a probe would fire was not corrected by a report; it was answerable two days
  after it was written.** The prediction was recorded on 2026-09-08. The cited source published, on
  2026-09-10, that two of the four outcomes leave the probe silent and that silence does not mean the
  measurement is unfinished. **It stayed wrong for a week because this repository did not cite the
  document that said so.** The index now carries the procedure: before pinning a probe, read whether
  the cited side has already decided the probe's behaviour. Measurement plans publish before results.

- **Three modules are now closed in English, and the translation backlog is measurable instead of
  recalled.** The backlog was reported as "7 pages"; it was 83, because the figure had never been
  derived. `make i18n-status` derives it.
  - **`cost`, `multiprotocol-identity` and `performance` have no Japanese-only leaves left.** Three
    notes closed them: `adding-a-protocol-does-not-need-a-clone.md`,
    `what-you-cannot-read-from-cloudwatch.md` and `a-single-connection-measures-the-client.md`.
  - **Closing a module is the unit worth reaching.** Translating an arbitrary slice of 43 candidate
    pages would have closed nothing while adding the same dual-maintenance surface. The existing
    English tree already followed module boundaries, so this matches it rather than inventing a rule.
  - **`client-access` was deliberately left out.** Its six notes each have one commit — settled by
    never having been revised rather than by having stabilized, which is a different thing, and a
    correction arriving after translation costs two files instead of one.
  - **`make i18n-status` reports and exits 0.** A gate here would create pressure to translate for the
    number, which is the opposite of what `localization.md` asks. The settledness columns are labelled
    a proxy, since a count alone cannot separate a note revised over weeks from one written yesterday.
  - **`localization.md` records the target and says not to write the current numbers into it.** They
    are derivable, so a copy there is a copy that goes stale — which is how the wrong figure was
    quoted in the first place.

- **The three design notes and the decision tree under the ISV index are translated.** The index was
  translated first and labelled every one of them `(日本語)`; those labels are now gone because the
  pages exist. All four had settled — two were untouched since they were written, two had changed once.
  - **`docs/en/` gains** `security-governance/notes/vscan-scope-is-bounded-before-the-vendor.md`,
    `data-protection/notes/third-party-backup-reaches-it-by-another-route.md`,
    `cost/notes/archiving-and-tiering-are-ordered-not-alternatives.md`, and
    `reference/decision-trees/vscan-antivirus-scope.md`.
  - **Nine link errors were caught by gates rather than by reading.** `switcher-check` found five
    links in the English index still aimed at Japanese; `make links` found two paths one directory
    level out and a Japanese anchor pointing into a file whose English copy has English headings;
    **`ja-markers`, in the direction added immediately before this, found two markers on a note that
    was already translated.** Each is the failure that gate exists for.
  - **The Japanese anchor is the one worth naming.** `access-point-authorization-layers.md` exists in
    English, so the link resolved — to a fragment that does not exist there. **GitHub answers an
    unknown fragment with the top of the page**, so nothing would have reported it to a reader.
  - Links into pages that are still Japanese-only — the FPolicy note, the irreversible-approval note,
    the block-storage note, four reference leaves — keep their markers, which is now checked in both
    directions.
- **The ISV index is translated, and the search date was consolidated first so that translating it did
  not double a volatile value.** `docs/agent/localization.md` asks that a document be settled before it
  is translated; this one had changed in three of the four preceding pull requests, so the objection was
  raised and the cost reduced rather than the request refused.
  - **Eleven identical `2026-09-15` cells became one statement.** Every row carried the same date, so
    translating as-is would have produced twenty-two copies of a value that changes together. The date
    now sits in the evidence line and in the premises table, and a row added later carries its own.
    **The information is unchanged; what shrank is the number of places an update has to reach.**
  - **`docs/en/reference/isv-solution-map.md`** follows the split-leaf rule for `reference/`: leaves
    split per language, hubs stay bilingual. `sync_lang_switcher.py --write` generated both switcher
    blocks; neither was hand-written.
  - **Translating a leaf moves every other language's link.** All six secondary languages now point at
    the English file with `(English)` instead of the Japanese one with `(日本語)`, and the English
    navigation rows became local links. `switcher-check` is what caught them, along with two breadcrumbs
    aimed at the Japanese hub and one design note that **already had an English counterpart** and so
    should never have carried a marker.
  - **Intra-file anchors are English; cross-file anchors into Japanese pages stay Japanese.** The
    manifest's rule not to translate anchor IDs governs the second, not the first, and conflating them
    would have produced fragments that resolve to the top of the page with nothing reporting it.
  - **Scope held to the index.** The three design notes and the decision tree hanging off it stay
    Japanese-only, linked with markers, so that an `i18n-check` failure has one cause.
- **The ISV index is now reachable from `navigation.md` in all eight languages.** It was held back
  deliberately while only one design note hung off it: a Tier 1 row would have sent seven languages to
  a Japanese-only page for a document that was still mostly a link list. Three notes now hang off it,
  which was the stated condition.
  - **The row goes where a reader is, not where the file is.** Every language gains a situational row —
    "combining a product you already run with FSx for ONTAP" — beside the industry row, because that
    table is the one entered from what the reader has in hand.
  - **Only Japanese and English also gain a reference-table row.** The other six list directories there
    and no individual files, which is how `industry-resource-map.md` is already treated. Adding a file
    row to those six would have implied a file-level convention they do not have.
  - **The links carry `(日本語)` even though `ja-markers` does not require it.** That gate exempts
    `reference/`, on the ground that its hubs are bilingual single files — which this leaf is not. The
    marker is the honest label, and the existing rows for `industry-resource-map.md` and
    `cross-repo-index.md` already carry it by hand.
  - Anchors are left untranslated, per the promotion checklist in `docs/i18n-manifest.txt`.
- **Two notes under the ISV index, one per problem area, and one candidate deliberately left as an
  index row.** The index had a column recording whether a design note existed for each row; it now
  reads "あり" for two more.
  - **`data-protection/notes/third-party-backup-reaches-it-by-another-route.md`** — a vendor's own
    documentation shows three routes with FSx for ONTAP placed differently in each. The AWS plug-in,
    which works through AWS Backup, **excludes it by name**; the ONTAP plug-in's supported-systems
    list **does not mention it**; the remaining route treats the file system as unstructured data over
    NFS or SMB.
  - **The distinction between those two is the point.** A stated exclusion and an absence from an
    enumeration support different conclusions, and reading the second as non-support is a move
    `fsx-ontap-fit-conditions.md` already names as forbidden. The note says the vendor was not asked.
  - **Scope discipline on the Vault Lock finding.** The same page states that cloud-native backups
    cannot be stored in a logically air-gapped vault or one with AWS Backup Vault Lock enabled — a
    constraint on the route FSx for ONTAP is excluded from. It is recorded as an instance of an
    irreversible setting closing a tool route, and explicitly as not binding here.
  - **`cost/notes/archiving-and-tiering-are-ordered-not-alternatives.md`** — external archiving and the
    capacity pool tier read as competing line items and are in fact sequential, acting on different
    billing dimensions: the first leaves the file system, the second stays inside it and is charged
    per request.
  - **The published total does not follow from the published parts.** 70% archived plus 60% of the
    remaining 30% is 88, not the "over 90%" stated, and the counting method is absent. **The ordering
    is citable; the total is not**, and the note says which is which.
  - **The reduction figure has a stated basis, which is rare enough to be the reason to cite the
    case**: over 50% against the adopting organization's legacy environment at $1/GB/year, with the
    configuration footnoted and third-party licensing included in it. Three inputs that move the rate
    are named, so a reader can see why it does not transfer.
  - **Datadobi stays an index row.** It meets the inclusion bar on a vendor announcement, but there is
    no primary source to derive constraints from, and a note without a claim would be filler.
- **What can refuse a write, stated per write path — and the answer is not the same as what can see
  one.** Two documents landed in `main` within an hour of each other: the antivirus note, whose
  on-access policy takes `CIFS` as its protocol, and the FPolicy note, whose measured table shows a
  `mandatory` policy failing to block an S3 access point write. **Neither said what the pair implies.**
  - **A write landing through an S3 access point cannot be refused at the moment it lands.** On-access
    scanning cannot be configured for that path, and FPolicy has no `s3` event protocol to attach to.
  - **It can still be seen.** ONTAP auditing records it and Autonomous Ransomware Protection detects
    it, both measured. **The absent capability is inline refusal, not observation** — and conflating
    the two turns a specific gap into "nothing protects this path", which is false and would send a
    reader looking for a replacement they do not need.
  - **On-demand scanning reaches the files afterwards.** So the requirement this path fails is
    real-time refusal, not coverage.
  - Written as a five-mechanism table with the tier marked per row, because three rows are measured
    elsewhere in this repository and two are read off vendor documentation. **The composition is
    labelled as a composition**: no measurement of Vscan against an S3 access point write was made
    here, and the Vscan row is derived from the protocol parameter rather than observed.
  - The three documents now cross-link. The gap existed because two concurrent branches each held
    half of it, which no gate detects — a link check cannot fail on a link nobody wrote.
- **A problem-first index of ISV and SaaS options, and the first design note under it.** Third-party
  product combinations were an axis this repository did not have: a full-text search for the two
  products that prompted the work returned nothing, and the only adjacent material stated the
  host-side arbitration principle without naming anyone who implements it.
  - **`docs/ja/reference/isv-solution-map.md`** covers eight problem areas. An option is listed only
    when AWS or NetApp published the combination, or the vendor announced FSx for ONTAP support
    itself. **Community articles are excluded** — not because they are wrong, but because citing one
    as the source would misstate the tier. A column records whether a design note exists for the row,
    so an entry whose constraints were actually read is distinguishable from a bare link.
  - **Candidates that did not meet the bar are kept, in a separate table with the search date.** Not
    reaching a statement of support is a fact about the search, not about the product, and a missing
    row would leave a reader unable to tell "not investigated" from "not supported".
  - **`docs/ja/domains/security-governance/notes/vscan-scope-is-bounded-before-the-vendor.md`** takes
    the strongest-sourced area. The AWS guide names six antivirus vendors and states no constraints;
    the constraints are on the ONTAP side and settle the configuration first — on-access takes
    `CIFS`, the privileged user is a domain account, `scan-mandatory on` refuses client access when
    no scanner answers, and an excluded file is not scanned even then, with the default size
    exclusion at 2 GB. An SMB share marked continuously available is not scanned at all and there is
    no way to enable it.
  - **Every constraint is attributed to ONTAP in general.** No FSx for ONTAP-specific difference was
    found, which is recorded as a search result rather than as an absence, and whether `fsxadmin` can
    run the `vserver vscan` commands is listed as unverified so it can be promoted later.
  - **`docs/ja/reference/decision-trees/vscan-antivirus-scope.md`** stops short of naming a vendor.
    The differences between the six are decided by an interoperability matrix and an existing
    contract, so a terminal that named one would be a recommendation without material behind it.
  - `when-shared-block-changes-the-design.md` gains one section naming who can carry the write-arbitration
    responsibility its trade-off table already assigned to the host. Japanese only for now;
    `navigation.md` is deliberately untouched, since a Tier 1 row would send seven other languages to
    a Japanese-only page.
- **How large the burst step is, and how long until a benchmark falls off it.** The burst-and-credit
  section held the mechanism — a short test measures burst — and never carried the size, so a reader
  told to "lengthen the test until the number drops" had no idea what they were looking for.
  Measured: **a 2.0x step** (2,882 → 1,439 MB/s) at a provisioned 1,536 MBps, **about 27 minutes**
  from a full balance, recovering in about 30 minutes idle.
  - **The provisioned value is neither figure.** At 1,536 both 2,882 and 1,439 were observed, so it
    cannot be used as the read ceiling.
  - **The fall is a step, not a decay** — complete within one 10-second interval. Lengthening a test
    slightly moves nothing; past the boundary the figure is simply different. The existing procedure
    assumed a shape it never stated.
  - **Sizing from a short window errs in one direction**: overestimation, because it starts from
    burst. Which figure applies is decided by workload shape, with "cannot tell" resolving to the
    baseline side.
  - **A balance metric that returns no records is not a balance of zero.** At 6,144 the allowance
    does not exist and the metric publishes nothing, so reading absence as zero produces a dashboard
    reporting permanent exhaustion. That belongs in this note more than anywhere else.
  - The 27 minutes is **a single observation**; the consumption and recovery slopes are linear over
    four or more points, the duration was not measured twice. Transcribed as such.
  - The block note's caveat — "a 300-second window includes burst and is not a baseline" — now has a
    route to what that costs. It asserted the caveat and left the reader nowhere.
- **The gate now asserts it did not change the git index.** Two edits once existed only in the index
  — no commit, no stash, no reflog entry — and unstaging them destroyed the only copy. The known
  path for that (a hook exporting `GIT_DIR` into a test suite that shells out to git) was closed and
  asserted in `gitenv.py`; this was a second path and it is **still unidentified.** So the invariant
  is asserted instead of the path being chased: any leak is caught regardless of which one it is.
  - `scripts/run_gate.sh` wraps `make all`, and both hooks call it. One copy, because a check
    written twice is a check whose copies drift. `make gate` runs the same guarded form by hand.
  - **`git diff-index --cached`, not a hash of `.git/index`.** A `stat` refresh rewrites that file
    and moves its digest with no change of meaning, so it would fire on ordinary work — and a check
    that fires on ordinary work gets bypassed, then is absent when a real leak arrives. **The
    no-fire direction is tested**, alongside the fire direction.
  - **Before and after, not against empty.** Inside `pre-commit` the index legitimately holds the
    commit being made, so the invariant is "unchanged", not "clean".
  - **A failed read is not an unchanged index.** The read's exit status is checked separately from
    the comparison — two failed reads both return empty and would compare equal, reporting a pass.
    An earlier draft had `fail` inside `$(...)`, where `exit` leaves only the subshell; that is the
    same shape this repository has hit twice from a different cause.
  - The hooks resolve the script from their own location rather than `git rev-parse --show-toplevel`,
    which a leaked `GIT_DIR` redirects to another repository — the class of defect this area exists
    to close.
  - **Not covered, by construction**: a bare `make all`. A recipe runs after its prerequisites, so
    the target cannot observe the state before they ran, and CI runs the leaf targets individually
    where nothing is staged. The commit and push path is where the incident did its damage.
- **The KeepAlive figure held back from the FPolicy note, now that the upstream contradiction is
  resolved** — and the operational rule that matters more than the interval itself: **a diagnostic
  window narrower than `keep_alive_interval` reports a healthy pipeline as broken.** The two are
  indistinguishable from the outside, so a short window manufactures an outage. The note carries the
  order of magnitude and a check step; the exact value stays behind a probe.
  - The withdrawn shorter figure is named as withdrawn rather than omitted, because monitoring
    configured against it may still be running.
  - The ARP suspect count moves to the cited record, as planned. The claim that stays here is
    stronger than the number was: **both paths were detected and no difference by path was
    observed** — the file-protocol control is what makes the S3-path result mean something.
- **A release condition cannot be written as the absence of the old value.** The hold was released
  when a corrected document said 120 seconds, but the recorded condition — that `6 second` no longer
  appears — **stayed false, because the correction quotes what it corrected.** The document was right
  and the condition was wrong.
  - Same shape as a duplicated probe: **writing about a value creates an occurrence of it.**
  - Conditions are now written as the **presence of the corrected state**. Corrections preserve
    history, so absence never arrives.
- **The outbound probe strength rule, and the six rows that did not satisfy it.** `make
  inbound-probes` already rejected a pinned string that occurs twice or only in a heading. The
  outbound direction — the strings this repository pins in other repositories — had no such check,
  so the two directions enforced different rules while both reported success.
  - `make cross-repo-external` now classifies as well as confirms presence. It costs no extra
    fetches: presence and strength are answered by the same request.
  - **The rule lives in one place**, `tools/probe_strength.py`, read by both directions, with a test
    that neither carries its own copy and that the verdict names are not restated in prose. A second
    copy is how they drift.
  - **Six probes were re-pinned**: `paused`, `the volume is a FlexCache`, `5 GB → 50 GB`, `0.18 倍`,
    `45% 違った`, `承認を得て実行` — each occurred two or three times in the cited file, so either
    copy could have been reworded with the gate still green. Each replacement names the claim the
    citing document actually rests on and was verified as occurring exactly once in body text.
  - **The two weakness classes do not overlap.** Six heading-only probes were fixed earlier, six
    duplicated ones here, and no row appeared in both sets. Holding one rule is indistinguishable
    from holding none for the class it cannot see.
  - **A limit that cannot be closed here**: the cited files are in other repositories, so this check
    needs the network and stays out of the commit gate. A weak probe is caught when the external
    check runs, not when it is registered.
  - One replacement had to be chosen twice: the first candidate quoted a sentence containing a bare
    product abbreviation, which the naming audit rejects. The gate was right — a probe is quoted
    text, and it lands in a published artifact.
- **A single-connection block measurement is not a planning input, because the same configuration
  moved 1.92x between runs.** NVMe/TCP at one I/O queue measured 591.64 MB/s — 4.73 Gbps, sitting on
  the documented 5 Gbps single-flow position, matching that environment's NFS single connection
  (591.62), and pinned within 591.5–591.7 across all four read/write workloads, which is the shape of
  hitting one path's ceiling. Re-measured with the same requested and negotiated parameters it
  returned 1,135.88. **The cited record rules out the environment with controls** (4 KiB random reads
  within 4% across three configurations, `connect-all` sequential matching to 0.007%) and does not
  identify the cause.
  - This sharpens rather than reverses the retraction recorded below. The withdrawn instruction
    assumed block would land where the file protocols land, and **one block measurement did exactly
    that** — so agreeing with the divisor was never confirmation either. Both directions can move.
  - [`paths-are-the-failover-mechanism.md`](docs/ja/domains/block-storage/notes/paths-are-the-failover-mechanism.md)
    now carries both multiplicity-1 block values, the 0.06% protocol equivalence between them, and
    the two separate unconfirmed questions kept apart: why block exceeds the file protocols, and why
    the same configuration moved. **Different candidate lists, so they must not be explained by one
    cause.**
- **`make inbound-probes`, and the artifact it reads.** Cross-repository citation had one direction
  guarded: what this repository cites, and whether the cited claim still exists. The other direction
  had nothing. Another repository pins three strings inside
  `docs/ja/reference/comparison/block-to-file-routes.md` — **two adjacent lines carry all three** —
  and nothing here recorded that. Rewording that paragraph would have broken their gate with no
  signal on this side. The three were found only because that repository mentioned the risk in
  passing; no mechanism here would have surfaced them.
  - The gate demands more than presence: **exactly one occurrence, in body text.** Zero fails
    because their gate then reads our edit as a retraction of their claim. **Two or more fails
    because their gate stays green while one copy can be reworded**, so the probe silently stops
    guarding anything. Heading-only fails for the same reason it does on the outbound side.
  - **Writing prose about a pinned string is the ordinary way to create the second copy.** The
    repository that reported the class did exactly that while documenting it. The note added to
    `block-to-file-routes.md` therefore points at the artifact instead of quoting the strings.
  - **Coverage is a floor.** Discovery reads each sibling's *published* contract, and most publish
    none. Those are recorded as unknown rather than counted as clean — a contract file's absence is
    not a probe's absence. The sibling list is derived from repository references in prose rather
    than hardcoded, which is how discovery found one repository a hand-written list had missed.
  - The offline half runs in `make all` because the pinned files are in this tree. Only discovery
    needs the network (`make inbound-probes-refresh`).
- **Note: [a SnapMirror destination can be read over S3 without breaking the relationship](docs/ja/domains/data-utilization/notes/serving-a-replication-destination-over-s3.md).**
  The question arrives as "the destination is read-only, so an S3 Access Point cannot be attached to
  it" — and **that framing is the error.** Amazon FSx states the condition for attaching an access
  point as the volume being mounted, and says nothing about `RW` versus `DP`. **What decides is the
  presence of a junction path.** Mount the destination from the ONTAP side and the relationship keeps
  running while reads are served; writes are refused, and a case that needs to write clones a
  destination snapshot instead. Breaking is for taking over production on the destination, not for
  reading.
  - **The two APIs refuse the same invalid input differently, and the one that mutates state is the
    silent one.** `CreateVolume` refuses a `JunctionPath` on a `DP` volume and names the field.
    `UpdateVolume` returns HTTP 200 with the whole volume object and does nothing — no error, no
    `AdministrativeActions` entry, no message. Automation treating that 200 as proof of configuration
    proceeds on a false premise; the check is to re-read `JunctionPath` from `DescribeVolumes`.
  - **The design cost is the wait, not the operation.** The ONTAP mount takes seconds; the junction
    path reaching the Amazon FSx control plane takes minutes to tens of minutes, and attaching before
    it does fails with `the volume is not mounted`. So "clone it and hand it to the analytics engine in
    minutes" does not hold for a first setup, though the steady state after one does. Poll
    `JunctionPath`, **never `VolumeType`**, which keeps reporting `DP` even after a break.
  - **`documented`, and deliberately without numbers.** The measurements are the sibling project's;
    this note carries the decisions and links to them rather than restating figures that only mean
    something together with the environment they came from. Three probes registered in
    `cross-repo-index.md`, and `make cross-repo-external` run authenticated with zero `INCONCLUSIVE`
    — then verified the other way, by breaking one probe and confirming the gate fails.
  - **`FC-002` corrected from `version_gated` to `unsupported`.** A FlexCache cache volume cannot take
    an S3 Access Point, and no ONTAP version changes that: the 9.18.1 support NetApp documents is for
    ONTAP-native S3 NAS buckets, a different mechanism. Measured on two 9.18.1 patch levels across two
    Regions, refused identically. **The route for reading remote data over S3 is the SnapMirror
    destination in this note, not FlexCache.**
  - Recorded here after the fact, for the same reason as the module below: the entry was missing.
- **A client-access module, for the question of reaching the file system from a machine someone
  actually sits at.** FSx for ONTAP does not support access from the public internet and detaches an
  Elastic IP attached to a file system network interface, so reaching it from Windows, from the Linux
  inside WSL2, or from a Mac always carries a reachability design. **No module owned that question**:
  client-side material was scattered across block-storage, multiprotocol-identity and `02-design`,
  macOS appeared in exactly one table cell, and endpoint credential storage appeared nowhere.
  - The module hub in Japanese and English, one decision tree that narrows route before endpoint, two
    comparison matrices, six notes, and a runnable example under `examples/client-access/`.
  - **The example uses a workgroup SMB server rather than Active Directory**, which AWS documents for
    FSx for ONTAP and which removes two domain controllers and about 40 minutes of build from the
    cost. What workgroup mode gives up is listed rather than glossed. Reachability is a separate
    opt-in template because AWS Client VPN bills per subnet association, so the association can be
    removed without discarding the endpoint.
  - **Three failures found by running it, each after the linters reported clean**, and each recorded
    in the example README: EC2 refuses an apostrophe in a security group *rule* description and
    `cfn-lint` checks `GroupDescription` but not that field, so the template linted clean and rolled
    the stack back after the file system had started billing; a server certificate with a bare common
    name imports into ACM and is then refused by the Client VPN endpoint, because the AWS procedure
    uses easy-rsa which adds the `subjectAltName` by itself and so never states the requirement; and
    gitleaks reads the worktree, so four gitignored private keys still failed the commit gate — the
    keys now default outside the repository rather than teaching the scanner to stay quiet about
    private keys under `examples/`.
  - **`make powershell` (PSScriptAnalyzer, pinned) arrives with it, because nothing checked the
    `.ps1` files before**: `SH_PATHS` matches `*.sh` only. Its first run found 27
    `PSAvoidUsingWriteHost` findings in `examples/multiprotocol-ad/set-test-acls.ps1`, which had
    shipped unchecked for readers to run against their own accounts.
  - **The six notes are `documented`, not `verified`.** One measurement is in: with no tunnel the SVM
    DNS name does not resolve at all from the public internet, which is a stronger statement than
    resolving to an unreachable address. The per-endpoint SMB symptom table, the WSL2 networking
    modes, and whether `Install-WindowsFeature` exists on a client SKU are marked as expectations
    awaiting measurement. Promoting them is a separate commit, so a diff shows which claims became
    measured.
  - Recorded here after the fact. The module reached `main` inside another commit; see the entry under
    **Fixed** for why, and for what that cost.
- **A note on what a red gate will mean on a day nobody has reached yet.** The probe registered
  against the FPolicy / S3 Access Point errata is `retraction`, and the most likely cause of it firing
  is that **a later ONTAP began accepting `s3` as an FPolicy event protocol** — today only `cifs`,
  `nfsv3` and `nfsv4` are accepted and `s3` is refused. That is progress on the cited side, not a
  withdrawal and not a defect in the errata, **and the entry here still has to be rewritten.**
  - Written down because the role vocabulary has two values and neither says "the cited side learned
    something". The change that would have put this in the failure message was closed unmerged as
    plumbing, so **the warning goes where the reader is instead of into the tool.**
  - The same event fires the citing repository's gate too. Forewarned by that repository, which
    reached the conclusion from the other direction: **both gates go red, both are correct.**

- **A fourth 業種横断 row in the reading-order table, for file-system operations.** A sibling asked
  which row its OPS patterns map to and declined to invent one, on the grounds that the division is
  this repository's to make. Thirteen of its READMEs had no back-link because of it.
  - The row reads `運用` then `コスト`, decided by reading the six patterns rather than the request:
    `capacity-rightsizing`, `cost-optimization`, `storage-efficiency` and `tiering-optimizer` are
    capacity and cost, `snapshot-lifecycle` is retention, and only `qos-monitoring` is performance.
    **Four of six land in cost**, so the nearest existing row — 通信, which reads `運用` then `性能` —
    would have sent an operator to the wrong second module.
  - The judgment column names the one that decides whether the work is worth doing at all: **whether
    reducing usage changes the bill depends on provisioned versus consumed.** It points at the cost
    decision tree, whose first branch is exactly that.
  - **Every one of those six patterns carries a caveat that its number is an operational guide rather
    than a benchmark or a bill.** That is stated in the row, because a reader arriving from a tool that
    produced a figure is the one most likely to treat it as measured.
  - **The table's own instruction had to be amended, not just extended.** It says a row is chosen by
    workload shape, and operations is not a workload — it is what is done *to* a running file system.
    The three existing 業種横断 rows were already concerns rather than shapes, so the instruction was
    loose before this row; it now says so.
  - **The matching section in the per-industry index arrived separately, in #203**, along with a first
    version of this row that this change replaces. The three existing 業種横断 rows each have such a
    section, so a row without one would have been the only cross-industry entry with no material behind
    it; it indexes the sibling's `operations/` directory and returns to the cost decision tree and two
    notes. **That commit carried no CHANGELOG entry, so this is the record for both halves** — two
    sessions worked the same request in parallel, and the duplicate is what made the row land twice.
- **The four directions of cross-protocol visibility, and the one value in them that must not be
  quoted.** A pipeline that writes through one protocol and reads through the other waits, and how
  long depends on which way round it is. Measured on Amazon FSx for NetApp ONTAP: S3 Access Point
  `PutObject` → Origin NFS read **p50 3 ms**, → FlexCache NFS read **8 ms**, NFS write → FlexCache
  **6 ms**, and the slow direction, NFS write → S3 Access Point `GetObject`, **44 ms** (2026-08-09,
  ap-northeast-1, ONTAP 9.18.1P3D1, `SINGLE_AZ_1` / 128 MBps, NFSv3, `actimeo=0`, 64 B, concurrency
  1, boto3 persistent session, `n=30`). Cited, not re-measured.
  - **The excluded value is p50 873 ms for that same direction.** The source record retracted it
    itself: it was measured by launching `aws s3api get-object` per iteration, so **process start and
    the TLS handshake are inside every sample** — about 20x the corrected figure. Quoting it would
    put the cost of a measurement method into a design as a property of the product.
  - **A reader's mount options move the observed number by 300x.** Deletion propagating from S3 to
    NFS is **7 ms** with `actimeo=0` and **2,171 ms** with the default (`acdirmin=30` /
    `acdirmax=60`) — same file system, same operation. So "propagation is slow" is a claim about the
    client until the client is ruled out. The note also says plainly not to make `actimeo=0` a
    production default: it is a measurement setting.
  - **Amazon S3 Files measured by the same method for contrast**: S3 → file **1,533 ms**, file → S3
    **63,769 ms**, and delete and overwrite land in the same order of magnitude (64,941.5 ms /
    64,975.9 ms). Presented as which direction sits on the critical path, not as a ranking — the
    source states its mount options are not matched, and latency is one axis among several.
  - Requested by a sibling repository's coverage report, which found this Playbook cites its
    performance findings and **none of its behaviour findings.** Measured against the tree: most of
    that list was already carried from another sibling, and propagation was the real gap.

- **A tracked `pre-push` hook, because `git commit` is not the only way a commit appears.** Measured
  on git 2.54.0 with pre-commit wired, confirming in each case that a commit was actually created:

  | Operation | Commit | pre-commit |
  |---|---|---|
  | `git merge --no-ff` | created | **did not run** |
  | `git cherry-pick` | created | **did not run** |
  | `git revert` | created | **did not run** |
  | `git rebase` (conflict resolved) | created | **did not run** |
  | `git commit` (control) | created | ran |

  - The control is load-bearing: without it, four zeros are indistinguishable from a probe that never
    wired the hook. The first run had `cherry-pick` creating **no commit** — the setup picked a merge
    commit — so that row stayed unverified until it was redone.
  - **The rebase path is hit on every pull request here.** The CHANGELOG's top entry conflicts on
    every merge to `main`, so each branch gets rebased at least once, and resolving that conflict is
    an edit no hook saw. Reported by a sibling repository, which enumerated the four paths after
    hitting the rebase one.
  - Push is the choke point downstream of all four, and git reads the hook's own exit status, so no
    pipe upstream can hide a failing gate — the property that made running the gate from pre-commit
    worth its seconds.
  - **A deletion-only push and a no-op push skip the gate**, with the zero object id matched by
    *length* so a SHA-256 repository is not silently different. Demanding a gate verdict for a push
    that carries no content would mean waiting to delete a merged branch, or a habit of bypassing
    the hook.
  - `SKIP_GATE=1` is the same variable pre-commit honours. Two names for one decision is a way to
    have the override not work when it is needed.
  - Verified end-to-end with a real `git push`: refused on a red gate with the log path named, pushed
    under the override, and a branch deletion allowed with no override at all.
- **`docs/agent/cross-repo-probe-contract.txt`: the probe check runs here and nowhere else, so a
  sibling rewording a claim we cite could not see it until our CI failed.** 42 registered strings are
  now published, generated from the citation table and compared by `make cross-repo`, so the side that
  owns a claim can check before committing a reword instead of learning from someone else's red gate.
  This is the mirror of the anchor contract, which runs in the other direction. Requested by a sibling
  repository, which noticed the asymmetry while confirming a probe report of its own.
  - **The role a probe plays is now a column, not prose.** `retraction` or `reread`, and any other
    value is rejected — the reading side branches on it, and an unrecognized value most likely means
    the row gets ignored, which is worse than no contract because the row still looks covered.
  - **The criterion narrowed from "the claim has a width" to "the probe quotes the minimum or maximum
    of the cited document's measured set", and that reclassified a row nobody had looked at.**
    `3,551〜5,149 MB/s` is the same shape as the range already labelled — both are rewritten by adding
    a measurement, while a two-point ratio (`0.18 倍`, `45% 違った`) and a single observation
    (`12,173 MiB/s`) are not. **Marking more probes `reread` costs retraction detection on those
    claims**, so the narrow rule is the conservative one.
  - **An absence claim is a third shape and stays `retraction` deliberately.** "The column is not in
    the specification table", "not stated in public documentation" — when one of those stops being
    true, the guidance resting on it changes, and that is something to be stopped by rather than
    warned about.
  - **Fixed a contradiction this exposed inside the repository.** `check_cross_repo.py` refused "a
    separate machine-readable copy" while `check_anchor_contract.py` calls a second copy the
    mechanism. What is refused is a **hand-maintained** copy: generated plus compared is what makes
    the second copy safe, and the docstring now says which.
  - The citing file is deliberately absent from the published file. Which of our documents leans on a
    claim is our problem; the other side needs the set of strings it must not silently reword.

- **`make workflow-observability` and a pre-merge hook: a workflow no pull request runs was being
  merged unobserved.** `cross-repo-external.yml` has `schedule` and `workflow_dispatch` only, so a
  change to it merges with **every check green and none of them about it.** The symptom was already
  recorded in an issue before the cause was — two stale entries survived while the scheduled run
  worked, because nobody read its result.
  - The verdict is **`ask`, never `block`**. Dispatching needs the branch pushed first, so a person
    drives push → dispatch → read → merge.
  - **The argument against `block` was demonstrated, not reasoned.** The first hook resolved the
    script through `git rev-parse` in the hook process's working directory, which is not the
    repository, so it failed on every shell command and blocked unrelated work. Removed within a
    minute.
  - Reported by a sibling repository, with two bugs to avoid. **`\s{0,4}` for indentation** loses
    every trigger after the first while the selftest stays green; it did not reproduce here because
    triggers are intersected with a known set. **A pinned count drifting from the scan** — so the
    assertion over the real workflows is a property, not a number.
  - A mutation removing the `^` anchor from the `on:` extractor **survived**, and a case with the
    word appearing mid-line was added to kill it. Three parser mutations now killed.
- **The open question about whether an access point operation is counted by the rename and delete
  counters.** The volume is a NAS volume so the parameters apply, but **whether the counters see
  operations arriving over S3 is a separate matter, and no statement about it was found** on the
  reference read here. Recorded as unknown rather than as "they do not" — a sibling reported wording
  about NAS-only validity that could not be located on that page, so it is not transcribed.
- **The mutation harness asserted a target string was present, not that it appeared once.** The
  replacement is bounded to the first occurrence, so a second copy of the same source string leaves
  half the detector intact — and **that direction is quieter than survival**: the test still fails, the
  mutation reads as `killed`, and the guard looks protected while one site is unguarded. Zero was
  already caught; two was not. **Exactly one is now required**, and the check was confirmed by pointing
  a mutation at a string that occurs seven times.
  - Reported by a sibling repository, which had the identical bounded replace and the identical missing
    half.
- **Three mutations added, one of them found by a technique worth reusing: a comment that forbids
  something is a mutation candidate.** `audit_public_output.py` says *"Do not replace them with `\b`"* —
  applying that restores the original CJK defect exactly, and it is now killed by the suite rather than
  merely written down. **If such a mutation survives, the comment was a claim nobody enforces.**
  - The other two: the pinned-ref exemption removed from the self-path check (a gate that fires on a
    correct link gets an allow marker rather than a fix), and the own-org path check removed.
- **Recorded that the unit of copying is a trade-off.** A sibling copies a *single file*, which makes a
  fixture leak structurally impossible and makes any detector whose selftest needs a fixture
  untestable. Copying the tree keeps every detector testable and accepts that a fixture can
  participate. **The control is what makes that safe** — a copy that cannot pass its own tests yields
  no verdict.
- **The 625 MBps divisor was described as reasoning when it is documented.** Both FSx for ONTAP block
  procedures state "the Amazon EC2 single client maximum of 5 Gbps (~625 MBps)" verbatim, as the
  preamble to the step that adds sessions. **The divisor is `documented`.** What is unverified is two
  other things, and the note now separates them from it: **linearity** (whether n sessions deliver n
  times one, unmeasured) and **whether the divisor matches measurement**.
  - **On file protocols it does not.** Single-connection results on the same file system, client type
    and instrument reached **94.7%** and **91.9%** of 625 MBps. **Dividing by 625 therefore under-counts
    sessions by about 5%**, so the note now says to add one session rather than round up — rounding
    leaves zero headroom whenever the division is exact.
  - **Block is still unmeasured, and the file numbers are not transferable.** The note says so
    explicitly: what can be claimed is "file protocols came in 5 to 8% low, block is unmeasured".
    **"AWS states 625 MBps" and "625 MBps was measured" are different claims.**
- **AWS's own arithmetic for eight sessions does not match the paths the same procedure creates.** The
  text reads "8 sessions per initiator **per ONTAP node**", and an SVM has an iSCSI LIF on both nodes,
  so `nr_sessions=8` produces **16**. The stated aggregate is **40 Gbps = 8 × 5**, not 16 × 5. **Which
  counting the figure refers to is not decidable from that page.** The note now states that its own
  "8 sessions" means the `nr_sessions` value and that the path count is twice that — the difference is
  a factor of two in what gets provisioned.
- **Twenty-one links into a sibling repository were verified by nothing, and a comment said they were
  handled.** The citation pattern documented tree links as out of scope "because `check_links.py`
  already resolves them" — that check **skips every `http(s)` URL unless `--external` is passed, and
  `--external` was wired into no workflow.** The comment is what made the gap look deliberate.
  - This was the second defect recorded alongside the DEAD verdict two releases ago: *a 404 is what a
    link checker catches, so if this gate found it, no link check covered that path.* **It stayed open
    because it was written down.**
  - The split is on **what a failure means**. A path into this repository resolves **offline, per
    commit**. A path into another repository in this account resolves in the **scheduled** run and
    **fails** there. A vendor URL runs scheduled and **non-blocking** — that is the reason external
    checks are opt-in, and **it does not transfer to a 404 we caused.**
  - `make links-external` now runs in the scheduled workflow with `continue-on-error`, so vendor
    reachability is observed without gating anything. Before this it ran nowhere at all.
  - Break case added and a mutation registered: removing the new check makes the break case pass, and
    the mutation harness fails when it does.
  - **A skipped control now skips the mutation instead of asserting through it.** Without a token the
    network case skips, and under the mutation it would skip too — so "not run" would have read as
    "not detected". A green run that verified nothing is the exact failure the harness exists to
    prevent, so it says which mutation it could not verify and why.
- **The `never-seen-before` extension threshold was read wrong, and the case built on it does not
  stand.** It is not "5 distinct extensions in 48 hours". The CLI reference states that when a new
  extension is observed and **that extension** accounts for the threshold number of create/rename
  operations **for that duration**, it is reported as an attack. So the count is per extension — the
  test exceeded it at 100 to 1,000 files each — and **the 48-hour duration condition was not met**,
  because the burst lasted seconds and the observation lasted thirty minutes. **A 30-minute
  observation cannot test a 48-hour condition.** The case shows the design could not exercise the
  input, not that exceeding a threshold is insufficient.
- **The surge basis is documented, so "unconfirmed candidate explanation" understated it.** The
  comparison is against **the historically observed value**, not an absolute rate, in the same
  reference. A freshly created volume has no history, which means the rename and delete cases may
  have measured **the absence of history** rather than any property of the mechanism. Still
  unconfirmed by measurement — but **the retest design follows from it: build history first.**
- **The access path was missing from the record.** All four cases were written over **NFSv3**. SMB and
  the S3 access point were not measured, which matters because path difference is the question
  another repository is asking.
  - Corrected after a sibling repository read the same reference and found the threshold sentence.
    **Two readings of one parameter name, and the one that made the result sound stronger was mine.**
- **The version scoping added for ARP's learning period was wrong for FlexGroup, in the direction
  that produces a wrong plan.** It said 9.16.1 and later needs no learning period, naming NAS and SAN.
  The vendor's support table is two-dimensional: the pre-trained model covers **FlexVol from 9.16.1,
  FlexGroup from 9.18.1, SAN from 9.17.1**, while the original model — the one with the 30-day
  learning period — covers **FlexVol 9.10.1 to 9.15.1 and FlexGroup 9.13.1 to 9.17.1**. So a
  **FlexGroup on 9.16.1 or 9.17.1 is on the original model and does need the learning period**, and
  the previous wording told that reader the opposite. The 30-day mode is for NAS FlexVol, with an
  auto-switch available from 9.13.1.
- **"ARP detects writes through the access point" did not say what it detected on.** The only observed
  detection reason was high entropy. Rename and delete rates are detection inputs too, but their
  thresholds are surge-based and do not behave the same way, so the measured result was being read
  wider than it was. Now states the reason, the date, and the version, in both places that carry it.
- **The layered-defence table called detection "not recovery" and left out that it is also not
  blocking.** The documented response is warn, snapshot, administrator classification; there is no
  write-refusal step.
- **The note foreclosed a design that works, by calling two different things "index-side".** It
  offered "split the index by permission" and "carry permission metadata and filter at search time",
  then concluded that **both are index-side design**. Those are three positions, not two, and the
  third one — **deciding after retrieval, on the retrieved chunk's metadata** — is where an
  implementation actually puts it.
  - Confirmed against an implementation via a cross-repository issue: ingestion goes through an
    FSx for ONTAP S3 Access Point, `Retrieve` is issued with **no filter at all**, and the caller's
    identity is matched against chunk metadata **after** retrieval and before generation. The
    index-side filter exists in that codebase and is unused.
  - **The single-identity constraint this note describes still holds there, and is not circumvented.**
    The access point identity authorizes ingestion and scanning; it does not authorize the end user.
    Permissions are **re-derived into a separate index**, and that index is not a projection of the
    ACL — it comes from an administrator-maintained mapping.
  - **Trade-offs are stated symmetrically, including for the option with an implementation behind
    it**: it is only as correct as the permission index, an ACL change on the volume does not reach
    it unless something rebuilds that index, the index is not scoped by authorization so a missing
    decision layer exposes everything, and retrieved counts depend on the candidate set before the
    decision. **The recommended option's constraints are the ones most likely to be dropped.**
- **A sentence said scoping "must" be designed into the index.** Corrected to say a mechanism
  separate from the file ACL is required, and that where it sits changes where the boundary is.
- **`pr-verify` had the defect it was written to fix, one layer up.** It exists because
  `gh pr checks` answers about the latest run rather than the current head. Called straight after a
  push, the API still reports the **previous** head, so every lookup keyed on a SHA that was correct
  and stale. That happened four times in one session. Twice the old SHA had failed, so the answer was
  "not safe to merge" and the wrong reason went unnoticed — **had the old SHA passed, this would have
  cleared a merge for a commit it never examined.**
  - A stale answer is not a verdict, so it now fails rather than passes.
  - **The comparison is scoped to the case where the checked-out branch is the pull request's
    branch.** The first version compared unconditionally and refused every run from `main` and
    against anyone else's pull request. **A check that refuses ordinary use gets worked around**,
    which is the failure the command exists to prevent. Both directions are tested, and both were
    confirmed by hand: a differing branch name proceeds, a matching name with a differing SHA
    refuses.
  - Both git lookups route through one helper that scrubs `GIT_*`. An inherited `GIT_DIR` would
    report another repository's HEAD and invent a mismatch that refuses everything — the same
    inheritance that fabricated a committed file here.
- **A dead repository name was reported as "cannot resolve", which is what a rate limit reports
  too.** 404 and 403 both arrive as `HTTPError`, so branching on the exception type collapses a
  verdict about the **name** into a verdict about the **request**. The check now classifies on the
  status code and reports three severities — DEAD (404), INCONCLUSIVE (403 or an outage), RENAMED —
  all still non-zero.
  - **The tell is asymmetry in arrival**, named by a sibling repository: a rename or a dead link
    appears one repository at a time, while rate limiting appears for **every** name at once. Treat
    403 as a stale name and one throttled run reports the whole tree as stale, which is how a gate
    teaches people to ignore it.
  - **A DEAD finding means two defects.** A 404 is precisely what a link checker catches, so if this
    gate is the thing that found it, no link check covered that path. The message says so. Here the
    external link check is opt-in, so that second defect is real and still open.
- **`make hooks` replaces the instruction to run `git config` by hand, and reports the state neither
  side had named.** A global `core.hooksPath` takes precedence in any clone that has not set the local one, so
  the tracked hook is present, correct, executable — **and never runs.** That clone looks protected,
  which is worse than having no hook. It fires on this machine.
  - **Activation cannot be enforced from inside the repository**, and asserting the config value in
    CI would be red by design. The tests stop at "the hook is fit to run": tracked, executable, and
    still invoking the gate. A test records that boundary rather than checking a value.
- **An interim handling was listed that this repository had already said was unusable.** The
  workaround for `UploadPartCopy` returning `NoSuchKey` was given as "keep percent-encodable
  characters out of the copy-source key", and the paragraph below it said that is incompatible with
  any prefix layout using `/`. **Both statements were true and they were two lines apart.** A
  handling that cannot be adopted is not a workaround; it is the fact that the path is unusable.
  - It would also **outlive the defect**. That is the argument this note already made about limiting
    tag values to ASCII, and it was not applied to the row beside it.
- **Whether a workload reaches `UploadPartCopy` at all is decided by a configuration value, not by
  whether the code calls it.** Hadoop documents `fs.s3a.multipart.threshold` as controlling "the
  partition size in renamed files, as rename() involves copying the source file(s)" — so **a rename
  is not always one `CopyObject`**, and an output part above the threshold becomes an
  `UploadPartCopy`. Reachability follows from three settings together (the threshold, the output
  part size, and whether any output committer is configured), so **no single one of them answers
  it.** Keeping parts below the threshold is the one interim handling here that reverses cleanly.
  - Reported by the repository that runs an implementation with all three settings. This repository
    was judging reachability by API name, which cannot see it.
- **The reason given for needing a collector per site did not survive contact with an implementation.**
  The note attributed it to crossing a site boundary. **What decides it is the direction the connection
  is opened.** Pull paths centralize across sites — one Harvest instance scales to 40+ file systems in
  AWS's own sizing, management endpoints arrive as a list, and the audit-log Lambda needs no VPC config
  at all, so adding a site is a parameter change. **Exactly one mechanism forces a collector per site:
  FPolicy**, because ONTAP holds the external engine's IP in `primary-servers` and the ingress comes
  from the SVM itself. No routing fixes that.
  - **So "network change or architecture change" has different answers per path, and the paths are hit
  in a fixed order.** Reachability breaks first, silently, as a timeout. Authorization breaks second.
  An earlier entry attributed one `HeadBucket` / `ListObjectsV2` split on an AD-joined SVM to domain-controller
  reachability, but the current audit found no public source or complete tracked reproduction for that universal
  explanation, so it remains `open`. Throughput never appeared. A team therefore concludes "network change"
  and **is right until it adds FPolicy**, which makes the earlier answer narrow rather than wrong.
  - Answered by the repository that holds the collection stack. **It could not measure a cross-site
    deployment either**, so the mechanism is `documented` and the deployment stays unmeasured.
- **A citation was recorded as pending rather than gated, because the cited work is uncommitted.** A
  probe can only stand on a string that exists in the cited file, and roughly 67 files were uncommitted
  on the other side when the answer came. **An issue comment is durable and public but is not a file**,
  so this citation cannot detect a retraction. `cross-repo-index.md` now has a section for that state —
  **the alternative was loosening a probe to make the gate pass**, which is how a gate stops meaning
  anything.

- **`make allow-budget` keeps the set of audit allow markers shrink-only.** Every marker silences a
  detector, and **adding one looks identical to fixing the problem it silences, because the audit
  passes either way.** The failure is a check that quietly stops covering something, not a crash.
  - Baseline: `docs/agent/allow-marker-budget.txt`, generated, `path<TAB>category<TAB>count`.
    **Counting per file and category rather than per line** keeps it stable — line numbers move on
    almost every edit here, and a baseline that churns is one nobody reads. Currently 42 entries,
    81 markers.
  - **Two verdicts fail, for opposite reasons.** `added` is a silencing nobody signed off on.
    **`stale` is the quieter one**: a budget recording more than exists breaks nothing today, and
    that surplus is headroom that lets the marker return without a word.
  - `allow_verdict()` is a pure function, so the rule is a truth table rather than a source
    assertion, and **two mutations are possible and killed** — dropping either verdict. Ten total.
  - **All three outcomes were exercised against the real tree**, not just the clean pass: adding a
    marker exits 1, inflating the baseline exits 1, regenerating returns to 0.
  - **Not added to the command list in `AGENTS.md`:** that list is 70 bytes from its size budget, and
    enumerating Makefile targets in prose is the drift this release documents elsewhere. `make help`
    reads the Makefile, so it cannot go stale, and the failure message names `--write` itself.

### Confirmed

- **The claim that on-premises dashboards do not transfer held, and was verified independently.**
  19 / 8 / 10, with ONTAP's Disk category unsupported. **The sibling's own README had listed four Disk
  dashboards as supported from an uncited hand-written list**, with a script that created a folder to
  import them into. Bounded rather than contradicted: **a metric set can be extended by publishing your
  own**, so the claim is about the managed service's published set, not about there being no way.
  **Quota is the wrong example of that, which this repository got wrong first**: AWS lists
  `ONTAP: Qtree` among the supported 19, and the sibling's own metric fills a gap in the *CloudWatch*
  set instead. Cited against the Harvest route it attaches a wrong reason to a right conclusion.
- **The hook added last commit refused this one, and it was right: the trunk cases were reporting on
  their environment.** `test_precommit_hook.py` inherited `GIT_*` from its caller. Under a real
  pre-commit hook that means an exported `GIT_DIR`, which did two things — `git symbolic-ref` in the
  scratch repository answered for the outer one, and **`git init <path>` re-initialised the outer
  repository instead of creating the scratch one.** The scratch directory was then not a repository,
  HEAD read as `detached`, and no trunk branch was ever seen: the cases passed while proving nothing.
  - **The first fix was itself an instance of the defect** — it stripped the variables only for the
    hook invocation, leaving `git init` to inherit them and still write to the real repository. The
    environment is now built before anything runs, and a `re-init` warning raises rather than being
    swallowed, because that warning was the only visible trace.
  **Quota is the wrong example of that, which this repository got wrong first**: AWS lists
  `ONTAP: Qtree` among the supported 19, and the sibling's own metric fills a gap in the *CloudWatch*
  set instead. Cited against the Harvest route it attaches a wrong reason to a right conclusion.
- **The claim that Harvest has no remote-write path held**, corroborated by an implementation of the
  hop it implies (ADOT sidecar, `prometheusremotewrite` with SigV4 to Amazon Managed Service for
  Prometheus). **That implementation also contained the blind spot this note predicts**: the ADOT
  container is `Essential: false` and the Harvest health check is commented out, so collection keeps
  running while remote-write is dead and the task still reads as healthy.
- **The only pre-commit hook lived in a global `hooksPath`, so it existed on one machine.** AGENTS.md
  already says this about the irreversible-ops guard — a hook outside the repository is invisible to
  collaborators and drifts — and the repository was in that state anyway. There is now a tracked
  `.githooks/pre-commit`, wired with `git config core.hooksPath .githooks`.
- **`make all`'s exit code was consumed by a pipe, twice, and a commit followed on a red gate both
  times.** `make all | tail` returns *tail's* status. CI caught both, which means the only thing that
  worked was the check downstream of the mistake. The hook now runs the gate itself: git checks the
  hook's own exit code, so no piping upstream can hide a failure. `SKIP_GATE=1` overrides it, and
  `ALLOW_TRUNK_COMMIT=1` overrides the new refusal to commit on `main` — both tested in both directions,
  because a hook that blocks ordinary work gets switched off.
- **The role-label list mixed job titles with fields of practice, so `（FinOps 観点）` was rejected while
  `（Reliability/Ops 観点）` passed.** The rule exists because a job title implies that a person in that
  role reviewed the content; a field name implies nothing of the kind. Bare `FinOps`, `AppSec`, `DevOps`
  and `SRE` are gone, which costs no coverage — `FinOps Engineer` is still caught by the title suffix,
  and there is now a test in each direction saying so.
  - **The line was drawn by a sibling repository**, which relabeled its `Specialist` headings and kept
    these two deliberately. This list had the cut in an arbitrary place.
- **Documented two gate hazards that had only been recorded in code comments**: the deliberate
  disagreement over fenced blocks between the audit and the rename check, and the three occasions when a
  gate here passed because its input set was empty or narrower than its claim.
- **The rename check blanked fenced blocks, where a `git clone` URL lives.** A reader runs a clone
  URL, so it is where an old name survives longest and does the most damage. Fences are still blanked
  when scanning for citations — an example link inside one is not a claim — so the two checks now want
  opposite things from the same text, which the comments say. Also strips a trailing `.git`.
- **The rename check excluded this repository from its own scan.** If the Playbook is renamed, its own
  self-references go stale identically and nothing else reports them. Exclusion removed.
  - Both improvements came from a sibling repository's port of the check, which was better than the
    original in exactly these two ways.
- **The role-label rule matched blockquote callouts only, so a section heading passed.**
  `（Storage Specialist 観点）` as a heading was reported by a sibling; neither side's detector saw it.
  `観点` and `視点` are ordinary words, so the widened pattern requires **a role token beside the lens
  word** — 「コストの観点から」 stays accepted, and there are now tests for both directions. **A rule
  that fires on ordinary prose gets an allow marker rather than a fix**, which is how a gate stops
  working.
- **The rename check was silent on two of the seven names it was written for, and its break test
  used one of the five that work.** A case-only rename does not redirect: GitHub resolves repository
  names case-insensitively and serves the requested casing with 200, so comparing the final URL after
  following redirects reports the old casing as current. `vmware-migration-ec2-ontap` and
  `ontap-edge-to-cloud-ai` both passed. Now asks the API for `full_name`, and all three forms are
  covered by tests including the case-only one.
  - **This was found by the repository on the receiving end of a cross-repo issue**, not here.
    Proving a detector fires on one member of a family says nothing about the rest of the family —
    which is a rule already written down here, and was not applied when the check was built.
- **A citation probe reported clean while the claim it stood for had been superseded.** The probe
  `Finalize は意図的に未実施` was still present in the cited file's status line, and the body of the
  same file had been updated to record that Finalize was executed with approval. **A probe checks
  whether a string exists, not whether the document still agrees with itself.** The row now cites the
  executed result, and the index says plainly what a probe cannot detect.
- **The audit's role-label check missed the katakana form.** The pattern covered `lens`, `の視点` and
  `perspective` but not `レンズ`, so `> **Storage Specialist レンズ（…）**:` passed. No file here used
  it; a sibling repository did, which is how it surfaced. Added `レンズ` and bare `視点`.
- **"ARP による遮断は未測定" understated what is actually known: the vendor documents no blocking
  step at all.** The response is detect, warn, and snapshot. Verified directly against
  [the vendor's page](https://docs.netapp.com/us-en/ontap/anti-ransomware/index.html) on 2026-09-05,
  which describes ARP as "detecting and warning about abnormal activity". So a design that expects
  ARP to refuse a write is not waiting on a measurement — it is expecting something not in the
  documented behaviour. **Detection through an access point is measured here** (150 high-entropy
  objects recorded as suspect); blocking has to be expressed in the access point policy and IAM.
  - Surfaced by a sibling repository, which found the blocking claim originated in **its own**
    article and corrected it there. This repository had inherited the framing.
- **Added the version scoping for ARP's learning period, which was missing entirely.** The same
  vendor page states that **from ONTAP 9.16.1 a pre-trained model (ARP/AI) needs no learning period**,
  covering NAS from 9.16.1 and **SAN from 9.17.1**. A plan built on "ARP needs 30 days" is built on a
  generation-specific condition. The SAN figure also matters to the block storage module, where ARP
  had not been considered at all.
  - **The cross-repo issue this came from asserted the 30-day requirement as the reason nobody had
    measured active mode.** That premise was wrong, and it was inferred from a sibling's document
    rather than checked against the vendor's.
- **Four claims sat inside `verified` notes without a measurement behind them, and one of them
  carried an alerting instruction.** Reviewing #107 after it merged found the boundary between what
  was measured and what was reasoned had moved. The block monitoring note declared its verified scope
  as the metric inventory and the `FileServer` dimension *values*, then stated that a failover becomes
  visible in that dimension and that one node carries nearly all I/O in normal operation — ending in
  "do not alert on imbalance". Neither was measured: the failover on that same file system on that
  same date was instrumented with `nvme ana-log`, `multipath` and route-table polling, not with
  CloudWatch. **Both are removed rather than relabelled**, with pointers to the note that did measure
  the failover and to the operate-side note that explains one-sided utilization from the documented
  preferred/standby design.
  - The volume dimension is still offered as a substitute for the missing LUN dimension, but now says
    what it substitutes: **the granularity, not the statistic.** Those volume metrics are sums whose
    only valid statistic is `Sum`, so a per-LUN latency dashboard built on them cannot show a tail.
  - "Build your own against ONTAP" now points at `domains/observability/` first, which catalogues the
    routes — including that Harvest's AWS-supported dashboards contain a LUN one.
- **Two notes carried measured numbers under `documented` frontmatter**, so `make lint` passed while
  every consumer of the frontmatter described them as documentation-sourced. The one whose own
  measurement it was is promoted to `verified` with the date, Region and version its body already
  stated. The other kept `documented` and **the numbers were moved out**, attributed to the note that
  measured them — a note should not restate a figure it did not take.
- **Three absence claims asserted more than had been checked**, one of them in a note's title. "AWS
  documents neither CHAP nor portsets" now names the date and the pages searched and says plainly that
  the search was not exhaustive; "NetApp does not deprecate portsets" becomes "no deprecation notice
  was found, which is not the same as confirming there is none"; and a term's absence from a
  multi-page guide is narrowed to what the single cited page shows.
- **A documented figure was mapped onto a measured one across different start points.** AWS scopes
  "typically under 60 seconds" from *failure detection to promotion of the standby*; the measured
  66 seconds runs from the API request, which starts earlier, has no failure to detect, and exceeds
  the documented value. The correspondence is dropped and the 66 seconds is reported on its own terms.
  Recorded alongside it: the same AWS page calls this "a few minutes" where the measurement was
  22 minutes.
- **An uncited timeout was doing load-bearing work.** A 7-second consistency-group limit appeared
  three times — as the yardstick for a 0.52-second fence, as an unobserved failure mode, and as the
  margin a reproduction step measures — with no source. **The value is removed**; the note now says a
  limit exists, that its value is not established here, and that the margin is therefore unknown.
- **The decision tree cited a note that does not mention the fact, and its kernel check could not
  distinguish enabled from disabled.** The port-8009 row pointed at the Multi-AZ note, which contains
  no occurrence of 8009 or 4420, and labelled it `verified` when the fact is `documented` elsewhere in
  the repository. Repointed. And `grep CONFIG_NVME_MULTIPATH /boot/config-$(uname -r)` prints
  `# CONFIG_NVME_MULTIPATH is not set` and exits 0 on a kernel without it — the same visible result as
  having it. Replaced with `grep -q '^CONFIG_NVME_MULTIPATH=y'`, and the device-level check that
  actually established the finding is now a step of its own.
- **The failover measurement now says what it did not record**: the tool that issued the writes,
  whether the target was a raw device or a file, and **which of the two NVMe device nodes the writes
  held** — the last being the explanation the note itself rests on. The 423.8-second outage is marked
  as derived from the timeline rather than observed. Also corrected: a six-hour minimum between
  throughput-capacity changes was written as "one measurement per environment", which is a stronger
  constraint than the documentation states.
- **A password containing `"` or `\` was silently truncated before it reached ONTAP, and an
  authentication failure had no message.** The example scripts hand curl the credential through
  `--config`, whose parser ends a double-quoted value at the first unescaped quote and drops a lone
  backslash. Measured with `--libcurl` on curl 8.7.1: `pa"ss` arrived as `pa`, `pa\ss` as `pass`,
  no warning either time — and Amazon FSx accepts both characters in an `fsxadmin` password, so the
  reader could not be told to avoid them. The value is now escaped, verified against real curl for a
  quote, a backslash, both together, `#`, and spaces.
  - **The HTTP status was never checked.** `curl` ran without `--fail` and the status was discarded,
    so a 401 reached `jq` as a non-JSON body: `jq -e` failed inside an `if` and was ignored, then the
    next `jq -r` exited under `set -o pipefail` and killed the script with nothing said about
    authentication. The status is now captured and 401/403 is reported as a rejected credential.
- **The quickstart created about $966 per month of resources and said nothing about cost.** The
  prerequisites listed the VPC, the endpoints and the CLI permissions; the teardown was the last
  section of a 280-line document. Both quickstarts and the example README now carry the figure before
  the first `create-stack`, with the note that **about 80 percent of it is throughput capacity**, so
  lowering the storage size does not help. Rates from the AWS Price List API for `ap-northeast-1`,
  On-Demand, retrieved 2026-09-06; the monthly totals are arithmetic on the defaults, not amounts read
  off a bill.
- **The teardown skipped its own delete step and did not give the ONTAP calls.** `iscsiadm -m node -U
  all && … -o delete` skips the delete when there are no sessions, because `-U all` exits 21 — the
  same exit-code class the scripts themselves handle. Split into separate lines, and the three ONTAP
  DELETE calls are now written out rather than described, in a directory whose premise is that those
  calls have no AWS API.
- **`CREATE_COMPLETE` did not mean the client was ready, but the template said it did.** There is no
  `CreationPolicy` and nothing calls `cfn-signal`, so the stack completes while `dnf install` may
  still be running and its failure is only in a log file. The comment now says what to check on the
  host instead of claiming readiness. Also corrected: `VolumeSizeBytes` described the snapshot reserve
  as leaving "room for snapshots" while `SnapshotPolicy` is `none` — the reserve exists, nothing
  schedules a snapshot into it.
- **Two gates were hidden by narrowing `PATH` to `/usr/bin:/bin`, which is not a reliable way to hide
  a tool.** `shell` and `cfn` were moved to an empty `PATH` for that reason; `markdown` and `secrets`
  were left behind, asserting only a non-zero exit. With no `PATH` the recipe dies at 127 whether or
  not the guard exists, so deleting either guard left the test passing. Both now use an empty `PATH`
  and require the message naming the missing tool — confirmed by deleting `make markdown`'s guard and
  watching the test fail on the message rather than on the exit code.
- **Every diagram label was too small to read, and no gate said so.** The figures were authored at
  `fontSize=11` on a 1220px canvas. A reader's column is about 880px wide, so the image was scaled to
  0.72 and the labels arrived at roughly 8px — half the surrounding body text, and the measured
  figures inside the 補足 box were guesswork on a laptop. `fontSize=11` reads as unremarkable in a
  style string, and the exported PNG is inspected at full size, so nothing in the review path was
  looking at the number that mattered.
  - The floor is now stated in terms of what a reader sees rather than what the source says:
    **effective size ≥ 14px after scaling to 880px, and `fontSize` ≥ 16 regardless.** The second half
    stops the first from being satisfied by shrinking the canvas. `make diagram-fonts` enforces both
    and is part of `make all`; `scripts/tests/test_doc_gates.py` fails if it stops rejecting an 11px
    label.
  - Raising the number alone would have traded unreadable labels for collided ones, so the figure was
    rebuilt: the canvas is **810px instead of 1220px** — narrow enough that no scaling applies at all,
    which is why 16 suffices — the two Regions are **stacked rather than side by side**, and the two
    paths hold consistent columns (AWS Backup left, the FSx for ONTAP native path right) so the
    `CopyBackup` edge is one straight line instead of a dog-leg running alongside the copy-rule edge.
    Effective label size went from 8.2px to 16.0px.
  - **The in-figure 補足 box is gone, along with the `Note` shape that drew it.** Nine lines of the
    densest text in the image, every measured figure of which already appeared in the prose of
    `backup-copies-across-regions-and-accounts.md` — so this removed a duplicate that had to be kept
    in step by hand, not a fact. Removing the mechanism as well as the content is deliberate: a
    `Note` shape left in place is an invitation to put the next wall of text into a picture, where it
    cannot be searched, selected, translated or reached by a screen reader.
  - **Published blog posts are unaffected.** They reference the PNGs by pinned commit SHA, so they
    still show the previous rendering. Re-pointing them is a separate decision.
  - **Six ways to break the floor while the gate reported the file compliant were closed before this
    shipped**, found by reviewing the gate rather than by running it. The one that mattered most is
    the default path: draw.io writes no `fontSize` when the label uses the application default, so
    dropping a shape in the app and typing a label produced a 12px label the gate read as silence.
    An absent size is now read as 12. Also closed: a `<diagram>` holding compressed content, which
    has no `mxGraphModel` and so was *counted among the files meeting the floor*; a label held on an
    `<object>` / `<UserObject>` wrapper rather than on the cell; a model-level `defaultVertexStyle`;
    `pageWidth="0"`, where a falsy-width guard disabled the effective-size floor entirely; and an
    SVG width regex that could match an inner element.
  - **The debt file records a count per path, not just a path.** Listing a bare path made the ratchet
    operate on the number of *lines*: once a diagram was listed, a second small label in it was
    tolerated in silence, so the file shrank while the debt behind each line grew. Any movement in
    either direction now fails, which is what puts it in front of a reviewer.
  - The gate is in `COPY_SETS`, so the claim that it runs where it is copied is now tested, and its
    root resolution no longer assumes it sits one directory below a repository root — staged flat, it
    used to walk the directory *above* the copy.
- **The sibling-repository rename sweep was declared complete over five files that still carried an
  old name.** Four documents in `domains/observability/` plus its English README linked
  `fsxn-observability-integrations`, which GitHub still resolves by redirect, so nothing looked
  broken. A fifth link, `fsxn-s3ap-serverless-patterns`, returned 404 with no redirect at all — that
  name was never a former name of anything, so it was wrong the day it was written. It now points at
  the file portal UI under `FSx-for-ONTAP-S3AccessPoints-Serverless-Patterns`, which is what the
  sentence around it describes.
  - **The module carrying them was added after the sweep, not missed by it.** `domains/observability/`
    landed a day later and the old names came in with it. A one-time correction cannot hold a naming
    rule; only a gate can, which is why `check_repo_names()` exists.
  - **That gate had never run.** It is deliberately outside `make all` because it needs the network,
    and its scheduled workflow was added hours before these five were found, so the weekly cron had
    not yet fired. They surfaced only because `make cross-repo-external` was run by hand while
    working on something else. **A gate that has never executed is not yet evidence of anything**, so
    the workflow was dispatched manually rather than waiting for Monday.
  - **A redirect and a 404 are different defects and need different detection.** A redirect means the
    name is stale, which `check_repo_names()` is built to catch. A 404 means the name is fictional,
    which only fetching catches. The sibling repository solves the first case differently, with an
    allow-list of published names, and confirmed by experiment that a wrong name fails there — but an
    allow-list cannot report its own staleness, so the two approaches miss opposite things.
- **A cited claim was retracted upstream while this change was in review, and the gate caught it.**
  The performance note said three single-connection measurements across two products all hit the
  same ceiling — the EC2 per-flow limit. The sibling project has since corrected that: **Amazon EFS
  at 499.79 MB/s matches EFS's own documented per-client quota of 500 MiBps, not 5 Gbps.** Similar
  figures, different causes.
  - **The two remedies differ, which is why the error mattered.** Added connections pass a per-flow
    limit and do not pass a per-client quota, so the triage tree was routing readers of other
    storage services to a fix that cannot work for them. The tree now splits on which service is
    being measured before it gives that advice.
  - The 1.18x spread between products is a ratio of two different ceilings, not two readings of one.
  - **This is the first time the citation gate paid for itself.** `make cross-repo-external`
    reported the probe gone; nothing else would have. Registering the citation is what made the
    retraction visible.
  - Four probes were bare identifiers — `nconnect`, `tcp-max-xfer-size`,
    `max_connections_per_session`, `auto_vdbench` — which survive any rewrite that reverses the
    finding, the one property the index says a probe must not have. Replaced with claim-bearing
    literals.
- **`evidence: documented` was being used for a sibling project's measurement, which the policy did
  not define.** `docs/ja/evidence-policy.md` defined the tier as vendor or AWS documentation. It now
  covers a cited measurement explicitly, with the three conditions that come with one: transcribe
  every measurement condition, carry across what the source itself leaves unmeasured, and register
  the citation so a retraction is detectable. **Both `_template` READMEs told future authors to
  publish as `documented` when measurement exceeded the budget** — that is `hypothesis`, and no gate
  can catch a mis-tiered note. Corrected to say the tier follows provenance, not the reason the
  measurement did not happen.
- **The replacement session-count rule ignored the ceiling the same change establishes.** Deriving
  session count from provisioned throughput capacity at 625 MBps each gives about ten sessions for
  6,144 MBps — unreachable from a client whose NIC binds first, and 625 MBps *is* the per-flow
  limit. The formula now carries the client term.
- **A causal claim was attributed to a source that does not make it.** The NetApp KB states that
  ONTAP does not support NVMe/TCP with Windows Server; "so AWS has no page for it" is this
  repository's inference. Labelled as inference, and the KB's `on-prem/` namespace is now stated
  rather than assumed away.
- **`check_cross_repo.py` captured a citation's ref and then fetched `main` regardless**, so a
  commit-pinned citation would have been verified against a revision the reader never sees. Also
  added its two break tests — the gate had none while every other doc gate does — and a weekly
  workflow, because the external half ran only when someone remembered to run it, which is exactly
  how seven repository renames stayed invisible.
- **The resource map listed a resolved question inside its disagreements table**, with a verdict cell
  reading "this is not a disagreement". Moved to a separate table so a reader scanning for open
  disagreements does not have to read to the end of a cell to learn it is closed.
- **A sweep for the same class of error found four more, and one of them was pointed the wrong way
  entirely.** After correcting the path-count claim, every assertion of the form "the vendor does not
  document this", "this is not supported", or "these two pages disagree" was re-checked against
  primary sources on 2026-09-05.
  - **"No AWS procedure exists for NVMe/TCP on Windows" was attributing an upstream limit to AWS.**
    A NetApp KB answers the question directly: **ONTAP SAN does not support NVMe/TCP with Windows
    Server**, with Windows support limited to native NVMe disks. The workaround it gives is NVMe/FC,
    which FSx for ONTAP cannot offer because it has no FC. So the missing AWS page reflects the
    support status, not a documentation gap. Corrected in five files, including a decision-tree
    branch whose stated reason was wrong. **This is the case the guidance warns about: an
    ONTAP-side answer already existed and was reachable by one search.**
  - **Two third-party capability claims had no version.** The absence of an `nvme_subsystem` resource
    in the NetApp Terraform provider is now pinned to v2.7.1 with the date the `docs/resources/`
    listing was checked, and says to re-check the current release. Trident's NVMe/TCP being
    REST-only likewise carries its check date. **Resources get added; a capability claim without a
    version silently becomes false.**
  - **Two AWS-side inconsistencies are recorded as what a reader has to do about them**, not as
    verdicts: the Price List API returning a `unit` that disagrees with its own `description`, and
    the security group requirements table omitting the NVMe/TCP ports. Each states what the page or
    response contains, the date it was checked, and the operation that avoids the problem —
    reconcile `unit` against `description`, take ports from the procedure page.
    - **An earlier revision of this entry wrote that no documentation feedback had been filed.**
      That is a record of an action not taken, which belongs in working notes rather than in a
      published document: it is process metadata, and it moves the problem to the reader instead of
      to the vendor. Removed. Raising these with AWS is tracked outside the repository, and a
      reference is added here only once an attributable answer exists.
  - Claims re-verified and left standing: the two AWS pages that differ on iSCSI failover
    transparency, the ports absent from the requirements table, and the failover-detection `sysctl`
    tuning being scoped to Single-AZ NFS.
- **The claim that following AWS's iSCSI procedure exceeds NetApp's recommendation by four times was
  wrong, and it was the headline of a note.** It set AWS's 8-sessions-per-node guidance against a
  NetApp statement that a single LUN should not require more than four paths. Re-reading both primary
  sources on 2026-09-05:
  - **The NetApp four-path statement is scoped to ASA, AFF and FAS configurations.** FSx for ONTAP is
    none of the three, and **no four-path recommendation for FSx for ONTAP was found.** The note had
    that scope in its body and dropped it in the comparison, which is the whole error.
  - **The platform-independent guidance is eight paths per node**, in the ONTAP SAN configuration
    documentation. One HA pair with eight sessions is eight paths per node — **inside that limit, not
    outside it.** There is no AWS-versus-NetApp contradiction here to report.
  - **On Linux the eight-session step is marked `(Optional)`**, conditioned on needing more than the
    5 Gbps single-client EC2 maximum. Without it the result is **two paths**, which is what this
    repository's own quickstart measured. "Following the procedure gives 16 paths" contradicted a
    measurement already published here. On Windows eight *is* the shipped script's default, and AWS's
    own configuration checker prints 16 sessions across two nodes as a successful state.
  - The note, the resource map's disagreement table and the pre-cutover checklist are corrected. The
    note's title changes from "手順どおりに作ると推奨の 4 倍のパスが立つ" to what is actually true:
    **session count is neither a default nor a ceiling; it is derived from required bandwidth.**
- **A documentation inconsistency was being presented as a settled defect.** The eight-session
  rationale cites 4,000 MBps as the highest throughput capacity, while the quotas page gives
  second-generation ceilings above it. Both readings are recorded with the date they were checked,
  and the text now gives the operation that avoids the problem — compute session count from your own
  provisioned throughput capacity — rather than a verdict on which page is wrong.
- **Seven sibling repositories had been renamed, and every link here still used the old name.**
  `s3-burst-on-ontap-files`, `fsxn-cyber-resilience-patterns`, `fsxn-observability-integrations`,
  `fsxn-lakehouse-integrations`, `ontap-edge-to-cloud-ai`, `vmware-migration-ec2-ontap` and
  `blea-fsxn-usecase` are now `S3-Burst-on-ONTAP-Files`,
  `FSx-for-ONTAP-Cyber-Resilience-Patterns`, `FSx-for-ONTAP-Observability-integrations`,
  `FSx-for-ONTAP-Lakehouse-Integrations`, `ONTAP-Edge-to-Cloud-AI`, `VMware-Migration-EC2-ONTAP`
  and `BLEA-FSx-for-ONTAP-Usecase`. Corrected across 19 files.
  - **Nothing reported this**, which is the part worth recording. GitHub redirects a renamed
    repository, so the external link check found all 354 URLs reachable and the citation index and
    the industry map spelled the same repository two different ways without either looking broken.
  - `make cross-repo-external` now resolves every sibling repository named anywhere in prose and
    **fails when a name only works because of a redirect.** Verified by failing on a reintroduced
    old name and passing once it was removed.
- **The claim that a pre-created empty `/etc/multipath.conf` survives `mpathconf --enable` was
  wrong.** It left a 29-byte file with empty `blacklist` and `defaults` blocks — smaller than the 334
  bytes measured when it writes from scratch, but not untouched. The resulting map still used
  NetApp's recommended `service-time 0` and `queue_if_no_path`. Corrected where it is stated.
- **"A space-reserved LUN consumes its full size immediately" was stated without its condition.** A
  LUN created through the ONTAP REST API has `space.guarantee.requested` false by default, so the
  volume showed 352,256 bytes used against a 40 GiB LUN. The reservation flag is now printed next to
  the size so the capacity figures are read correctly.
- **Two S3 access point behaviours were recorded as measured limits without saying whether they were
  intended.** The note listed Unicode characters rejected in object tags and `UploadPartCopy` failing
  inside one access point among the constraints that are not in public documentation, which leaves a
  reader to design a permanent workaround around each. AWS Support has since classified both as
  defects: the tag rejection is an ONTAP defect tracked as NetApp KB CONTAP-771956 with a fix planned
  in a future ONTAP version, and the `UploadPartCopy` failure is an AWS-side defect, triggered when the
  copy-source key contains a character that is percent-encoded in the request, with a fix in progress.
  The note now separates the two from the genuine constraints and says what to do until each is fixed.
  The distinction matters for key layout in particular: restricting tag values to ASCII and avoiding
  `/` in a copy-source key are temporary, so writing them into a design as permanent would outlive
  their cause. Also records that AWS confirmed the object-size limits are binary values and that the
  "GB" wording in public documentation is being corrected, and that whether
  `CompleteMultipartUpload` sends periodic bytes during assembly is still unanswered, so no
  `read_timeout` guidance is given either way.
- **The crash-consistency note claimed a database spanning separate volumes could not be recovered
  from a crash-consistent snapshot.** That row of the "is crash-consistent enough" table said flatly
  that it was not, on the reasoning that per-volume snapshots carry different timestamps. The reasoning
  holds only for snapshots taken volume by volume. A consistency group with `-write-fence true` fixes
  every member volume at one instant, and a measurement now in the repository took a PostgreSQL
  instance with its data directory and WAL on separate LUNs, snapshotted it mid-write, cloned it to
  another host's igroup and recovered every committed row. The fence returned in 0.52 seconds and both
  volumes carried an identical create-time. The row now states the condition rather than the
  prohibition, and the consequence for layout is corrected: putting the LUNs in one volume is no longer
  the only way to get mutual consistency.
- **The `-o nouuid` requirement for mounting a clone was stated too broadly.** It was recorded as a
  property of clones. It is a same-host collision: XFS refuses to mount a filesystem whose UUID matches
  one already mounted, and the clone inherits the parent's UUID. Mounting a clone on a host that does
  not have the parent mounted needed no option at all. Narrowed in both notes that mention it.
- **The failover section of the paths note said the duration could not be measured.** Two attempts to
  induce a path failure from the host had failed, and the note stopped there. The measurement has now
  been taken, so the section states results instead of an absence. It also records why there was only
  one attempt: `storage failover show` returns an empty table to `fsxadmin`, so a throughput-capacity
  change is the only way in, and second-generation file systems refuse another for six hours.
- **The audit note argued from the absence of an event that cannot be observed.** It offered zero hits
  for `adt.stgvol.nospace` as evidence that staging exhaustion was not the cause of the client-access
  stall. AWS Support has now confirmed that event is not exposed through the available interfaces by design — retracting
  guidance from an earlier reply in the same case that had suggested monitoring it, which this note had
  adopted. A detector that cannot fire says nothing when it is silent, so the inference never held.
  The conclusion survives on other grounds: Support confirmed that exhausting the **destination**
  volume alone causes the failure, which is what the test did, and a NetApp KB documents that exact
  symptom. The note now attributes the cause and separately marks the internal threshold as unisolated.
  Also removes `adt.stgvol.nospace` from the monitoring table, where it had been listed as "the only way
  to see staging pressure from outside" — it is not a way at all.
- **`adt.dest.directory.full` was missing, and it is the event that matches the symptom.** Its ONTAP
  definition states it can lead to denial of service on SACL-enabled objects, which is precisely what
  was measured over SMB. It is also not exposed through the available interfaces. That makes the note's central claim stronger
  and differently grounded: no path exists to ask whether auditing is still writing, not because the
  search missed one, but because both events that would answer it are unreachable. The observable-signal
  table now separates what was measured, what AWS expects to be visible but is unverified here
  (`monitor.volume.*` on `MDV_aud_*`, since staging cannot be filled deliberately), and what is
  unreachable.
- **The S3 Access Point note said the FSx for ONTAP managed bucket is hidden, without saying what *is*
  visible.** The note now says which readers were checked and on what: neither
  `/protocols/s3/buckets` nor `vserver object-store-server bucket show` lists the bucket that
  FSx for ONTAP manages. Whether a hand-created `type nas` bucket appears in the same two readers is
  not established here, so the note marks it `open` rather than asserting the contrast. The reason it
  matters either way is stated: if those commands do list an operator's own bucket, "nothing in the S3
  view means no bucket" reads as a confirmed negative.
- **The service-policy note recorded only `fsxadmin`, leaving "try another role" open as a workaround.**
  The measurement covers `fsxadmin`, which is the only role a file system exposes, so the other roles
  cannot be enumerated from here and the note marks them `open` instead of implying a workaround
  exists. Also records that an operator who *can* edit the policy directly is on a different ONTAP
  footing, which is why procedures written for those environments do not transfer.
- **The audit note's `-autosize` row named a parameter but not the command.** Following up on the
  documentation case, the row now names the actionable form — the ONTAP CLI `volume autosize` — and
  links the AWS page, so a reader can act on "grow it before it fills" rather than just be told to
  consider it. This is the mitigation the same note argues for, since the destination-full-to-stop window was
  measured at 19–65 seconds and does not reproduce, so detect-then-react cannot be relied on.
- **The localization tiers did not classify `case-studies/` or `workshop-studio/`.** Both sit under
  `docs/<lang>/` with a `README.md`, which reads as Tier 2 — yet neither is a module whose question
  list is the index, so requiring English through Tier 2 would have been wrong. The tier table now
  places both explicitly in Tier 3, and records that the `case-studies/README.md` already in English is
  there as reachable navigation, not because the tier demands the tree. This matches what
  `check_i18n_parity.py` already enforces (its Tier 2 scan covers only `playbooks` and `domains`);
  the rule was correct and unwritten, which is what invited re-deciding it each pass. No files moved
  or were translated — the remaining Japanese-only material under these two trees is Tier 3 and
  optional by design.
- **`AGENTS.md`'s repository layout omitted `docs/ja/workshop-studio/`.** Six files live there, and the
  root README, `ja/navigation.md`, and `en/navigation.md` all link to it, but an agent reading the
  layout to orient itself would not know the subtree exists. Added one line. The file had eight bytes
  of headroom, so the context budget was raised 30,000 → 31,000 rather than shaving an unrelated
  comment to pay for the line — the reasoning is recorded at the constant in
  `scripts/check_agent_context_budget.py`, which is the deliberate, visible bump the tool is built to
  require. The ceiling still sits close enough that the next approach to it is a prompt to move
  material to `docs/agent/`, not to raise it again by reflex.
- **The `(日本語)` marker rule was stated, unenforced, and half-observed.** `docs/agent/localization.md`
  promises that a Japanese-only note is linked from English with a marker "so a missing translation is
  a labelled link rather than a broken promise". Nothing checked it, so it held in module README
  question tables and drifted everywhere else: **20 links changed language with no warning**, and 13 of
  those were added by the two translation batches merged earlier the same day. Markers added to all 20,
  and `make ja-markers` (`tools/check_ja_only_markers.py`) now enforces it inside `make all`.
  - The gate deliberately does not ask for a marker on links into `docs/ja/reference/**` (bilingual
    single files, so the English prose is already there), on directory links (`switcher-check` already
    owns which language's directory to point at), on the generated switcher block, or on links whose
    text already says 日本語. Each of those would announce a translation that is not missing.
  - The rule in `docs/agent/localization.md` now says explicitly that it covers every link rather than
    only the index positions, which is the ambiguity the drift grew in.
  - Wired with a break case in `scripts/tests/test_doc_gates.py` and a `--selftest` covering all seven
    accept/reject shapes, because a gate that only passes on a clean tree proves nothing about whether
    it can still detect anything.
- **A section heading counted three findings and the table under it listed four.** In
  `what-iac-cannot-reach.md`, the heading said 3 while the table carried four rows, and the sentence
  that followed referred to "the third" while describing the fourth — the asynchrony of
  `UpdateVolume`. Found while translating, because a translation has to decide which item the sentence
  points at. The count is dropped from the heading and the finding is named instead, so the reference
  cannot drift again when a row is added. No inbound link cited that anchor.
- **"Some SVMs cannot serve SMB, and only recreating the SVM fixes it" was wrong on the cause, the
  remedy and the indicator.** The vendor reproduced the behaviour and identified it: `data-cifs` is
  granted to **every** SVM at creation regardless of AD membership, and it is **removed when a CIFS
  server is deleted** — which includes detaching an Active Directory configuration. Recreating the CIFS
  server with ONTAP CLI `vserver cifs create` succeeds, reports a healthy server, and **does not restore
  it**; recreating it through ONTAP REST `POST /api/protocols/cifs/services` does. The broken state's
  service list matched the affected SVM exactly, and the provisioning code has no date-dependent
  branch.
  - **The remedy was the costliest error.** The note said data migration to a new SVM was the only
    option. It is recoverable in place by deleting the CIFS server and recreating it over REST.
  - **The date claim is refuted by this repository's own data.** Six SVMs on one file system, ordered by
    creation: 2026-05-14 has `data-cifs`, 2026-05-22 does not. There is no threshold. What correlates is
    whether a CIFS server exists. The apparent date boundary was age acting as a proxy for having had a
    CIFS server deleted — and the control that convinced me, a freshly created SVM that had it, had it
    because nothing had deleted a CIFS server yet.
  - **`Endpoints.Smb` was recommended as the check and does not work.** It follows AD membership, not
    `data-cifs`: the vendor observed an SVM with `data-cifs`, a running CIFS server and port 445 open
    reporting `Endpoints.Smb: null` because it was not AD-joined. A workgroup SVM reads as `null` when
    healthy. Judge by whether `services` contains `data-cifs`. The two agreed in my sample only because
    it contains no non-AD SVM with a working CIFS server.
  - Renamed to `smb-service-lost-on-cifs-server-delete.md`; the old name asserted the refuted cause.
    The mechanism and the recovery are the vendor's and are **not** reproduced here — doing so means
    deleting a CIFS server on a shared file system — and neither is publicly documented yet.
- **"The cause is the absence of a name mapping" is withdrawn.** For an S3 access point with a `UNIX`
  `FileSystemIdentity` against an NTFS-security-style volume, the vendor tested with an explicit name
  mapping present *and* the mapped user permitted by the NTFS ACL, and access still failed. So "add the
  mapping and it works" does not follow, and the inference rested on an EMS line the note already
  flagged as belonging to a different workload. Whether that combination is supported at all is open
  with the vendor. What does exist in the documentation is the pairing guidance — UNIX identity with
  UNIX security style, Windows identity with NTFS — now cited; what is missing is what happens when you
  pair them the other way.
- **The retention section stopped at "the two are exclusive".** Added, from vendor verification on the
  same ONTAP build: REST rejects the combination too (`400` on `POST` and `PATCH` of
  `/api/protocols/audit`), so the exclusivity is inside ONTAP rather than CLI argument parsing — and
  **setting `retention.count` alone silently reverts `retention.duration` to `PT0S`**, meaning one
  choice disables the other. Also the part that makes the choice actionable: `-rotate-size` defaults to
  100 MB, `-rotate-limit` bounds the total at `rotate-size × rotate-limit` plus the active file, and
  the retention that `-rotate-limit` gives up is observable by watching the oldest file's timestamp.
- **The lockout note framed the risk as using the wrong credential, and a correct one locked the
  account anyway.** Reproduced on 2026-09-02 while investigating whether an unrelated automation was
  the cause: authentication succeeded at `06:00:57` with the value from the secret, and the account was
  locked by `06:08:27`. In between, the only authentication attempts used that same working password
  over an SSM port-forward that had stopped responding — `nc` reported the port open and the next `ssh`
  got `Connection refused`. **Attempts that never complete appear to count toward the five**, so a few
  retries through a flapping tunnel reach a threshold that has no automatic release. The note now says
  to confirm tunnel stability with spaced probes and then send exactly one authentication, and prefers
  a single REST request over SSH when the path is suspect. What the ONTAP counter actually counts is in
  the unverified list: the account cannot be read while locked, and unlocking resets the counter, so
  there is no after-the-fact check.
- **Two diagnostic corrections in the same note.** `LastAccessedDate` was offered as the way to find
  who reads a shared secret; it is daily granularity and useless against a five-minute schedule, so
  CloudTrail `GetSecretValue` replaces it — it yields time, caller and which secret. And **reading a
  secret is not authenticating with it**: the automation suspected here reads both `fsxadmin` secrets
  on a schedule, and its own logs end in "0 rows examined" every run with no sign of reaching ONTAP.
  Recorded because the earlier working hypothesis blamed it on the read alone.
- **The recovery procedure told you to log in immediately after resetting the password.** `Lifecycle`
  stays `AVAILABLE` while the change moves `PENDING` → `IN_PROGRESS` → `COMPLETED`, so it is not the
  signal that the reset landed — and testing early spends one of the five attempts on the account you
  are trying to recover. The procedure now polls `AdministrativeActions[0].Status` first; the reset
  measured about 44 seconds.
- **`CONTRIBUTING.md` still told contributors that a missing tool means a skipped check.** It called
  `markdownlint-cli2` optional and said the gate skips when it is absent, which stopped being true
  when every gate was changed to fail instead — so the quickstart promised the one behaviour the
  gates were rewritten to remove. It now states that all three external tools are required, and
  carries the toolchain detail that `AGENTS.md` has no room for: the pinned `ruff`, how to bump it,
  and the non-virtualenv route. **Including that a `uv`-created `.venv` has no `pip`**, so the
  documented `.venv/bin/python -m pip install -r requirements-dev.txt` fails with
  `No module named pip` — hit while bumping `ruff` to 0.16.5, which is exactly when a contributor
  first needs the command to work.
- **"There is no audit-specific EMS event" was a statement about the pattern I searched, not about
  ONTAP.** The query was `event log show -message-name *audit*`, and `adt.stgvol.*` cannot match it.
  ONTAP does define `adt.stgvol.nospace` (severity `EMERGENCY`) for staging exhaustion, plus
  `monitor.volume.full` / `nearlyFull` against `MDV_aud_*` — surfaced by AWS Support in reply to the
  documentation case. **Re-queried with `adt.*` and `*stgvol*`: still zero across both denials**, in a
  log window that still holds the `monitor.volume.full` from each, so the absence is not retention
  expiry. That inverts what the finding is worth: it is now positive evidence *against* staging
  exhaustion as the cause, since the event that would announce it never fired and `MDV_aud_*` never
  reached 95% either. The note keeps the mechanism unattributed and now says why. Also re-measured:
  across the whole window the only other events are an unrelated workload's `secd.nfsAuth.noNameMap`
  every ~5.5 min, and **nothing records the client denial itself**. The advance warning does not
  reproduce any better than the grace window did — 65 s in the first run, **19 s in the second, where
  `nearlyFull` (95%), `wafl.vol.full` and `full` (99%) all landed in the same second.** Alarming at
  95% to buy reaction time assumes a gap that is not always there.
- **"No AWS or NetApp documentation covers the deletion order for a volume that had an S3 Access
  Point" is still uncovered, and the note now separates what we observed from what we inferred.**
  Observed: the bucket is named `amazon-fsx-fsvol-<volume ID>`, it survives both a detach and a failed
  create, ONTAP CLI refuses to remove it, and `aws fsx delete-volume` does remove it. Inferred from
  that asymmetry, and marked `open`: that its removal belongs to the Amazon FSx volume-deletion path.
  No user-facing path to delete the bucket on its own was found. **Still absent from public
  documentation** — a submitted feedback is not a published one.
- **The note referenced an object-store-server conflict in a section that never stated it.** That gap
  is closed with the constraint itself plus what AWS Support added: it applies **per SVM**, there is
  no workaround inside the same SVM, and the way around it is to attach the access point to a volume
  on a different SVM (which needs `vserver add-protocols -protocols s3`). The mechanism is that
  attaching creates a management object store server on the volume's SVM, so an existing one collides.
  **The workaround does not cover the case that led here**: an audit destination must sit in the
  audited volume's own SVM namespace, so reading EVTX through an access point cannot be moved to
  another SVM. Either drop the existing object store server or read the logs another way — the ONTAP
  REST file API works without mounting. Raised on the case as well, since documenting only "use a
  different SVM" would not tell an operator that the audit-log use case is excluded.
- **"SACL missing means zero events" is measured behaviour, not a guarantee.** Nothing published commits to
  document it as such: the SACL requirement is already stated ("You need to configure audit
  policies…"), and behaviour when a required setting is absent is not a specified contract. Recorded
  inline, because the consequence is concrete — **zero events is equally consistent with "no access",
  "no SACL" and "no category", so no audit logic may read it as "nobody touched this".**
- **`is not a recognized command` for a role-restricted command is ONTAP behaviour rather than
  anything specific to FSx for ONTAP.** Same wording as a misspelled command, so it invites debugging
  the spelling; the NetApp KB
  attributing it to the role or privilege level is now cited where the restriction is documented, with
  the check that actually answers it (`security login role show -role <role>`).
- **"The audit log filling up denies client access" is correct, and an earlier version of this entry
  said it was not — because that measurement was under-loaded.** The first pass drove five SMB
  operations against a destination at 99% and concluded access does not stop. Re-measured on the same
  purpose-built throwaway SVM with a 10,000-file workload: the client created **794** files and was
  then denied with `{Audit Failed} An attempt to generate a security audit failed.` (Windows system
  error 606), which also blocks `net use` session setup, not just writes. **The variable is not how
  full the destination is, it is how many operations occur while consolidation is stalled** — five fit
  in the buffer, 757 did not. Timeline (UTC 2026-09-01): `wafl.vol.full` at `19:41:06` (audit asked
  for 1.01 MB, 752 KB free), last record reaching the destination at `19:42:05.63` (422 records,
  files 1–37), then **4,538 records generated over ~16 s with the client still succeeding and nothing
  written**, denial at `19:42:22`, still denied at `19:50:05` so it does not self-heal, space freed at
  `19:51:22`, consolidation resuming ~1 s later, client confirmed working by `19:53:30`. **No records
  were lost at either load**: the final count is files 1–794, **zero gaps**, original timestamps and
  order preserved — `-strict-guarantee true` trades availability for completeness exactly as designed.
  Two things stayed silent throughout: `event log show -message-name *audit*` returned nothing, and
  `vserver audit show` kept reporting `Auditing State: true` while access was denied, so destination
  volume utilisation is the only advance warning and it leads the outage by about 65 seconds. **The
  cause of the stop is explicitly not attributed**: it happened after ~5 MB of buffered records, far
  below the 2 GB staging volume the documentation describes, and `MDV_AUD_*` is not visible from
  `fsxadmin`, so staging exhaustion is not established. Also recorded: writes to the destination
  volume itself produced zero audit records, so there is no self-amplification by default; and reading
  the 5,246,976-byte EVTX through the ONTAP REST file API in one request returned a **truncated
  multipart body with no error**, so large reads must be chunked and the size checked afterwards.
  **The blast radius is the audited path, not the SVM.** A second volume was added to the same SVM
  with no SACL and shared from the same CIFS server, same data LIF, same local user. With the
  destination exhausted the audited volume was denied at operation 57 while the non-audited volume
  completed **5,000/5,000** — and contributed zero audit records, confirming it was genuinely outside
  the audited set. So auditing an SVM does not make its unaudited shares fragile; it makes the audited
  ones the first to stop, which is the opposite of convenient when auditing is the compliance
  requirement. **And the grace period does not reproduce**: the same configuration and workload gave
  794 successful operations in one run and 56 in the next, because how much buffer the preceding audit
  activity had already consumed is not observable. Nothing about the window should be designed
  against. `-client-session-timeout 60` also did not reap an idle local-user SMB session within
  9m17s, so that setting is not a mechanism for producing a 4634 on idleness.
  File renamed to `audit-log-space-and-client-access.md` in the earlier pass; the name is neutral on
  the outcome and stays.
- **"4634 only on a graceful client logoff" was right but incomplete, and one reading of it was an
  artefact of collecting too early.** Six teardown paths measured: destroying the client SMB session
  (`Restart-Service LanmanWorkstation`) and the client process exiting both emit 4634 — the latter
  about three seconds later. Removing the *share mapping* (`net use /delete`, `Remove-SmbMapping`)
  emits nothing at that moment because the authenticated session survives; the event arrives when the
  session is finally destroyed. An orphaned session after connection loss is reaped server-side in
  about three minutes and still emits nothing, which now rests on observing the session disappear
  rather than on a short window. Four of the six paths are silent. The note records the collection-
  window trap, because reading "`Remove-SmbMapping` produces no 4634" out of a too-early collection is
  exactly the mistake it invites. **A seventh path is now measured: idleness terminates nothing.** With
  `Client Session Timeout` lowered from the 900 s default to 60 s, a mapped local-user session left
  completely untouched survived **17m30s** — `idle-time` rising monotonically, so no client request was
  reaching the server — and emitted no 4634. That is the only session timeout the SVM exposes, so
  "no activity for N minutes produces a logoff event" does not hold at any setting. Five of the seven
  paths are silent. The first attempt at this measurement was invalidated by an unrelated
  `net use * /delete /y` from a concurrent test, which destroyed the session and made timeout
  indistinguishable from teardown; the note records that too, since an idle test is exactly the kind
  that other work silently ruins.
- **"A volume that had an S3 Access Point attached" understated when the bucket association appears.**
  The association is created even when `CreateAndAttachS3AccessPoint` never reaches `AVAILABLE`:
  reproduced on 2026-09-01 with an attach that ended `FAILED`, where detaching succeeded, the
  attachment was gone from `DescribeS3AccessPointAttachments`, and ONTAP still refused to delete the
  volume. "The create failed, so nothing was left behind" does not hold — which bites hardest in a
  verification environment that is rebuilt repeatedly.
- **The auditable-SMB-event list was presented as the whole set when it is one category.** The
  enumeration in `what-the-platform-gives-and-what-stays-yours.md` (open, delete, read/write,
  hard link, rename, unlink) is the file-access category, copied from the AWS table — which omits the
  Logon and Logoff rows that the same AWS page's prose describes as a default category. A reader
  checking whether SMB logons can be audited would have concluded they cannot. The section now names
  the category it is listing and links the measured logon-event note.
- **The heading checker's noun allowlist never fired, and removing it is the honest state.** It listed
  問い, 扱い, こと, もの, 選び方 and six more as nouns that the verb pattern might catch. Once `れ` left
  the character class, none of them could match it any more — measured across the whole tree, the
  allowlist overturned zero verdicts. A gate carrying a list that protects nothing states a guarantee
  it is not providing, and a later maintainer widening the pattern to a blanket `い$` would have
  assumed eleven listed words covered an open class. What actually keeps those nouns clean is that
  `ない` is a literal rather than `い$`, so that boundary is now asserted directly in
  `scripts/tests/test_heading_style_detection.py` and fails loudly if it is widened.
- **Native `CopyBackup` cross-Region transfer billing remains open.** The prior conclusion that
  absence from the FSx for ONTAP price list meant no charge was unsupported. The EBS snapshot
  transfer example and generic `AWSDataTransfer` SKUs establish other billing paths, but neither
  proves that they apply to `CopyBackup`. The note now leaves the charge open until a direct public
  source or bill reconciliation settles it.
- **The measured restore duration was left without its scaling.** 13 to 16 minutes was a 9.4 MiB
  volume, and quoting it in an RTO table invited extrapolation. Restore is a background process
  bounded by unused throughput capacity, so `min(published rate, throughput capacity)` governs:
  multi-TB volumes take hours and tens of TB take days, and a small-file data set does not speed up
  with more throughput because the published 100 MBps binds first.
- **The bare-`FSx` naming rule exempted the cases it most needed to catch.** Its
  "is this an identifier rather than prose?" test ran against the whole line, so one URL or one
  backticked token anywhere on a line exempted every bare `FSx` beside it. These notes cite sources
  constantly, so that covered most prose, and `make audit` reported a clean tree throughout. The
  test now runs against a window around each match, with URLs and code spans blanked out first.
  Tightening it surfaced one violation that had been in `docs/ja/reference/limits/` for as long as
  the rule existed. `Amazon FSx` is now recognized as the official family name rather than the
  forbidden abbreviation. `scripts/tests/test_bare_fsx_detection.py` asserts both directions,
  because a rule that only ever passes and a rule that flags `AWS::FSx::Volume` both end up switched
  off.
- **The transfer-charge billing account was stated as settled when two AWS sources disagree.** The
  developer guide says the *destination* account sees the cross-Region transfer charge for a resource
  type AWS Backup does not fully manage; the pricing page says the charge goes to the account
  transferring the data out, which is the source. FSx for ONTAP is exactly such a resource type, so
  the disagreement lands on this case. Both are now quoted side by side and the point is marked
  `open`, with the advice to run one copy and read the bill.
- **The note block's longest line ran off the exported canvas.** With `whiteSpace=wrap` a long line
  wraps at the geometry width, but it is drawn starting from `spacingLeft`, so it overruns the right
  edge by that much — and the 12px export border does not cover the overrun. In the English diagram
  the wrap landed mid-phrase and `16 s through AWS Backup, at 9 MB` was cut off the image. Every
  note line now carries its own `<br>` instead of relying on the wrap. This is the second defect in
  this generator found only by opening the PNG: the XML parsed and `--check` passed both times.
- **Dark-theme edge labels exported blank.** draw.io puts an opaque white plate behind every edge
  label by default. On the dark canvas the plate stayed white while the text turned white with it,
  so each label rendered as an empty rectangle. The XML parsed, `--check` passed, and only opening
  the PNG showed it — which is why the diagram standard says to look at the picture. The generator
  now sets `labelBackgroundColor` from the theme.
- **The ruff gate misdiagnosed a broken install as a version mismatch.** It read the version through
  `ruff --version | awk '{print $2}'`, and a pipeline reports its *last* command's exit status, so a
  ruff that cannot execute produced an empty version string. The gate then refused — correctly — while
  saying `is , but CI pins 0.16.3` and pointing at the pinning instructions, which are not the fix for
  a binary that does not run. The version is now read without a pipeline and the two causes are
  reported separately. A sibling repository found the same masking in its own commit gate, in a worse
  shape: a pipeline chained with `&&`, which looks connected and never propagates a failure. Both are
  one fact — `&&` and `||` see the pipeline's status, not the interesting command's — and the same fact
  explains three commits in this session that landed over a failing `make all`, where `make` and
  `git commit` were separated by a newline rather than `&&`.
- **Locale digit grouping read as a changed measurement.** German, Spanish and French group
  thousands with `.` where Japanese and English use `,`, so `24.861` and `24,861` are one value
  written two ways - and the literal comparison would have reported the translation as carrying a
  number the reference does not. With eight languages that is the most dangerous false positive
  available, because it claims a measurement moved. Grouped numbers are now canonicalized before
  comparison while the message still quotes the literal as written; `24681` in a failure message
  cannot be found in a file that says `24,861`. Reported by a sibling repository that hit the same
  class in its own copy. Its third finding - a comma inside a group acting as a word boundary and
  splitting `300,000,000` into `300` - does not reproduce here: the grouped-number alternative is
  ordered ahead of the bare-integer one, which consumes the whole number first.
- **The anchor contract claimed two documents were cited externally when they were not.** The citing
  repository confirmed all 37 of its anchored links land on the two access point notes, and that it
  references the decision tree and the evidence policy in prose only. Those two are removed, 89
  anchors down to 66. A contract that over-claims makes the gate fire on renames that break nothing,
  and friction without benefit is how a gate ends up switched off.
- **Two schema rules were stated but not enforced, which is worse than not stating them.**
  `AGENTS.md` had asked for `region` on a measured finding since the schema was written, and
  `validate_frontmatter.py` never read the key — so a note whose title is literally about measured
  timings had been sitting in the tree with no region, its environment recorded only in prose where
  no gate could see it. A stated-but-unchecked rule reads as enforced, so nobody looks. `region` is
  now required whenever `evidence: verified`, and the error names the alternative: if the
  environment cannot be named, the tier is wrong rather than the field optional. Two notes were
  filled in from values their own bodies already stated.
- **A misspelled frontmatter key passed silently.** `regoin: ap-northeast-1` satisfied nothing and
  failed nothing: the value sits in the file where a reviewer reads it as present, while every gate
  ignores it. That is strictly worse than the key being absent, which at least fails a required-key
  check. Keys are now validated against a known set, `industry` and `scale_band` included for case
  studies, and an unrecognized key is an error rather than an extension point. Raised by a sibling
  repository weighing whether to add measurement metadata to its own frontmatter — the missing
  known-key check was the reason to say not yet.
- **The documented way to install the pinned toolchain did not work.** `pip install -r
  requirements-dev.txt` assumes a `pip` on `PATH` and a Python that accepts `--user`; on a Homebrew
  Python it is refused by PEP 668, and `pip` is often not present under that name at all. Harmless
  while a version mismatch was only a warning, and a dead end once the gate started failing — which
  is what happened on the first dependency bump after that change. `make python` now resolves
  `.venv/bin/ruff` before anything on `PATH`, so `PATH` order stops deciding which linter runs, and
  both a venv and a pinned `pipx` install are documented. This was the actual cause of the local
  0.15.20 / 0.16.x divergence: a Homebrew copy was shadowing the pinned one.
- **Validators walked into gitignored directories.** Creating a `.venv` made `make audit` fail on an
  SBOM inside an installed package, where a build path looked like leaked PII — a real finding by
  the rule, meaningless in substance, and the kind that turns a gate into something to work around.
  The skip list is now shared from `tools/frontmatter.py`, and a test fails when a gitignored
  top-level directory exists on disk but is missing from it, so the next tool needing a cache
  directory is covered rather than discovered the same way.
- **Three gates reported success when the tool they depend on was absent.** `make markdown`
  printed "skipping", `make audit` printed "skipping secret scan", and `make python` fell back to
  `py_compile` — a weaker check under the same name. The second one mattered most: gitleaks is not
  installed in CI's docs-quality job, so that half of `make audit` was decorative on every run
  there. All three now exit non-zero with an install line. Secret scanning is split into
  `make secrets` so the two questions cannot hide inside one target, and full-history scanning
  stays in `.github/workflows/gitleaks.yml`. `scripts/tests/test_gate_integrity.py` runs each gate
  with the tool removed from `PATH` and fails if it succeeds — which is how the `py_compile`
  fallback was found, after the other two had already been fixed.
- **The irreversibility guard that was actually running covered less than the one under review.**
  The `PreToolUse` hook pointed at a copy under `$HOME/.kiro/`, not at the tracked
  `scripts/guard_irreversible_ops.py`. Measured against the tracked file's own corpus, **10 of its
  26 documented cases were permitted by the copy that ran**: S3 Object Lock, Glacier Vault Lock,
  Backup Vault Lock, EBS snapshot lock, the ONTAP REST audit-log `POST`, a locking snapshot policy
  with a retention period, `-snaplock-expiry-time` at snapshot creation, and a SnapMirror
  long-term retention rule. `AGENTS.md` described mechanical enforcement and pointed at
  `--selftest` for proof, so the artifact being verified was not the artifact being enforced.
  The hook now runs the tracked file, and `scripts/tests/test_hook_wiring.py` fails if it stops
  doing so. Confirmed by real firing: the guard blocked a verification command issued during this
  change, which is the trap the in-file corpus exists to avoid.
- **`scripts/check_agent_context_budget.py` skipped its own steering checks in CI.** They were
  guarded by `if STEERING.exists()`, and `.kiro/` is gitignored, so the loader-thinness and
  authority checks did nothing there while the target still printed `healthy`. Absence is now
  reported on stdout instead of passing silently.
- **A note whose filename began with `_` was never validated.** The scaffolding skip in
  `tools/validate_frontmatter.py` tested every path component including the filename, so a
  `_draft.md` inside a real `notes/` directory had no evidence tier checked and produced no
  message. Scaffolding is now determined by directory only; `_template/` stays exempt.
- **The pinned-`ruff` mismatch was a warning that was easy to walk past** — the same silent
  divergence it warned about. `make python` now fails, and says to check `which -a ruff` for a
  second binary shadowing the pinned one, which is what was happening locally (0.15.20 ahead of
  the pinned 0.16.1 on `PATH`).

### Removed

- **Links to `checklists/` from the nine modules that had none.** Each pointed at a directory holding
  only a `.gitkeep`, which reads as a checklist that exists and is worth opening. The directories are
  gone too: an empty tracked directory nothing links to cannot be told apart from one whose contents
  were lost. The shape is still documented in `_template`, which now says to create the directory once
  a checklist exists. Block storage keeps its link, now pointing at the checklist itself.
- **The two conditions that must travel with any future block-versus-file comparison**, recorded before
  the measurement exists rather than after someone reads the table wrong. Both favour block, so
  dropping either makes an artefact read as a protocol difference: the file measurements sent **every
  byte through one port** (the other measured zero), while block uses a LIF on each node and spreads
  across two by default; and **raw-device `o_direct` traverses neither the page cache nor the file
  system metadata path**, which the file numbers include.
  - iSCSI against NVMe/TCP stays cleanly comparable — same host, OS, `openflag` and LIF, one parameter
    apart.
- **Two probes for the measurement now being cited**, since the 5% shortfall rests on figures owned by
  another repository: the range those single-connection results fall in, and **the retraction that says
  a near-identical number can have a different cause** — which is the reason a block estimate may not
  borrow a file number.

- **Mutation discrimination is now a gate rather than something checked by hand.** Two mutations were
  run manually to confirm the new negative cases had any detection capability at all, and **a manual
  run leaves nothing behind for the next person to touch a boundary.** `test_mutation_discrimination`
  applies each plausible wrong fix to a throwaway copy and requires the discriminating test to fail
  **and** the already-green tests to stay green — the second half is what tells "the mutation was
  caught" apart from "the mutation broke everything".
  - Three mutations declared: the boundaries emptied, `_` dropped from the boundary class, and the
    self-link path check removed. **Each is a fix someone would plausibly ship**, not an arbitrary
    corruption; nobody empties a regex by accident, but deleting a boundary to make a failing case
    pass is a normal afternoon.
  - **The control runs on the same copy that then gets mutated.** The first version of the harness
    copied only `tools/` and `scripts/`, and the control caught it immediately: the doc gates resolve
    every path against their own root, so a partial copy failed tests unrelated to any mutation.
    **Without the control those failures would have read as mutations being detected.**
  - **A mutation whose target string no longer exists fails loudly**, saying to update it rather than
    delete it. Otherwise a refactor turns it into a test of nothing, which is the failure it exists
    to prevent. Verified both ways: neutering the negative test is reported as "does not
    discriminate", and a stale target is reported as no longer applying.
  - **Nothing is mutated inside the repository.** The tree is copied out and `GIT_*` is scrubbed. A
    harness whose job is to corrupt source must not be able to reach the real one, and a test here
    has already written to the real index through an inherited `GIT_DIR`.
  - Cost: `make all` goes from about 17 to 20 seconds.

- **A measured answer for attacks that do not encrypt — mass rename, mass delete, extension rewrite.**
  The premise that these fall outside ARP is **wrong**: the volume's own detection parameters include
  **rename, delete and create operation rates, and never-before-seen extensions**, alongside the
  high-entropy data rate. **What decides the outcome is the threshold, not the coverage** — the rate
  inputs fire on a **100% surge against a learned baseline**, and the extension input on **5 unseen
  extensions within 48 hours**.
  - Measured on four freshly created FlexVols with ARP/AI enabled, 1,000 low-entropy text files each.
    **The control — overwriting content with high-entropy data — was detected in 6 minutes.** A
    1,000-file rename, a 1,000-file delete, and a rewrite to **seven** unseen extensions were all
    undetected after 30 minutes. **ARP had recorded all seven extensions as observed**, so being
    observed and being judged an attack are separate things.
  - **The control is what makes the three negatives readable.** Without it, "not detected" and "ARP
    was not running" are the same observation.
  - Recorded as `field-observation`: one run, not reproduced. **It does not say ARP fails to detect
    renames or deletes.** One candidate explanation is named and explicitly not confirmed — a surge is
    measured against a learned baseline, and a volume created minutes earlier may not have one.
  - Two by-products confirmed independently: **disabling ARP took over 11 minutes**, and **no ENOSPC
    occurred** (ARP snapshots peaked at 3.2 MB on a 10 GiB volume), which is the failure that would
    otherwise be misread as blocking.

- **A record of two things the cross-repository index does not cover**, rather than leaving them
  implicit. The citation for the permission-decision correction rests on an issue comment and
  **nothing is being waited on**: implementation details are deliberately not transcribed here, and
  without a transcription there is no string to probe. Transcribing would allow a probe and would rot
  on the next refactor of the other side. **The choice is recorded as a choice, not as a gap.**
  - **The index only sees what this repository cites, not what cites it.** An external repository
    links into `docs/ja|en/domains/data-utilization/`, so **moving that directory breaks a link with
    no gate here firing.** The anchor contract protects headings, not directory paths.

- **Two performance documents are now in the external anchor contract, which means a heading rename
  in either one fails the commit gate here.** `docs/ja/domains/performance/notes/what-you-cannot-read-from-cloudwatch.md`
  and `docs/ja/reference/decision-trees/measured-throughput-triage.md`. The contract went from 68 to
  87 anchors.
  - **The ordering is the reverse of what it looks like.** `S3-Burst-on-ONTAP-Files` cites these two
    by fragment rather than by file, because what it wants is two specific claims inside a long
    document. Its own gate refuses an anchored citation into a document this contract does not list,
    so writing the citation first would turn *its* build red. The entry has to exist here before the
    citation can be written there.
  - Five probe strings were supplied for those citations, and each claim got two rather than one:
    `p99 が必要なら、クライアント側で測るしかありません` alone reads as an instruction with no reason,
    and `構造上その期間の平均になります` alone does not say what to do instead. Likewise
    `当たっている場所によって打つ手が正反対になります` names the consequence while
    `1 と 2 はクライアント側、3 と 4 はファイルシステム側です` names the order.
  - **A probe candidate was rejected during this work for occurring twice.**
    `上限は 4 か所にあり` appears in both the frontmatter `title` and the body of the triage tree. A
    rename that leaves only the title would keep the gate green while the claim was gone — the exact
    property a probe is supposed to rule out. Counting occurrences before registering is now the
    practice on both sides.
  - **Neither gate reads the paragraph around the probe.** A claim can be retracted in place, or
    narrowed to "unverified", and both this repository's citation check and the sibling's anchor
    check still pass. Until there is a mechanism, the countermeasure is a written instruction in the
    source paragraph saying not to cite the figure — recorded here because it is a known gap, not a
    solved problem.

- **`domains/observability/` — an eighth topic module, for choosing a monitoring route.** The two
  neighbouring modules answer different questions: `domains/performance/` covers how throughput and
  latency are determined, and `playbooks/05-operate/` covers what to monitor and where thresholds go.
  Neither covered which collection route the values arrive through, which is where the constraints
  that cannot be undone later sit. Four routes are compared without picking a winner — Amazon
  CloudWatch, NetApp Harvest with Prometheus and Grafana, SaaS observability, and calling the ONTAP
  REST API directly — with a decision tree at
  `reference/decision-trees/observability-route.md` and a matrix at
  `reference/comparison/observability-routes.md`.
  Every note is `documented`, sourced, and dated 2026-09-05; **none of it is measured**, and the
  "verify in your own environment" sections are written as steps for the reader to run.
  Four findings drove the module: the shipped Harvest dashboards are not all usable (10 unsupported,
  8 supported but disabled by default, and the absence of Health and Headroom changes operational
  design, unlike the absence of Disk, Shelf, and Power); Harvest is scraped rather than pushing, so
  Amazon Managed Service for Prometheus needs a scraper plus SigV4 in between; cross-account
  monitoring is a network reachability problem rather than an IAM one, because the target is the
  ONTAP management LIF, and extending past AWS changes the layout to a collector per site; and
  Amazon Managed Grafana supports neither anonymous access nor IdP-initiated login, so a plan built
  on embedding it in a company portal does not stand.
  Two claims in circulation are corrected rather than repeated: **ZAPI end of availability was
  deferred indefinitely** (CPC-00410, June 2024), so writing "ZAPI is deprecated, migrate to REST"
  is itself misinformation — the reason to prefer REST is feature coverage and parity from ONTAP
  9.12.1. And the **sizing guidance disagrees between sources**, so both are shown side by side with
  why they differ: the AWS table has no memory column and assumes the default configuration, and its
  500 MB is disk, not memory.
  Data residency is treated as a property of the SaaS route as a whole rather than of one product,
  since the same questions apply to every vendor. Seven questions to answer are listed; **whether
  they are satisfied is left to the reader and their legal function.** Regions move, so the note says
  it reflects a 2026-09-05 survey and asks the reader to check current documentation.
  Registered in `DOMAINS` and `VALID_DOMAINS`, added to the navigation and hub tables in all eight
  languages, with the module README in Japanese and English as with every other module.
- **A reading order for readers entering from an industry**, in
  [業種別リソースマップ](docs/ja/reference/industry-resource-map.md#業種から入ったときの読む順序).
  The map indexed published case studies and sibling implementations well enough, but it answered
  "what should I read here" only by scattering a few note rows through eighteen tables. It now leads
  with a table naming, per industry, which module to read first and second and where the decisions
  concentrate.
  - **It says up front that the industry is not what selects the modules — the shape of the workload
    is.** Many small files against few enormous ones, shared reads against non-overlapping ones,
    block against file. So a reader whose industry is absent is told to read the nearest shape, and
    a reader whose industry is present but whose workload differs is told not to.
  - **Three items come before any industry row**, because irreversible settings, the evidence tiers
    and the limits are not industry-specific.
  - **Every industry now has at least one route back into this repository.** Education and
    retail/sport had none — they were link collections pointing outward only.
  - Use case implementations are still not reproduced here, and the page now says so with the
    reason rather than leaving it implicit.

- **Entry points to the industry map from the places readers actually start.** It was reachable only
  from `docs/ja/reference/README.md`. Now also from the root README (both the getting-started table
  and the reference table), `docs/en/README.md`, and both navigation guides. The cross-repository
  citation index got the same treatment.

- **A cited measurement of what a single connection actually measures**, at
  [単一接続で測った値はストレージの性能ではない](docs/ja/domains/performance/notes/a-single-connection-measures-the-client.md).
  The performance module could describe where throughput is decided but had no measured figures to
  anchor it, and a sibling project had just produced them. **The numbers are cited, not
  re-measured** — one environment, one set of numbers, and this repository translates them into
  design guidance.
  - **Three configurations across two products and two protocols landed between 499.79 and
    591.62 MB/s on one connection, and the ceilings they hit are not the same one.** The two
    FSx for ONTAP figures sit against the documented EC2 per-flow limit of 5 Gbps; EFS at
    499.79 MB/s matches EFS's own per-client quota of 500 MiBps. The 1.18x spread a product
    comparison would have reported is a ratio of two different ceilings, and the remedy differs —
    added connections pass a per-flow limit and do not pass a per-client quota.
  - **The same configuration measured twice differed by 45%**, cache state being the only variable.
    That is recorded as a property of the storage rather than a benchmarking defect, which is why
    the note refuses to state a single throughput figure for the file system.
  - **Every condition is transcribed**, including the ones most often dropped: generation and
    deployment type, provisioned IOPS, whether NVMe read cache was on, `tcp-max-xfer-size`, the
    client instance type and whether its network figure is guaranteed or burst. **The source
    environment has been torn down**, and the note says so rather than implying reproducibility.
  - **What the source leaves unmeasured is listed**, because citing selectively is easy.

- **A triage flow and a comparison for the performance module**, at
  [手元のスループット値は何を測ったのかを判定する](docs/ja/reference/decision-trees/measured-throughput-triage.md)
  and [スループットを上げる手段の比較](docs/ja/reference/comparison/throughput-levers.md). The
  ceilings are in four places and **the remedy for one is a no-op for the others**, so the module now
  opens with the split rather than with tuning advice. The comparison sets six levers against the
  ceiling each moves, and states that the two that moved the measured figure most carry no additional
  charge while raising provisioned throughput capacity changes nothing while a single connection is
  the constraint.

- **A cross-repository citation index and a gate that checks the citations**, at
  [プロジェクト間の引用索引](docs/ja/reference/cross-repo-index.md), enforced by `make cross-repo`
  and `make cross-repo-external`. Citing instead of duplicating keeps one number in one place, and
  introduces a failure with no symptom: the cited file moves, or the claim is retracted, and the
  sentence here goes on saying what it always said.
  - **The probe string names the claim, not the heading**, so a retraction fails the gate. A file
    name or a section title would survive the claim being withdrawn.
  - **Registration is keyed on the citing file**, not just the cited path. When a probe does fail,
    what is needed is every document that has to be revisited.
  - **Introducing the gate found unregistered citations in eight existing files.** They are now
    registered — 17 rows.
  - There is one table, read by both the gate and the reader. A separate machine-readable copy would
    be a second file to keep in step.

- **An issue template for findings that cross repositories**, at
  `.github/ISSUE_TEMPLATE/cross-repo-finding.yml`, in both directions: a sibling finding that should
  be reflected here, and a gap whose right place to close is a sibling project's environment. **The
  conditions a claim depends on and what the source leaves unmeasured are both required fields**,
  because a bare number cannot be used in a design and citing selectively is the easy failure.

- **A pre-cutover checklist for iSCSI**, at
  [iSCSI を本番に出す前の確認](docs/ja/domains/block-storage/checklists/iscsi-cutover.md). Seven
  items, each one a place where following the documented procedure leaves a default in place that
  becomes a problem later — the path count that comes out at four times the recommendation, the
  connection steps that exit silently under `pipefail`, capacity counted in three places, and the
  reachability of the FSx for ONTAP AWS API from a private subnet. Longer checklists do not get run.

- **Module completion criteria in both `_template` READMEs.** A module needs an entry point, notes, a
  decision tree and a comparison before it reads as a module rather than a collection; a runnable
  example and a resource map are worth it only for some. Also records the measurement budget — up to
  $50 and four measured items per module, **and `documented` with the gaps named when that is
  exceeded** — and the conditions a `verified` note has to carry in its body beyond `verified_on`
  and `region`.

- **An entry point for readers already running Amazon EBS**, at
  [EBS が安くなくなる境目は台数ではなく同じデータの複製の数](docs/ja/domains/block-storage/notes/when-ebs-stops-being-the-cheaper-answer.md).
  The module could tell someone what to choose once they had decided on block storage; it said
  nothing to someone whose current answer is an EBS volume. Rates are pulled from the AWS Price List
  API with the region, effective date and retrieval date stated, and the arithmetic built on them is
  labelled as arithmetic rather than measurement.
  - **It opens by conceding the price comparison.** FSx for ONTAP SSD is $0.150/GB-month against
    `gp3` at $0.096 in `ap-northeast-1`, with throughput capacity billed on top, so it is not a
    cheaper store of bytes and the note says so before anything else.
  - **What decides is copy multiplicity, not instance count.** Amazon EBS cannot share a volume, so
    N hosts reading one dataset means N billed copies, while FlexClone adds no full copy and
    snapshots consume provisioned SSD instead of a separate line item. The crossover copy count is
    tabulated by dataset size — about 9 copies at 1 TB, about 2.3 at 10 TB — and the note states
    plainly that a single copy never crosses over.
  - **83 percent of the minimum monthly floor is throughput capacity, not storage.** The floor is
    1,024 GiB of SSD plus 384 MBps, and the 384 MBps is $772.99 of the $926.59. That reframes
    "start small": the binding minimum is throughput, not capacity.
  - Also records that second-generation throughput capacity costs more per MBps than
    first-generation ($2.013 against $0.906 Single-AZ), that Multi-AZ is about 1.6 times the same
    configuration, and that the Price List API returns the `gp3` throughput rate with `unit` of
    `GiBps-mo` while its description reads MiBps — reading `pricePerUnit` alone is wrong by 1,024.
  - What the arithmetic excludes is listed rather than absorbed: clone creation time, deduplication
    and compression savings that are data-dependent and unguaranteed, host-side multipath operation,
    two control planes, the inability to boot from a LUN, cross-AZ transfer, and the six-HA-pair
    ceiling.
- Reachable from the root README, both navigation guides, the module hubs in Japanese and English,
  the comparison matrix and the block storage resource map, so the reader who arrives asking about
  cost lands on it rather than on a note that assumes the decision is already made.

- **`examples/block-storage/`, the first runnable artifacts in this repository.** One CloudFormation
  template for the AWS side and three shell scripts driving the ONTAP REST API for the block objects
  the Amazon FSx API cannot create. The split is the control-plane boundary rather than a packaging
  choice: a LUN, an igroup and a LUN map have no Amazon FSx action and no CloudFormation resource
  type. The volume is created by the template on purpose, because a volume created on the ONTAP side
  receives no `fsvol` identifier and is therefore absent from CloudWatch, from AWS API tagging and
  from AWS Backup. Scope is deliberately narrow — Single-AZ, iSCSI, Linux — with NVMe/TCP, Windows,
  Multi-AZ, multiple HA pairs and any throughput figure named as out of scope and why.
  - **`provision-lun.sh` and `connect-iscsi.sh` are idempotent, measured rather than asserted.**
    Three consecutive passes left five counts identical: LUNs on the SVM, igroup initiators, LUN
    maps, iSCSI sessions and multipath paths. The property is worth stating because the documented
    connection procedure does not have it — re-running its per-portal login loop adds sessions, and
    on a Windows host took a measured 16 paths to 24 without a warning. `verify-block.sh` prints the
    counts and creates nothing, because a script that both acts and judges its own result is not
    evidence.
  - Neither script accepts a password as an argument. The template resolves the fsxadmin password
    with `{{resolve:secretsmanager:...}}` so it appears in no parameter, output or log, and the
    scripts read the same secret at run time or take it on standard input.
- **A quickstart in Japanese and English**, at `docs/<lang>/domains/block-storage/quickstart.md`. The
  prose lives under `docs/` where the switcher and parity gates apply; `examples/README.md` stays a
  short English reference to the files themselves.
- **Four defects that only appeared when the artifacts were run**, all four having passed `cfn-lint`,
  `shellcheck` and `validate-template`. They are recorded in the quickstart because each is a
  stumbling point for anyone building the same thing:
  - The CloudFormation resource handler rejects an ONTAP volume without `JunctionPath`, while the
    property reference marks it *Required: No* and the prose on the same page says it is required.
  - `fsx.<region>.amazonaws.com` resolves to public addresses, so a private subnet carrying only the
    `ssm` and `secretsmanager` interface endpoints cannot reach the Amazon FSx API even though
    Secrets Manager works. Both scripts gained `--management-ip` and `--password-stdin` so neither
    needs the AWS API at all.
  - `iscsiadm -m session` exits 21 when there are no sessions, which under `set -o pipefail` fails a
    script on the normal starting state.
  - `iscsiadm -m node -p <portal>` prints a record dump beginning with `# BEGIN RECORD`, so parsing
    field 2 of line 1 yields `BEGIN`; discovery then succeeds and the login fails with "No records
    found".
- **Two gates for the new directory, and the audit's scan range widened to reach it.** `make shell`
  runs `shellcheck` over `SH_PATHS` and `make cfn` runs `cfn-lint` over `CFN_PATHS`; both fail when
  their tool is absent rather than skipping, and both are wired into `make lint` and into CI.
  `cfn-lint` is exact-pinned alongside `ruff`. `.sh` was added to the audit's `SCAN_SUFFIXES`,
  because a script's comments carry exactly the naming, vendor and private-address content the audit
  exists to catch and leaving the suffix out would have made it silent about them by scan range
  rather than by content. `scripts/tests/test_example_gates.py` breaks each gate on purpose and
  additionally fails when a script or template on disk falls outside the paths the gates search.

- **A measurement of where capacity actually goes during an AWS Transform migration.** The reference
  page already said Finalize splits the FlexClone and is irreversible. It did not say what that costs.
  Measured on 8 GiB across three disks in ap-northeast-1 on ONTAP 9.18.1P3D1: the target volume holds
  35.5 MiB of physical space against 7.91 GiB logical while it is still a clone, and the split takes it
  to 8.57 GiB while the staging volume is still present, for about nine minutes. So Finalize is the
  point of peak capacity rather than cleanup, and an aggregate sized from the pre-Finalize figure is
  short by one full copy of the migrated data. The note also maps the job phases onto ONTAP operations
  by timestamp - SNAPSHOT is a volume Snapshot, LAUNCH is a FlexClone from it - and records that
  Finalize emits no job, that cleanup is staged across about 33 minutes, and that the split was
  non-disruptive. What is not known is stated: the behaviour when free space is below the migrated data
  size was not induced, and the growth of the Snapshot phase against data volume was measured at one
  point only.
- **A Multi-AZ verification round for block storage, and four notes from it.** All measurements come
  from one `MULTI_AZ_2` file system in `ap-northeast-1` at 384 MBps with clients in both Availability
  Zones, ONTAP 9.18.1P5, on 2026-09-05.
  - [Multi-AZ が動かすのはアドレスではなくルート](docs/ja/domains/block-storage/notes/multi-az-moves-a-route-not-an-address.md)
    — the endpoint range was auto-assigned outside the VPC CIDR and its addresses exist only as `/32`
    route-table entries, so a failover rewrites the target ENI rather than moving an address. The iSCSI
    and NVMe/TCP addresses are in-VPC with `failover-policy disabled` and never move, which is why
    block access needs no Transit Gateway across a peering and why the documented client-side ARP
    tuning is scoped to Single-AZ NFS. Both clients reported the optimized path on the same LIF, so
    ALUA follows the volume's owning node and a client in the standby AZ crosses the AZ boundary for
    its normal I/O.
  - [igroup の外側にある 2 つの制御](docs/ja/domains/block-storage/notes/igroups-are-not-the-only-access-control.md)
    — CHAP and portsets both work as `fsxadmin` and neither appears in the AWS documentation.
    Authentication defaults to `none`. A portset reduces the path count but leaves the excluded path
    on the host as a faulty zero-byte device that has to be removed through sysfs.
  - [LUN に載せた DB は静止させずに復旧した](docs/ja/domains/block-storage/notes/a-database-on-luns-recovers-without-quiescing.md)
    — the consistency-group measurement described under Fixed above, with the recovery log quoted.
  - [ブロックの監視で見えるものと見えないもの](docs/ja/domains/block-storage/notes/what-block-monitoring-shows.md)
    — the full dimension inventory as measured. No LUN dimension and no protocol dimension exist, but
    volume-scope I/O metrics do, which gives one LUN per volume a monitoring rationale distinct from
    the recovery-granularity one. A volume created on the ONTAP side gets no `fsvol` identifier and is
    therefore invisible to CloudWatch, AWS API tagging and AWS Backup.
- **A measured failover in [パスはフェイルオーバーの仕組みそのもの](docs/ja/domains/block-storage/notes/paths-are-the-failover-mechanism.md).**
  iSCSI over `dm-multipath` took zero failures across 1,161 one-second direct writes, with one 2.101
  second stall. An NVMe/TCP namespace on the same host was unavailable for 423.8 seconds, the first
  blocked write returning an error after 412.741 seconds. The cause is host-side: Amazon Linux 2023
  ships without `CONFIG_NVME_MULTIPATH`, so one namespace surfaces as two device nodes and an
  application bound to one has nowhere to fail over to. This is why AWS names NFS, SMB and iSCSI as
  transparent and does not name NVMe/TCP. Behaviour on a kernel with native NVMe multipath was **not**
  verified.
- **Two more rows in the disagreement table of [ブロックストレージ横断リソースマップ](docs/ja/reference/block-storage-resource-map.md), now seven.**
  Two AWS pages differ on which protocols a failover is transparent to — one lists NFS, SMB and iSCSI,
  the other only NFS and SMB. And the snapshot reserve for a LUN-hosting volume is 5 percent per AWS
  against 0 per NetApp. The failover-transparency and client-tuning rows were rewritten to separate
  what is documented from what was measured.
- **A kernel gate on the NVMe/TCP branch of [ブロックプロトコルとレイアウトの決定木](docs/ja/reference/decision-trees/block-protocol-and-layout.md).**
  The tree previously offered NVMe/TCP for simpler MPIO on the strength of the AWS announcement, which
  is the opposite of what happens on a kernel without `CONFIG_NVME_MULTIPATH`. The branch now asks for
  the kernel option before the protocol is chosen, and port 8009 for discovery is added alongside 4420.
  Four glossary entries follow: portset, CHAP, consistency group and `CONFIG_NVME_MULTIPATH`.
- **Multi-AZ aggregate overhead in [容量は 3 か所で数えられる](docs/ja/domains/block-storage/notes/capacity-is-counted-in-three-places.md).**
  The same 1,024 GiB of provisioned SSD yielded 907.03 GiB of aggregate on Single-AZ and 861.7 GiB on
  Multi-AZ. Two environments differing in deployment type; no attempt was made to isolate the cause
  further, and the note says so.

- **A `block-storage` domain, thirteenth module, covering iSCSI and NVMe/TCP.** Block was previously
  present only as incidental mentions: the six-HA-pair ceiling in the deployment-type note and a
  "remount iSCSI" line in the cutover checklist. Nothing covered LUNs, igroups, multipathing, capacity
  accounting, or consistency. Twelve notes now do, eight of them `verified` against a second-generation
  file system on ONTAP 9.18.1P5 in `ap-northeast-1`, created and destroyed for the purpose. The
  vocabulary is registered in `tools/validate_frontmatter.py` and `tools/new_note.py`, and the domain
  appears in the two-axis table in all eight language READMEs.
- **`docs/ja/reference/block-storage-resource-map.md`.** An index of the AWS user guide, AWS blogs,
  re:Post, NetApp documentation, and public infrastructure as code for block storage — and, more
  usefully, a table of **seven places those sources disagree with each other**: the LUN-to-volume ratio
  (two AWS posts recommend different layouts, and NetApp states 1:1 is not a general recommendation), the
  iSCSI session count (the eight-session guidance is sized for the first generation's 4,000 MBps
  ceiling), paths per LUN, the NVMe/TCP ports missing from the security-group requirements table, and
  failover transparency, which is documented for iSCSI and silent for NVMe/TCP. Also carries a section
  on which figures are unsafe to extract without their conditions.
- **A decision tree and a comparison matrix for block.** The tree orders the conditions that narrow the
  choice before it is made — generation, HA pair count, host OS — because the first two are
  irreversible. The matrix sets Amazon EBS, EBS Multi-Attach and FSx for ONTAP block side by side with
  symmetric trade-offs, and states plainly that a single attachment does not need FSx for ONTAP: the
  minimum footprint is 1,024 GiB of SSD and 384 MBps.
- **Eighteen block-storage glossary entries**, including one recording that Fibre Channel is *absent*
  from the AWS protocol enumerations rather than documented as unsupported — a distinction the
  repository asks readers not to collapse.

**Verified in that environment**, with what was measured rather than asserted:

- **`space-reserve` on a LUN consumes the volume, and the accounting lags.** A 20 GiB reserved LUN took
  20.078 GiB from a 100 GiB volume's 95 GiB active file system with nothing written. The change appears
  between 0 and 30 seconds; **the first attempt at this measurement read the value five seconds after
  the change and drew the opposite conclusion.** Sampled at 30-second intervals over four minutes in
  both directions to settle it.
- **Capacity is deducted three times**: 1,024 GiB of provisioned SSD produced a 907.03 GiB aggregate,
  a 100 GiB volume reported 95 GiB of active file system, and the reserved LUN took its full size.
- **Deleting a file inside a LUN returns nothing until TRIM, and then the blocks may move to a
  snapshot.** `fstrim` moved volume usage from 24.14 to 20.17 GiB — and `snapshot.used` from 0 to
  3.983 GiB, because the default snapshot policy had run in between.
- **The AWS iSCSI procedure produces 16 paths per LUN**, split evenly between ALUA optimized and
  non-optimized, against NetApp guidance that a single LUN needs no more than four. **Re-running the
  Windows connection loop is not idempotent** and took the host from 16 to 24 paths with no warning.
- **Amazon Linux 2023 ships without `CONFIG_NVME_MULTIPATH`.** One NVMe namespace appeared as two
  block devices with identical WWIDs, and the verification step in the AWS procedure
  (`/sys/module/nvme_core/parameters/multipath`) does not exist on that AMI. AWS's procedure specifies
  RHEL 9.3.
- **`lun move` was non-disruptive and preserved the WWID** on a mounted, actively written LUN.
- **A FlexClone carries the LUNs but not their mappings**, and mounting it alongside the original
  required `-o nouuid`.
- **`volume delete` does not delete; it moves the volume to the recovery queue for at least 12 hours
  by default, and the FlexClone relationship survives there.** While it does, the parent volume cannot
  be deleted by CloudFormation, by `aws fsx delete-volume --ontap-configuration SkipFinalBackup=true`,
  or by ONTAP's own `volume delete -force true` — and the error ONTAP returns tells you to run exactly
  the command that answers `entry doesn't exist`, because a queued volume is no longer a volume.
  `volume recovery-queue purge` clears it immediately. The queue also holds volumes whose deletion
  *succeeded*, so "the delete returned success" and "the capacity came back" are different statements.
  Neither the clone nor the queue is visible to `describe-volumes`.
- **LUNs in an NFS-exported volume are visible as files with real names and sizes, but their contents
  are not readable** — ONTAP returned `Operation not permitted` even with `superuser=any`. The cost of
  the arrangement NetApp advises against is information disclosure and two different capacity figures,
  not corruption.

**Attempted and not verified, recorded as such rather than dropped:**

- **Path failover time.** Two attempts to induce a path loss from the host failed — a firewall rule
  did not disturb established iSCSI sessions and `Disconnect-IscsiTarget` did not reduce the session
  count. Writes continued throughout, but since no path went away that is not evidence of failover.
  The claim stays `documented`.
- **SnapMirror with LUNs.** Not attempted; the FlexClone result demonstrates the same property. The
  SnapMirror-specific sequence stays `documented`.
- **Quotas for LUNs, igroups, namespaces and subsystems.** AWS documents none, and this work did not
  probe for them. No number is published.

- **English counterparts for the two security-governance notes on audit logging.**
  `audit-log-space-and-client-access` (455 lines, the longest note in the repository) and
  `smb-logon-audit-event-coverage` complete the five findings the SMB decision tree routes to, so every
  branch of that tree now lands in English. Both carry corrections made within the last week — the
  retracted inference from an unobservable EMS event, and the withdrawn attribution of an S3 Access Point
  failure to a missing name mapping — and translating them locks section parity, which is the cost that
  makes the "settled" test worth applying rather than translating on sight. The English
  security-governance README gains the three questions it was missing (#8 through #10), and the English
  hub gains the audit finding.
- **English counterparts for the three multiprotocol-identity notes on CIFS authentication and local-user
  inventory.** `smb-service-lost-on-cifs-server-delete`, `local-user-inventory-without-last-logon`, and
  `ad-dependency-lasts-the-lifetime` were the primary answers to three Tier 2 questions an English reader
  reaches from the module README, and the AWS Support exchange that had been correcting them closed with no
  reply outstanding — so the "content has settled" condition holds. Repointing was the larger half of the
  work: 13 links across `docs/en/` had to move off the Japanese copies and drop their `(日本語)` markers,
  including seven in the decision tree added moments earlier. `switcher-check` named every one, and its
  output is the reason none were missed. Also fills the two questions the English module README had been
  missing (#7 and #8) and adds the CIFS finding to the English hub's findings table.

- **A decision tree for SMB identity and auditing, in Japanese and English.** Five notes covering CIFS
  authentication, local-user inventory, and audit logging were reachable only through two different
  module READMEs — four of the five had no link from the root README, `llms.txt`, or `navigation.md`, and
  three carried `lifecycle: [operate]` while the operate module referenced none of them. The tree at
  `reference/decision-trees/smb-identity-and-audit.md` gives them one entry: two decisions (where
  identities live; whether auditing runs continuously) with what each branch commits you to shown before
  the choice. It carries **no measurements of its own** — `evidence: documented` covers which options
  exist, and every consequence links to the note that measured it, matching how the sibling trees
  delegate. Root README gains a row in `はじめかた` plus the two findings a reader most needs at the top
  level; `navigation.md` gains three rows in all eight languages; `05-operate` gains the three questions,
  and its English counterpart also gains the admin-lockout question it had been missing.
- **English counterparts for the three remaining settled primary notes.**
  `counting-bytes-is-not-counting-files.md` (Assess Q1), `deployment-type-is-decided-once.md`
  (Design Q1), and `what-iac-cannot-reach.md` (Build Q1). With the previous pair, **every module whose
  first question has a settled answer now has one in English.** `data-utilization` Q1 is still
  Japanese-only on purpose: its primary note changed the same day, so it fails the settled-content
  condition, and substituting a different note would answer a question nobody asked.
  - Twenty inbound links moved off their Japanese fallback, with **eleven Japanese anchors mapped to
    English headings** across three notes plus two outbound targets translated earlier.
  - **The bulk-prefix mistake from the previous batch is now structurally avoided.** File links are
    rewritten one filename at a time; the shared `notes/` directory link is rewritten unconditionally,
    because a directory link cannot 404 once the English directory exists. That split is what the
    earlier three broken links were teaching.
  - Also fixed while translating: the relinking pass rewrote the *new* English file's own switcher,
    pointing its 日本語 link into English. Regenerating with `sync_lang_switcher.py` restores it, but
    the pass now skips its own target.

- **English counterparts for two notes that were the primary answer to a module's first question.**
  `security-style-and-permission-evaluation.md` (Multiprotocol & Identity, question 1) and
  `monitoring-fails-on-averages.md` (Operate question 1, and Optimize question 1 links to the same
  note). Both satisfy the two conditions in `docs/agent/localization.md`: primary answer reachable from
  a module README, and content settled — unchanged since 2026-08-30. **The notes corrected this week
  are deliberately excluded**; translating a note that is still moving multiplies every later edit.
  - Adding a counterpart is mostly not translation. It moved **sixteen inbound links** off their
    Japanese fallback, which `switcher-check` requires, and **four of those carried Japanese anchors**
    that had to be mapped to the English headings. The `(日本語)` markers on those rows are dropped
    with them.
  - Section parity is now enforced for both pairs. **Verified by removing a heading from an English
    file and confirming `check_i18n_parity.py` fails**, rather than assuming the gate reaches Tier 3.
  - One trap worth recording: rewriting the shared `notes/` directory prefix in bulk also redirected
    links to *untranslated* notes in the same directory, which `make links` caught as three missing
    files. A per-file rewrite is not safe; the target must exist in English first.

- **The lockout threshold and the absence of an automatic unlock are readable from the role config,
  without locking anything.** `security login role config show -role fsxadmin -instance` at advanced
  privilege reports `Maximum Number of Failed Attempts: 5`, `Delay after Each Failed Login Attempt:
  4 secs`, and `Account Lockout Duration: -` — unset, so a locked account does not come back on its
  own. Five attempts is easy to reach in an account holding two `fsxadmin` secrets that share a
  username, and the only way back is the password reset. `Disallow Last 'N' Passwords: 6` also means a
  recovery routine must generate a fresh value each time.
- **`fsxadmin` locks out, and over REST the lockout is indistinguishable from a stale password.** Both
  return `401`, so a correct stored credential looks like a wrong one; only SSH says
  `Account currently locked`. Recovery is the Amazon FSx API password reset — ONTAP's
  `security login unlock` needs an admin login, which is circular — and the reset cleared the lock.
  What makes this easy to cause: `fsxadmin` is a separate account per file system but the username is
  shared, so trying the wrong secret records a failed login against a real account elsewhere. SSH
  reports the running total as `Unsuccessful login attempts since last login`; REST does not.
- **A deleted volume holds its space for 12 hours, and the recovery queue is only visible at advanced
  privilege.** `volume delete` places the volume in a recovery queue under a renamed key
  (`<name>_<number>`), so aggregate free space does not move until the retention period elapses or
  `volume recovery-queue purge` is run. Relevant to any create-and-delete verification loop, where the
  space appears released and is not.
- **Volumes created through the ONTAP CLI reach the Amazon FSx API asynchronously, with an
  inconsistent delay — and the same lag on deletion blocks the SVM deletion.** Four surfaced in
  `DescribeVolumes` within minutes while a fifth had not appeared after 28 polls over more than seven
  minutes, in the same session on the same file system. In the delete direction a volume removed
  through the ONTAP CLI lingered in the Amazon FSx inventory for over five minutes, and
  `DeleteStorageVirtualMachine` refused the whole SVM citing volumes that no longer existed;
  `aws fsx delete-volume` against the stale record is accepted and clears it. Automation should
  create *and* delete through the Amazon FSx API — mixing the two paths is what stalls.
- **SMB logon auditing, measured end to end on a workgroup SVM.** `cifs-logon-logoff` does write
  4624 / 4625 / 4634 to EVTX, on an AD-joined SVM and on a workgroup SVM with local users alike.
  Four notes carry it: what each audit category actually emits, why the audit destination filling up
  denies client access, why local-user inventory has no source other than the audit log, and why some
  SVMs cannot serve SMB at all. The measurements that most change a design: **4624 counts SMB
  sessions, not logins** — three `net use` / `net use /delete` cycles produced one 4624, because
  `net use /delete` drops the share mapping and leaves the authenticated session up — and **4634 only
  appears when the client sends a graceful logoff**, not on connection loss and not on an
  administrative `vserver cifs session close`. NTFS volumes also need a SACL before any file-access
  event appears at all, and applying a security descriptor from the ONTAP CLI replaces the DACL,
  which denied access to a user that had been reading the share moments earlier.
- **`data-cifs` on a data LIF is decided at SVM creation and cannot be added afterwards.** Three SVMs
  in the verification account cannot serve SMB: 445 stays closed even though `allowed-protocols`
  includes `cifs`, `vserver cifs create` succeeds and the CIFS server reports `up`. The fsxadmin role
  pins `network interface service-policy` to `readonly`, so neither the CLI, the ONTAP REST API, nor
  the Amazon FSx API can add it — the only route is a new SVM and a data migration. Nine SVMs across
  two file systems place the change between 2026-06-09 and 2026-06-24; a non-AD SVM created on
  2026-09-01 does get it, which is what rules out the AD-versus-non-AD explanation.
- **The noun-phrase heading rule now names the genres it does not apply to.** The rule assumes a
  heading is a label, and three genres break that assumption: chronological narrative, advice whose
  imperative mood *is* the content, and a stated goal or intention. Nominalizing those destroys the
  content — `心身の状態を整えておく` becomes `心身の状態の調整`, which is no longer advice. The test is
  whether the heading could serve as an entry in an index. The genres were found by surveying 109
  personal blog posts from 2019 to 2023; **none of them exist in this repository**, so the exemption
  changes nothing here today. It is recorded because a mechanical check cannot tell narrative from a
  label, and without it the next reader converts a timeline.
- **Japanese section headings are now required to be noun phrases, which supersedes the Japanese half
  of the action-first heading rule.** `はじめる` and `自分の環境で確かめる` were what "action-first"
  produced in Japanese, and a verb form, a question form, or a full predicate reads as a sentence
  fragment where a Japanese reader expects a label. Action-first still governs the *subject* of a
  heading — `はじめかた`, not `前提条件`. The nominalization has to keep the assertion: a heading here
  often carries the finding, so `監査は 2 つの面に分かれ、片方に穴があります` →
  `監査の 2 つの面と片方の穴` would degrade "there is a hole" to the noun "hole"; the claim is carried
  by a suffix instead (`片方の穴の存在`). The H1 and the frontmatter `title` are exempt, being a
  one-line claim by a separate convention. Recorded in `CONTRIBUTING.md`, with the conversion table
  and the anchor procedure in `docs/agent/documentation-design.md`.
  **151 headings across 34 files predate the rule and are not yet converted** — 100 verb or question
  forms and 51 predicates, of which 15 are listed in `docs/agent/external-anchor-contract.txt`. The
  bulk conversion is deliberately a separate change so this one stays readable, and the mechanical
  check comes with it rather than before it: a gate that fails on 151 pre-existing headings is a gate
  that gets switched off. Documents added from here on comply, so the two spellings coexist until the
  migration lands — that is visible inconsistency, accepted deliberately rather than by omission.
- **Two notes on hosting AI/ML training data, taken from a semiconductor defect-classification write-up
  and then checked against the AWS documentation.** The source article is explicit that it is an
  educational mimic — no ONTAP runs in it, and neither the FlexClone capacity saving nor the FlexGroup
  throughput was measured — so it is cited as the source for where the workflow friction sits, not for
  any behaviour. The primitives it maps to (Snapshot for dataset versions, FlexClone for experiment
  branches, FlexGroup for the image repository) each turned out to carry a constraint the article does
  not mention, and those constraints are what the notes are about.
- **A dataset version placed on the default snapshot policy is deleted by rotation within days.** The
  `default` policy keeps six hourly, two daily and two weekly snapshots and rotates them, so a
  three-month-old version does not exist. Two further ways a version disappears: the 1,023-per-volume
  ceiling, after which no new snapshot can be taken until one is deleted, and autodelete, which
  removes snapshots when the volume runs low on space — meaning versions vanish on the day capacity
  gets tight, and nobody notices until an experiment fails to reproduce.
- **Experiment branching with FlexClone runs out of volumes, not capacity, and clones do not inherit
  the parent's QoS.** The ceiling is 500 volumes per HA pair and 1,000 across all pairs, with FlexGroup
  constituents counting toward it at a default of eight per aggregate — so branches can exhaust the
  budget the production volumes need. Separately, a QoS policy group set on the parent does not carry
  to the clone, which makes "the production volume is throttled, so we are safe" false: thirty clones
  place thirty clones' worth of demand. Bounding the total requires a shared policy group, and
  `is-shared` cannot be changed on an existing policy.
- **Expanding a FlexGroup invalidates every dataset version taken before it.** Adding constituents
  turns all earlier snapshots into partial copies that cannot restore the volume, and breaks
  incrementality for Amazon FSx backups, AWS Backup and SnapMirror. Constituents cannot be removed.
  Growing the image repository and being able to reproduce an earlier experiment are therefore
  traded off by a single operation, so expansion has to be treated as a version boundary and decided
  before, not after.
- **The governed self-service model is recorded as `hypothesis`, with its audit gap named.** Each
  component has a source — `vsadmin` scoping, the ONTAP REST API path, QoS policy groups, the volume
  ceiling — but the combination has not been built or run here. Whether an operation issued through
  the ONTAP REST API appears in CloudTrail was **not** verified; CloudTrail records Amazon FSx API
  calls, and an HTTPS request to an SVM management endpoint is not one, so a design that assumes
  CloudTrail alone may leave self-service operations recorded nowhere. That check is the first
  verification step in the note rather than an assertion in its body.
- **Restore duration can reverse the first-generation recommendation.** The second generation lets
  clients mount and read while a restore is still running, once metadata loads — and metadata is 1-7%
  of the backup data. At small volumes that buys little against a higher floor. At tens of TB it is
  the difference between waiting for the whole restore and serving users after a fraction of it, so
  the recommendation is now conditional on data volume and on whether the RTO is measured in hours or
  days. Neither generation reaches SnapMirror, where the destination volume already exists.
- **No public measurement of a large restore was found, and the note says so.** AWS blogs, re:Post,
  the knowledge center and the documentation were searched for a restore duration stated together
  with a data volume at 10 TB or above; none was found as of 2026-08-29. Recorded as an absence with
  its date and scope rather than filled with a derived figure presented as measured.
- **The crossover volume moves with provisioned throughput, so the comparison is now two-dimensional.**
  Stating a single crossover implied the always-on side has one cost, when throughput is most of its
  floor. The note says the crossover rises with provisioned throughput and falls toward the minimum,
  so a comparison has to pair a data volume with a throughput rather than quote one number.
- **A DR standby belongs on the first generation, and that is a decision taken before it exists.**
  The first generation offers 128 / 256 / 512 / 1,024 / 2,048 MBps where the second starts at
  384 MBps, and a standby is sized for the replication transfer and the reads just after failover,
  not for production load. The deployment type cannot be changed after creation, so moving between
  generations means a restore or a migration.
- **What "no destination file system in steady state" is exchanged for.** Not paying for throughput
  and SSD is a real advantage, and the counterweight is that the same work arrives at failover:
  creating the file system (20 minutes measured) and the SVM, restoring the volume (13-16 minutes
  measured), then recreating export policies and SMB shares, rejoining the new SVM to Active
  Directory, and repointing clients because the new file system has different DNS names and IPs. The
  first three finish on their own; the rest need a person, during an incident. A SnapMirror design
  skips the first three and has the SVM already joined.
- **The native `CopyBackup` cross-Region transfer charge could not be established.** The
  FSx for ONTAP pricing page scopes its data transfer line to S3 Access Point access, but absence of
  a `CopyBackup` item does not establish that the copy is free. The EBS snapshot-copy example and
  generic transfer SKUs do not establish the FSx for ONTAP path either. Recorded as `open` until a
  direct public source or bill reconciliation settles it.
- **The data-protection comparison matrix carries the replication-versus-copy split too.** The table
  already used 複製 for SnapMirror and コピー for backup copies, but never said the two words describe
  different operations, so a reader could take both rows as answers to the same question. The new
  section states what sits at the destination in each case and links to the note. `復元` became
  `リストア` in the same file, so the two documents no longer disagree on the word.

- **"Running a destination file system costs more" holds only below a certain data volume.** The
  SnapMirror comparison listed paying for destination capacity and throughput as a standing
  trade-off, which reads as though a minute-level RPO always costs more. It does not, and the reason
  is in the rate structure: the Standard capacity pool rate is below the backup storage rate, backups
  accumulate across retained generations while the file system stores one copy, and the provisioned
  charges have minimums that put a fixed floor under the always-on side. The floor divided by the
  per-GB gap is a crossover volume; above it the always-on destination is the lower monthly figure
  while still carrying the better RPO, RTO and failback path. Two qualifiers travel with it: the
  capacity-pool advantage is Single-AZ only, since the Multi-AZ rate is close to backup storage, and
  `All` tiering does not remove the floor because file metadata always stays on SSD. The second
  generation's minimum throughput is three times the first's at a higher rate, so the same "minimum"
  standby file system has a very different floor - pick the generation before sizing. No unit prices
  are tabulated in the note; rates are revised, and the cost note already set that convention.
- **Going through AWS Backup does not change the backup storage rate.** FSx for ONTAP is not a
  resource type AWS Backup fully manages, so the storage charge appears under FSx for ONTAP rather
  than under AWS Backup - only a logically air-gapped vault moves all storage and transfer to
  AWS Backup. The same document states that for those resource types the cross-Region transfer is
  billed to the *destination* account, which decides where the bill lands in a cross-account design.
- **The KMS key for a cross-account backup copy is decided before the file system exists.** AWS
  Backup does not support a cross-account copy under an AWS managed key for a resource type it does
  not fully manage, because an AWS managed key's policy cannot be edited or shared across accounts —
  and FSx for ONTAP sits on that side. The measured cross-Region copy here did *not*
  meet that condition: the destination vault was left at its default, so the key was
  `alias/aws/backup` with
  `KeyManager: AWS`, and the copy still succeeded. That is looser than the general documented
  statement, so the two paths cannot be described under one condition. The design consequence is on
  ordering, not on configuration: a file system's KMS key is fixed at creation and
  `update-file-system` has no argument that changes it, so a KMS key that you manage is a decision that
  precedes the file system. Recorded with the cross-Region result as `verified` and the
  cross-account restriction as `documented`, since it was not measured.
- **Region exceptions to the copy paths are enumerated rather than summarized.** Cross-Region copy
  is unavailable for FSx for ONTAP, Lustre, Windows File Server and OpenZFS in Middle East (Bahrain)
  and Middle East (UAE); both cross-Region and cross-account copy are unavailable for FSx for ONTAP
  in Asia Pacific (New Zealand), China (Beijing) and China (Ningxia). The China entry needs the
  narrower reading: AWS Backup's own document history carries a same-day item about cross-account
  copy in the China Regions, which is about AWS Backup as a whole and does not extend to
  FSx for ONTAP.
- **The "previously not possible" row now carries the reading that disagrees with it.** A NetApp
  Community article holds that same-account cross-Region `CopyBackup` worked before the launch. The
  note states the three pieces of material behind the table's "not possible" — the 2026-07-05 archive
  of the ONTAP user guide lists no Copying backups subpage and limits restores to the same Region,
  `copy-backups.html` has no Internet Archive snapshot at all, and the What's New text describes the
  prior state as same-Region and same-account — and then says plainly what is not established:
  whether the API accepted an ONTAP backup before the launch. Documentation silence is not an API
  refusal, so that point stays `unverified`, and neither reading changes the date for AWS Backup
  cross-Region copy or for any cross-account copy.
- **Replication and copy are separated as terms, not just as mechanisms.** A new section in the
  data-protection note states what sits at the destination in each case: SnapMirror replication puts
  a `DP` volume there that follows the source, while an AWS Backup or `CopyBackup` copy puts a
  recovery point there that does not. The consequence is on the RTO — replication promotes a volume
  that already exists, a copy starts from creating a file system and an SVM.
  AWS's own wording splits the same way, and the console confirms it: Copy jobs, Copy rule and
  `Copy type` (observed 2026-08-29). Replication is the word for mechanisms whose destination tracks
  the source, as in Amazon S3 Cross-Region Replication. So "cross-Region replication with AWS
  Backup" reads as a tracking volume that is not there, and calling SnapMirror a backup misses that
  a file deleted on the source leaves the destination's current state after the next transfer.
  SnapVault is named as a third mechanism, and the note says plainly that backup copies do not
  create an ONTAP SnapVault relationship.

- **AWS Backup's cross-Region copy and restore for FSx for ONTAP, measured.** The note previously
  described that path from documentation only. Both halves are now measured on the same Tokyo to
  Osaka route: an on-demand backup (4 m 02 s) plus an on-demand copy job (8 m 35 s), and a
  plan-triggered backup (30 m 06 s, of which about 24 minutes was the start window) whose copy rule
  fired on its own (6 m 31 s), then a console restore (16 m 16 s). All five sha256 values matched,
  and the symlink, `0640` mode, UTF-8 filename, nested directories and mtimes survived.
  Four behaviours that change how the console is used: a plan-triggered job waits in `CREATED`
  inside the start window; the AWS Backup restore form checks "Enable storage efficiency" by
  default even when the source had it off, unlike the FSx for ONTAP console which pre-selects the
  source value; `SecurityStyle` comes back empty, which reproduces on this path what had been seen once on
  the other; and `BackupSizeInBytes` reads 0 while restore progress sits at `0.00%` for the whole
  16 minutes, so neither is a signal to alert on.
  Teardown carries a trap: an `EXPIRED` recovery point blocks vault deletion for several minutes
  while the underlying FSx for ONTAP backup is still `AVAILABLE`, and `delete-backup-vault` refuses
  with "contains recovery points" during that window.
  7 masked console screenshots under `docs/_assets/images/png/awsbackup-copies/`. English console,
  unlike the Japanese FSx for ONTAP screens, and said so where they appear.

- **The cross-Region backup copy diagram, generated rather than drawn.** The backup-copies note and
  both article drafts carried an ASCII-art figure. It is now a draw.io diagram built from a spec in
  `tools/build_diagrams.py`, with official AWS Architecture Icons from the current quarterly package
  embedded as data URIs, shipped in four files: Japanese and English, light and dark. `make diagrams`
  regenerates and exports; `make diagrams-check` fails on a hand edit. Neither is in `make all`,
  because both need the icon package and the package is never committed.
  The figure draws two paths rather than one, which is the point: the native `CopyBackup` reaches
  another Region inside one account with no scheduler, and AWS Backup reaches another Region and
  another account on a plan. The single arrow in the ASCII version is how a reader came away thinking
  cross-account copies arrived with the native path.
  Backups and recovery points are named boxes, not icons. The only backup marks in the AWS package
  are AWS Backup marks, and using one for the native copy would attribute the native path to AWS
  Backup — the exact confusion the figure exists to remove.

- **Backup copies across Regions and accounts, verified end to end.** New note
  `docs/ja/domains/data-protection/notes/backup-copies-across-regions-and-accounts.md`, covering the
  August 2026 capability and the boundary around it: the restore target is still confined to the
  backup's own Region, so the destination file system and SVM have to be created at recovery time and
  that lands on RTO — 20 minutes measured. A Tokyo → Osaka copy and restore were reproduced
  (`ap-northeast-1` → `ap-northeast-3`, 2026-08-28): copy 7 m 15 s, restore 13 m 21 s, all five sha256
  digests matching after restore, with mode bits, symlink target, and a UTF-8 filename preserved, and a
  file added after the backup correctly absent. A backup whose source volume had already been deleted
  copied successfully. Two observations corrected working assumptions: **`OntapVolumeType` reads `DP`
  while a restore is in progress and becomes `RW` on completion** — caught only because a write probe
  from the client succeeded, and confirmed transient by a second restore that stated `RW` explicitly
  and still reported `DP` while `CREATING`; and **`CreateBackup` on a FlexGroup volume is accepted and
  then fails asynchronously** with a message that names no cause, recorded as a single unreproduced
  observation rather than a general claim, since the documented restriction is on *copying* FlexGroup
  backups and no `AVAILABLE` FlexGroup backup was ever produced to exercise it. Durations are stated
  with the caveat that at 9.4 MiB fixed overhead dominates and incrementality could not be
  demonstrated. Copy limits and the transient-`DP` behaviour are also recorded in
  `docs/ja/reference/limits/README.md`.
- **Console-only behaviour recorded for the copy and restore paths.** Six observations that the CLI does not
  surface, measured 2026-08-28: the copy form's destination Region **defaults to the current Region**, so
  leaving it produces an in-Region copy; changing the destination **switches the displayed KMS key to that
  Region's default key**, which is what "incrementality requires the same KMS key" means in practice; the
  restore dialog makes the **SVM a required field** on top of the file system; **the volume size field
  defaults to 1 TiB** even for a 1 GiB source, which alone fills a 1,024 GiB destination; the volume detail
  page shows `DP` during a restore even when RW was selected in the form; and that page **does not
  auto-refresh**, so it kept showing `DP` after the API had returned `RW`. The restore dialog also offers to
  enable SnapLock, which is called out as not a field to set in passing.
- **`recent-updates.md` gained a section on how updates are tracked.** This capability has two What's
  New posts and **no entry in the ONTAP User Guide document history**, which is how the stale
  constraint recorded under Corrected survived. Following the document history alone is not sufficient,
  and the AWS Backup What's New feed carries items that never appear on the FSx for ONTAP side.
- **A suppression marker that suppresses nothing is now an error.** `audit_public_output.py` holds the
  category vocabulary twice: as `CATEGORIES`, and as alternatives inside the regex that parses a line's
  `<!-- allow:... -->` marker. Only one direction was checked — the file-level `audit-file-allow`
  rejects an unknown category, while the line-level marker accepted whatever the regex matched.
  Demonstrated rather than assumed: renaming the category in the tuple and in the reporting side while
  leaving the regex alone leaves `allow:role-label` parsing successfully, joining the allowed set, and
  matching no finding, so an author who believed they had suppressed a finding still sees it reported.
  The harm is not the visible failure but the lost decision — the marker is a claim that someone read
  the finding and accepted it, and a dead marker discards that, leaving the next person with a CI
  failure and no record of why it was once allowed. Found by a sibling repository in its own copy of
  this file; the duplication is kept for the reason they gave, that a regex is not a list and
  assembling it at import time hides it from where a reader looks.
- **The declared vocabularies are now checked against the directory tree.** `LIFECYCLE`, `DOMAINS` and
  the two language lists restate what the layout already shows — `docs/ja/playbooks/01-assess` and
  `lifecycle: assess` are one fact written twice — and nothing noticed if they stopped matching. All
  four happened to agree; the exposure was that agreement could not be observed. Prompted by a sibling
  repository finding the same shape in its own tooling, a repository name held as a constant that git
  already knew.
  **Deriving would have been the wrong fix, and the difference matters.** Their constant had an
  authoritative source. These do not: the vocabulary *is* the authority and the tree conforms to it, so
  reading it off disk would invert that and a directory created with a typo would silently widen what
  the validator accepts instead of being rejected by it. The duplication stays and the divergence became
  an error. Both directions are checked, because each catches a different mistake — a declared value
  with no directory is usually a leftover rename, while an undeclared directory is a typo whose notes
  would be rejected with a confusing message. The two language lists are also compared with each other,
  since two tools carrying one list is how one of them falls behind.
- **`make pr-verify PR=<n>` confirms CI passed for the commit a pull request will actually merge.**
  `gh pr checks` answers a different question: it reports the latest results rather than results for
  the current head, so pushing one more commit and re-reading it returns the previous commit's verdict
  with nothing marking it stale. Both halves of that failure happened here — #53 was merged over a
  failing gate, and #55 nearly consumed a stale result after a CHANGELOG commit landed between reading
  the checks and merging. A procedure that must be remembered at exactly one moment is more expensive
  than a command, an argument made by the sibling repository that had reached the same conclusion.
  Every lookup is keyed on the head SHA, **a workflow that has not started for that SHA is a failure
  rather than a pass** (that being precisely what a stale read produces), and a path-filtered workflow
  is reported as filtered rather than missing so the gate does not claim a false absence. Verified
  against #53, which it refuses, and #55, which it accepts.
- **Past merges were audited by SHA rather than from memory.** Prompted by the sibling repository
  auditing its own seven: memory does not retain which commit a check result belonged to, so
  "I read the checks every time" is not an answer. Thirteen merged pull requests were re-checked with
  the merged head SHA as the key. One had failed (#53, already corrected); the other twelve had passed
  against the commit that was merged.
- **The claim that a tool is copyable is now a test.** `AGENTS.md` invites a reader to copy
  `guard_irreversible_ops.py` into their own repository, and two more tools were described the same
  way to a sibling repository. Those were promises, and a promise breaks silently: the moment a
  portable file reaches for a project path or a sibling helper it stops being portable while every
  other test still passes. The pattern comes from that sibling repository, which wraps its own
  copyable block in a test that executes it in an isolated namespace. Applying it here found a defect
  in the first minute: the instruction given for `check_anchor_contract.py` named one helper to copy
  alongside it, and that helper has a dependency of its own — following the instruction produced an
  `ImportError`. Each copy set is now staged into a temporary directory outside the repository and
  imported there, because import success inside this tree answers a different question. The test also
  fails when a set lists a file that is not needed, so the list does not quietly grow past the truth.
- **Table literals are now compared across languages, and externally cited anchors are pinned.**
  Both came from a sibling repository reporting a defect it had hit itself: it corrected an evidence
  attribution in Japanese, left the English row stale, and `make i18n-check` stayed green because it
  compares heading structure only. Reproducing the exposure here went wrong first, instructively. A
  whole-file tokenizer stripping link targets with a pattern that spans newlines deleted entire table
  rows, then reported the deleted values as "English only" - every finding it produced was
  fabricated. Counting occurrences was wrong too: how often prose mentions a number legitimately
  differs between languages. What survives is line-scoped, table-cell-only, and compares sets in
  **one direction** - a translation may omit a value but may not carry one the Japanese reference
  lacks, which is precisely the shape of a stale translated row. Six hubs carry a deliberately
  reduced table, and requiring both directions reported every measurement they leave out. Broken
  three ways before being trusted.
- **`make anchors`** records the section anchors of documents other repositories cite. A renamed
  heading now fails the gate instead of failing silently elsewhere: GitHub answers an unknown
  fragment with the top of the page, so the citing side keeps rendering a link that lands in the
  wrong place, and neither repository's link checker can see it - one resolves anchors only inside
  its own tree, the other does not have the tree. The snapshot duplicates data on purpose; that
  duplication is what turns a rename into a diff someone has to acknowledge.
- **Read-only through the bound identity alone, and the message that tells you which layer refused.**
  A sibling repository is changing its access point template default from UID 0 to a non-root user
  and asked for the measurement behind it, having only "root is a measurement condition, not a
  recommendation" so far. Measured: on a root-owned `755` volume, an access point bound to `nobody`
  **with no policy attached** serves `GetObject` and refuses `PutObject`, while the root-identity
  control on the same volume from the same caller writes. Read-only holds in Layer 2 on its own.
  Answering the question also turned up the trap it invites: this repository's own "read-only"
  access point does carry a non-root identity, yet what stops writes there is an explicit deny in its
  policy — **binding a non-root identity is not by itself read-only**, and the name says nothing
  about which layer acts. The three denials are now distinguishable from the error text, all three
  measured in one environment: an unqualified `Access Denied` is Layer 2, so searching the policy for
  it wastes the triage. Added to the decision tree's symptom table for the same reason.
- **`evidence-policy.md`: what the tiers do not answer** — a new section in all eight languages,
  prompted by a sibling repository whose own vocabulary distinguishes "documented but not chased on
  hardware" and "searched and found nothing", and which asked whether tiers should be added here to
  match. They should not, but the boundary was implicit and that is where a cross-repository link
  changes meaning. Now stated: a tier records **where a claim comes from**, not how far it was
  chased, so `documented` never implied that anyone reproduced it and the first of those two maps
  onto it without loss. The second is a statement about the documentation rather than about the
  product, so it is not a tier at all — it goes in the body with the date and scope of the search.
  Reaching for `hypothesis` there is the specific error the section names, because `hypothesis`
  asserts that a reasoned expectation exists. Summarized in `AGENTS.md` as well, since an agent
  deciding a tier reads that file and not this one.
- **The network layer of S3 access point authorization, and the two AWS pages that document it.**
  A sibling repository asked for one fact to be published so it could correct 15 documents against
  it: that an `Internet` origin access point *is* reachable through an S3 gateway endpoint. The note
  did not record which origin the `aws:SourceVpce` rows were measured on, and the records that would
  have settled it were not available — so it was re-measured from scratch rather than inferred, with
  the control the first run lacked. Changing only the condition value to a non-existent endpoint ID
  denies the same EC2 instance, which is what separates "the value matched" from "the condition is
  not evaluated on an Internet-origin access point". Reachability is decided by the caller subnet's
  routing, not by the origin type.
- **A layer the note was missing: the VPC endpoint policy.** Found while looking for the ARN
  primary source. [Configuring network access for Amazon S3 access
  points](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/configuring-network-access-for-s3-access-points.html)
  enumerates the authorizing layers and independently documents the same-account union this
  repository had measured, so the central claim now carries both a measurement and a citation. Added
  with it: condition-key availability — `aws:SourceVpc` / `aws:SourceVpce` / `aws:VpcSourceIp` exist
  only on a request that traversed a VPC endpoint, `aws:SourceIp` only on one that did not, and the
  last two are mutually exclusive, so restricting by source IP through an endpoint with
  `aws:SourceIp` compares nothing. Also that gateway endpoints do not route traffic entering the VPC
  from VPN, Direct Connect, Transit Gateway or peering, which is the documented explanation for
  on-premises callers being denied while in-VPC callers succeed.
- **A primary source for the access point ARN form**, which had been carried as unverified agent
  knowledge. The troubleshooting page names it as a failure mode: service roles created
  automatically by other AWS services may reference the alias as a bucket-form ARN, and the fix is
  the access point ARN form.
- **The file-system half of S3 access point authorization, measured.** The access point note
  previously covered only AWS-side policy evaluation, which left the most common `AccessDenied` —
  the one with no policy involved at all — unexplained. Added, each with a control in the same
  session: changing only the volume root's owner and mode bits flips `PutObject` between
  `AccessDenied` and success with no access point policy attached, so the two layers are
  independent; neither LDAP nor an Active Directory join is required, since an SVM-local UNIX user
  and a **workgroup-mode** local Windows user both served reads and writes, which is broader than
  the AWS troubleshooting page states; ONTAP file access auditing records only the SID of the bound
  identity, with `SubjectUserName` unresolved and a `SubjectIP` that is an AWS service address
  varying between two requests of one session, so neither the caller nor its address is recoverable
  from the audit log alone; and a UNIX-style volume carrying only mode bits produced **zero** audit
  records with auditing enabled on the SVM, while the NTFS control produced two — attaching an audit
  ACE via SLAG then broke the data path in both directions, for reasons left explicitly unconfirmed.
- **`reference/limits/`: the SVM ceiling depends on throughput capacity** — 6 SVMs at 128 MBps,
  measured from the refusal message. Recorded because the remedy for hitting it is raising
  throughput capacity, so verification SVMs consumed early can block a production one later.
- **`make test` (42 tests, stdlib `unittest`, no new dependencies), wired into `make all` and CI.**
  The repository previously had no tests at all, so every gate was trusted on the evidence that it
  printed success. Each suite is written to fail on a deliberate break rather than to confirm a
  clean tree:
  - the guard's **block / ask / allow** contract driven through a real subprocess and stdin event,
    because exit 2 is the only code that blocks and any other non-zero silently continues;
  - `.PHONY` completeness, since `docs/`, `scripts/`, and `tools/` exist as directories and an
    undeclared target of the same name makes `make` report "up to date" without running anything;
  - one synthetic break per documentation gate — evidence tier promoted without `verified_on`,
    a role-labeled callout, forbidden naming, vendor-versus phrasing, cross-language section
    drift, a broken internal link, a hand-edited language switcher;
  - hook wiring: matchers that compile and match real tool names, no over-escaped `\\\\.` pattern,
    no undocumented `$KIRO_*` variable, no command ending in `|| true`, block-intent hooks using a
    `command` action on a trigger that can actually block;
  - test discovery: every directory holding `test_*.py` must appear in the Makefile's `TEST_DIRS`.
- **A third verdict in the guard: `ask`.** Destructive-or-opaque calls now prompt instead of
  passing — `delete-file-system` / `delete-volume`, which can return success while silently not
  deleting behind an unexpired WORM log, and `create-volume --cli-input-json file://…`, whose
  payload the guard cannot read.

### Changed

- **No `llms.txt` entry is longer than 1,000 characters, and the long-entry baseline is empty.** The 18 entries over the budget (the longest 3,181 characters) were cut to summaries; the detail they dropped is in the linked notes, which were not changed. Terms the signposted reachability check needs stayed in the entries (TR-4572, TR-4598, SMB Multichannel and CA shares, Amazon Cognito and `webIdFederationData`). The file went from 82,852 to 69,850 bytes, still over the 64,000-byte budget, which is a warning.
- **The availability timeline in the file-protocol resource map now covers 2026-09 to 2026-11.** It adds the Oracle announcement of OCI NetApp Storage Service (announced, not available, GA planned within 12 months, no Region published) and the general availability of AWS Interconnect – multicloud with Microsoft Azure (us-east-1, ap-southeast-2, eu-central-1). The 2026-08 row said a preview should not be a design premise; it now says that row was a preview and points to the GA row. Region pairs are not written into the Hub; the route table points to the AWS page and to the Spoke table that is checked against it.

- **Two of the three unmeasured SMB items were measured upstream, and one of the two does not reduce
  to a number.** Three documents said all three were unmeasured; they now say two are measured, one
  is not, and the client-count result is conditional. **The three were updated in one commit** —
  leaving one behind would leave a measured item recorded as unmeasured, which is the same class of
  error as the reverse.
  - **The client-count test produced two tables with opposite conclusions, both measured.** Reading
    the same file from every client keeps scaling to 8 clients and 94 Gbps at the ONTAP port;
    reading non-overlapping regions flattens at 4. What decides it is whether the reads overlap, and
    the growth on the shared side is ONTAP's memory supplying the overlap. **The same shape appears
    on NFS, so it is not a protocol difference.** Citing either table alone as "how SMB scales with
    client count" describes a different product, so both are registered, each row saying the other
    is required.
  - **Those figures are not a baseline.** Six points ran inside about forty minutes with a 180-second
    steady window each, and AWS documents a network I/O credit mechanism, so burst and baseline are
    not separated at that window length. Recorded in the fit-conditions document as something an
    agent must not use as grounds.
  - **Sustained write does not decay, and is not client-bound.** 1,488.03 MB/s over a 900-second
    window, with 0.07% between the first and last third, and 0.6% between a 8-vCPU and a 36-vCPU
    client. **It matches neither published figure** — not the general rule of a third of throughput
    capacity, nor the exception table. On the same file system, node and physical port, NFS gives
    2,063.00 MB/s and SMB 1,488.03. Neither side has ruled on which reading is right, and the
    documents now say that one figure being closer to a published number is not grounds for
    doubting the other.
  - **Every SMB number here presupposes a setting that is off by default.** ONTAP ships SMB
    Multichannel disabled, and `dialect=3.1.1` negotiates without it, so a 3.1.1 connection can be
    single-channel while `max_connections_per_session` reads 32. Enabling it reaches only new
    connections, which means **a success response is not evidence that the connection it was issued
    for received the setting.** Added as a precondition rather than a footnote, because it invalidates
    a comparison silently.
- **The two VMware paths were described as one, and one of them had moved to GA.** `recent-updates.md`
  listed "AWS Transform and Amazon EVS support FSx for ONTAP as a storage target" in a single line, which
  reads as one capability with two entry points. They are different paths in different states: AWS
  Transform targets **data volumes during an EC2 rehost** and reached GA on 2026-08-30, while Amazon EVS
  offers FSx for ONTAP as an **external datastore for VMware you keep running**. Conflating them invites
  a reader to plan a datastore migration on the entry that cannot provide one. The Transform entry now
  states the GA scope explicitly — boot volumes always stay on EBS — and adds the constraints that bind at
  design time: agent-based replication only, five file systems per account, several LUNs inside one volume
  rather than the 1:1 ONTAP recommends, ONTAP settings not carried over, and Finalize being irreversible.
  The EVS entry drops the unsupported "GA" label: the 2025-06 What's New says public preview, the current
  user guide carries no preview notice, and **no GA announcement was found** as of 2026-09-04 — so the
  entry says that, with the search scope, rather than picking a status. The minimum ONTAP version for the
  Transform path is likewise recorded as not found in public documentation rather than guessed. The workflow doc
  claimed the whole tree was bilingual single files; only the hubs were, and the leaves were
  Japanese-only, so translating a leaf had no written rule. Hubs stay bilingual because copying them
  under `docs/en/` would put the same English in two files, and the copy nobody edits is the one readers
  find. Recorded with the consequence that bit during the first split: `sync_lang_switcher.py` normalizes
  `dir` and `dir/README.md` to one target, so once a language's directory exists a bare-directory link is
  reported as needing a hub that was deliberately never created, while the same link written as
  `README.md` is correctly treated as a fallback. Two links in `docs/en/` were repointed. Also records why
  `check_ja_only_markers.py` is *not* widened to `reference/` even though its pattern skips a
  Japanese-only leaf: `switcher-check` already covers that case, and one rule behind two gates drifts
  apart.
- **163 Japanese section headings across 36 files are now noun phrases, and `make lint` enforces it.**
  The rule landed in #77 and #79 with nothing enforcing it and every pre-existing heading in breach;
  this is the conversion plus `tools/check_heading_style.py`. They ship together on purpose: a gate
  that fails on 163 headings it did not cause is a gate that gets switched off. Assertions are carried
  by a suffix rather than dropped — `監査は 2 つの面に分かれ、片方に穴があります` became
  `監査の 2 つの面と、片方の穴の存在`, not `監査の 2 つの面と片方の穴`. 115 inbound anchor references
  were rewritten in the same commit.
- **Two boundaries in the detector were wrong, in opposite directions, and each was found only by
  running it against the whole tree.** `れ` was in the verb-ending character class; it is え-row, not
  う-row, so no dictionary-form verb ends in it and a bare `れ` ending is a nominalized 連用形 —
  `流れ`, `崩れ`, `遅れ` are nouns. That flagged an open-ended class no allowlist could have closed.
  In the other direction `ない` was missing, because it ends in い and the class excludes い so that
  `問い` and `扱い` stay clean; listing `ない` by name found twelve predicate headings the first run
  had passed. `make headings` now runs `--selftest` before the real check, so the gate proves it can
  still flag before it reports a clean tree.
- **20 anchors in the external contract moved, and no external citation actually consumed them.**
  The contract records every anchor of an externally cited *document*, not the anchors that are
  cited, so a `GONE` entry is a possible break rather than a confirmed one. The citing repository
  links to the two documents at file level with no fragment — checked against its current `main` —
  so nothing on that side lands anywhere new. The conservatism is worth keeping: the failure it
  guards against is silent, because GitHub answers an unknown fragment with the top of the page.

- **Three pieces of wording that read as jargon or as blame.** "床" was a metaphor for the minimum
  monthly charge and is now named as that; the English "floor" was doing double duty for a cost
  minimum and for a lower-bound duration, so the cost sense became "minimum monthly charge" and the
  duration sense became "at least" or "lower bound". "本番へ戻す" did not say which direction data
  moves, and is now "スタンバイ系からアクティブ系へのデータの切り戻し", with the English
  correspondingly explicit. And "払わされる" — along with the English "swallow the higher bill" and
  "what `All` tiering costs you" — framed a documented minimum as something imposed on the reader;
  those now state the constraint without the grievance. No figure or claim changed.
- **`復元` became `リストア` throughout the data-protection note, and `ネイティブ` was replaced with the
  service name.** "Native" names no service, so the paths are now called `CopyBackup` and AWS Backup.
  No externally cited anchor used either word, so `make anchors` still passes; the note's own
  internal link moved with its heading.

- **The backup-copy diagram draws the AWS Backup restore path too, and says the restore constraint is
  shared.** Both paths land on the same requirement — an existing file system and SVM in the
  destination Region, and a new volume — so the figure now runs an arrow from the backup vault into
  the same "created when recovering" frame rather than from the native copy alone. Drawing the
  constraint once per path was what made it look specific to `CopyBackup`.
  Diagram wording follows the article: 復元 became リストア, and "the native CopyBackup" became "the
  FSx for ONTAP CopyBackup", because "native" names no service.

- **`AGENTS.md` gave itself 341 bytes of headroom, which is not headroom.** The size budget was
  restored by trimming prose in the commit that broke it, and a sibling repository pointed out what
  that leaves behind: with the budget nearly full, the next edit to a file read on every turn gets
  spent shortening sentences rather than saying more, so the document gets worse instead of shorter.
  They had measured their own at 88 bytes remaining and moved a section out. Same fix here — the
  documentation design principles are authoring guidance, needed when restructuring a README and not
  on every turn, so they now live in `docs/agent/documentation-design.md` with one index line left
  behind. Headroom 341 bytes to 1,307. The drift check earned its keep twice while doing it: it
  refused the move until the new file was tracked by git, and again until the steering loader pointed
  at a tracked body.
- **`CONTRIBUTING.md` states which translation drift the gates do not catch.** Previously that limit
  existed only in a merged pull request body and a tool docstring, which is to say nowhere a
  contributor reads first. Value drift fails `make i18n-check`; a change to a claim's *backing* -
  "documented" becoming "observed once" - moves no literal and passes every check. The section says
  so, records that this was published once, and gives the only remedy available: touch `ja` and `en`
  in the same commit.
- **The access point note was retitled, renamed, and reorganized around the two layers, and its
  vocabulary now follows the AWS Japanese documentation.** The previous title asserted a conclusion
  in the negative ("an Allow is not an upper bound"), and the filename asserted it too, which fixes
  a conclusion into a path that outlives it. Both now name the subject: **evaluation order and the
  two layers that narrow access**. `上限` for a permission ceiling is a literal translation that does
  not appear in the AWS Japanese documentation and has been replaced throughout, along with
  `和` → `結合` and `暗黙の拒否` → `暗黙的な拒否`, in the note and in the decision tree so the two read as
  one vocabulary. Sections are ordered Layer 1 model → Layer 1 how-to → Layer 2 → audit, removing a
  jump back and forth between the layers. **The old path
  `notes/access-point-policy-allow-is-not-a-cap.md` no longer exists**; every reference in the
  repository was updated, including the eight `navigation.md` files and `llms.txt`.
- **Task-specific material moved out of `AGENTS.md` into tracked `docs/agent/`** (localization
  workflow, architecture diagram standards, pitfalls, carried-over domain knowledge), reducing a
  file read on every turn from 37.5 KB to 26.4 KB. `.kiro/steering/` now holds only thin loaders
  recording when to read each one, and `AGENTS.md` keeps a one-line index. The 15.5 KB
  always-loaded workspace steering file was replaced by a 0.75 KB loader: it restated rules that
  `AGENTS.md` already carries, which is how two copies drift apart, and `.kiro/` is not published
  so nothing there is available to a reader of the repository.
- **CI calls Makefile targets instead of repeating their commands.** The linted path list lives
  once in `PY_PATHS` and test directories in `TEST_DIRS`, so local and CI cannot inspect different
  trees.

- **The first two checklists outside the build phase**, both derived from notes that already exist so
  that no new factual claim was introduced. Sources were re-pulled on 2026-08-11 and each checklist
  states that date, because commands and limits move.
  - **[Cutover-day checklist](docs/ja/playbooks/03-migrate/checklists/cutover.md)** is ordered by
    position relative to the outage rather than by topic, since **downtime is only the interval
    between stopping clients and resuming them** — the transfer completes before it. Everything that
    can be done with clients still running is kept in a separate section, so moving an item into the
    outage window is visible as a mistake. It names the four SnapMirror actions that force a fresh
    baseline sync, and states plainly that no operation reverts a cutover: rollback is a decision
    about data already written to the destination.
  - **[Inventory checklist](docs/ja/playbooks/01-assess/checklists/inventory.md)** annotates every
    item with the later irreversible decision it feeds, and excludes anything for which that use
    cannot be written. Two items are called out as the ones most often missed — the largest file size
    (above 50 GiB an S3 access point cannot be the write path) and the count of sharing forms that
    have no ACL counterpart.
- **`make i18n-check` now compares any document that exists in both Japanese and English**, not only
  Tier 1 and Tier 2. Tier 3 English stays optional — a file enters the check only by being
  translated, so the gate cannot block a Japanese-only note. What it can do is stop an existing
  translation from drifting, **which it caught on its first run**: the English copy of "Having
  snapshots is not the same as being able to recover" was missing two subsections, and they were the
  two that matter most — that 1,023 is the ceiling only when there is space for the metadata, and
  that locking snapshots disables the keep-count so an hourly schedule can reach 1,023 undeletable
  snapshots. Both are now translated.
  - The gate was verified in both directions before being trusted: it reports 20 groups in parity,
    and appending one heading to an English file makes it fail with the file and the marker count.
- **Glossary coverage for terms the notes already use**: HA pair, FlexVol, FlexGroup, constituent and
  inode under storage structure; XDP, common snapshot and Compliance Clock under data protection; and
  two new sections for identity (Active Directory, SID, LDAP, Kerberos, DACL/SACL) and for
  performance and billing units (throughput capacity, baseline versus burst, SSD tier, capacity pool
  tier, tiering policy). Every entry carries an inline link to the AWS or NetApp page it came from.

- **A migrate-phase note for SaaS and cloud storage sources, carrying only the planning half.** The
  transfer mechanisms — DataSync location types, each SaaS admin API, the S3 access point size
  limits — stay in the sibling repository's document and are linked rather than restated, so what is
  here is what to establish, what to measure, and where to stop.
  - **Three checks classify the source before any method evaluation**: whether it exposes an
    S3-compatible API, whether it is self-hosted open source, and — the one most often skipped —
    whether the object storage is primary storage or an external mount. In a primary-storage
    configuration the bucket holds only identifier-keyed bodies, so **copying it succeeds and still
    cannot be restored**; the failure surfaces later as users unable to open their own files.
  - **Tenant admin authorization is an organizational question, not a technical one.** The five main
    collaboration SaaS products offer tenant-wide admin authorization, so per-user OAuth consent is
    not required and the migration can be run centrally. What has to be established is whether the
    organization can issue that credential for the migration window, and whether a revocation step
    exists.
  - **Two Assess numbers are added because discovering them late rebuilds the plan**: largest file
    size, since above 50 GiB the file cannot be written through an S3 access point, and the count of
    external shares, which sizes the un-mappable part of the permission model.
  - **Go/No-Go is stated as three stop conditions**, deliberately without numeric thresholds: many
    sharing forms with no ACL counterpart (the work is a redesign, not a migration), rate limits not
    yet measured (**do not fix a downtime figure**), and an undecided system of record.
  - **Whether migration is the requirement at all is checked first.** Bedrock Knowledge Bases managed
    connectors provide cross-source search without moving bytes; the constraint is stated
    symmetrically — content still leaves for embedding generation, so "not migrating" does not mean
    the data stays put.
  - Six items the primary source marks unconfirmed are carried over as unconfirmed, including that
    the DataSync location and Bedrock connector coverage are a 2026-08 snapshot.
  - Linked from the 03-migrate and 01-assess module READMEs in both languages, and from the migration
    method decision tree, which covers only ONTAP and on-premises NAS sources.
- **A `workshop-studio/` area, holding what a published workshop does not tell you.** The first
  scenario covers running the public FSx for ONTAP S3 access point workshop as a 90-minute community
  session. It deliberately does not restate the workshop's instructions — those are one click away —
  so the content is measured durations, module selection, and the dependencies between modules.
  - **The headline measurement contradicts the workshop's own figure.** Generating the 1,952 EDA log
    files is stated as "about 90 seconds" inside a 10-minute module; measured it is **2.50 seconds**.
    Across every module selected for the 90-minute cut, total machine time is about **35 seconds** —
    so the schedule is governed by narration and GUI waits, not by compute. Access point creation
    reaches `AVAILABLE` in 14.27 s, all 1,952 keys list in 1.53 s, and each of the five Athena
    queries returns in 2–3 s.
  - **One hard constraint survives**: the Amazon Quick knowledge base sync, stated at 5–10 minutes.
    The timetable therefore starts it early and overlaps it with the Athena module, which is the only
    elastic block — 5 queries at ~3 s each compress or expand freely.
  - **A dependency the workshop's own module list hides.** The summary CSV is produced in the
    QuickSight Dashboards module's Step 1, but the Athena and Glue modules both read it. Dropping the
    dashboards module wholesale — the obvious cut for time — leaves the Athena queries returning zero
    rows.
  - **Three failure modes whose error messages point away from the cause**, recorded because a
    facilitator loses minutes to each: a Glue crawler blocked by **Lake Formation** with a message
    that never mentions the access point; `us-east-1` hardcoded into policy ARNs across seven modules,
    surfacing in another Region as access denied rather than as a Region mismatch; and IAM propagation
    making the first crawler-creation attempt fail on correct input.
  - **The Lake Formation workaround is recorded as unverified, not as a fix.** Granting the crawler
    role the missing permission requires Lake Formation administrator rights, which the test
    environment did not have, so the grant was refused with `Invalid principal`. What is established
    is the asymmetry that drives the curation decision: Athena succeeds without the crawler, because
    the table can be created by the participant's own principal.
  - **The Amazon Quick module was then measured too, and it is the one that governs the schedule.**
    The knowledge base sync took **11.5–14.1 minutes** against a stated "3–5 minutes" (and a
    "5–10 minutes" claim elsewhere), so the timetable now starts the sync at the 40-minute mark and
    leaves **25 minutes** before the module that depends on it. Once synced, a natural-language
    question answered in **under 54 seconds**.
  - **`Status: ACTIVE` from the API is not readiness.** `list-knowledge-bases` reported `ACTIVE`
    after 16.4 s while the console still showed `Syncing / In progress` for another eleven minutes.
    A status or metadata operation and a data-path operation can cover different layers, so readiness checks
    must exercise the path the next step will use.
  - **The answer was verified against ground truth, not just observed.** Quick's per-feature
    breakdown of license failures matched the summary CSV exactly (17 total; 6/5/4/1/1), and it cited
    individual log files. Recorded alongside it: the same data supports two defensible counts of
    "license failures" — 17 rows carry a `license_feature`, but only 10 have `failure_type` set to
    `License Failure` — so the question has to say which one it means.
  - **A setting the workshop never mentions is mandatory**: Quick's account-level *Quick access to
    AWS services → Amazon S3*. Without it the knowledge base fails with "You do not have permissions
    to access the S3 bucket" no matter how the IAM and access point policies are written. A
    brand-new plain bucket failed identically, which is the cheapest way to prove the cause is not
    access-point-specific. Two further wrinkles: the bucket picker **does not list access point
    aliases** (add them through *Use a different bucket*), and a prefix is rejected on the connection
    step but accepted at the knowledge base's *Add specific content* step.
  - **`put-access-point-policy` replaces the whole document**, so the workshop's copy-paste command
    silently drops existing statements — the workshop does this to itself, module 08 overwriting
    module 07. Worse, **a policy naming a deleted role cannot be written back at all**: the principal
    is returned as a bare `AROA...` unique ID, which `put` rejects as `Invalid principal`. Such a
    policy is readable but not re-submittable, so merging is impossible until the dead statement is
    dropped. Generalized rule recorded: delete resource policies that name a role *before* deleting
    the role.
  - The dashboards and automations modules remain **listed as unmeasured rather than estimated**.
    `aws quicksight create-knowledge-base` does exist, so the sync can be moved out of the event
    window entirely — which, at 11.5+ minutes, is the recommendation.
  - **AgentCore Gateway is costed rather than measured**, and the estimate is labelled as such:
    35–45 minutes if attendees build it, 15–20 if the gateway is pre-built and only the Quick
    integration is done live, 8–10 for a facilitator demo. The 254-line CloudFormation template
    pasted by hand is the dominant risk, not the 5.5–7.5 minutes of unavoidable service waits.
    Fitting the 15–20 minute variant requires pre-syncing the knowledge base, which frees the Athena
    block — a trade that costs the "same data, also readable by SQL" message and the answer-checking
    demonstration.

- **Snapshot locking (Tamperproof Snapshot) is documented as a second instance of the same lock-in class**,
  not as a SnapLock footnote. It matters because **it applies to volumes that are not SnapLock volumes at
  all** (ONTAP 9.12.1+), so "we do not use SnapLock" is not protection. ONTAP's own enable-time warning
  states the shape: locking cannot be disabled until every locked snapshot expires, and a volume with
  unexpired locked snapshots cannot be deleted — which is one of the five conditions in the `525057`
  refusal already recorded here.
  - **The compound trap is the new finding.** Retention overrides the snapshot keep count, so locked
    snapshots accumulate past a policy's count. Combined with the **measured** ceiling of 1,023 snapshots
    per volume, an hourly schedule with a long retention can arrive at 1,023 *undeletable* snapshots, at
    which point new snapshot creation stops and waiting out the retention is the only recovery. The
    checklist now asks for retention × frequency < 1,023 to be calculated before enabling.
  - **The failure mode inverts relative to the audit log volume.** There the six-month floor itself was
    unacceptable, so the fault was "could not choose". Here retention is settable down to hours, so the
    fault would be **"could have chosen and did not"**.
  - **No AWS API parameter exists** — `CreateOntapVolumeConfiguration` has no field for it, so it is
    reachable only through ONTAP. That also means **no AWS-side guardrail**: no IAM condition key, no
    console warning. Any credential that reaches ONTAP can create the lock, which is now a checklist item
    about who holds `fsxadmin`.
  - **The FabricPool interaction is recorded as unresolved rather than answered.** ONTAP documentation lists
    FabricPool under unsupported features; a NetApp KB treats FSx for ONTAP as an exception because its object store
    is managed and inaccessible. Capacity-pool tiering *is* FabricPool, so this is not academic — but it
    stays `documented` with the tension stated, because verifying it would mean creating the lock. AWS
    Support has been asked for the FSx for ONTAP position.
  - The guard covers these operations now, and **proved itself the moment it was wired up**: it blocked an
    attempt to run its own verification command, because that command contained `-snapshot-locking-enabled`
    as a literal string. The correct response was the built-in `--selftest` (26 cases, both directions), not
    rewording the sample to slip past the pattern — so the cases live inside the script.

- **A rule, a mechanism, and a note covering irreversible operations**, written because this repository
  broke the rule it already documented. During the verification recorded below, a SnapLock audit log
  volume was created without asking which retention period to use, and the governing warning was read
  only after the operation would not reverse. One 128 MiB volume made the volume, its SVM, and **the whole
  file system** undeletable for six months. Privileged delete had already been set to
  `PERMANENTLY_DISABLED`, closing the last route out. **The feature behaved exactly as specified** — the
  failure was in the approval step, and the verification itself produced no usable finding.
  - New note: [approval for an irreversible operation is separate from approval for the task](docs/ja/domains/security-governance/notes/irreversible-operations-need-separate-approval.md).
    It states the gate — never infer a retention value, name the widest scope and its cost, say whether
    any documented early exit exists, and **read the delete page before the enable page**, because
    reversibility is a property of the exit and is documented separately from the entry.
  - The scope is deliberately wider than SnapLock. The same shape appears in S3 Object Lock, S3 Glacier
    Vault Lock, AWS Backup Vault Lock, and EBS snapshot lock: **a feature whose purpose is to remove the
    ability to delete cannot be enabled on an implementer's own judgement**, because working correctly it
    is indistinguishable from an outage you caused.
  - New mechanism: `scripts/guard_irreversible_ops.py`, stdlib-only and project-agnostic, blocks matching
    mutating commands while leaving read-only inspection alone — an implementer who cannot read the current
    state will guess instead. It blocks rather than prompts, on the reasoning that a prompt gets approved
    in the flow of work whereas a block forces the reasoning into the conversation. Over-blocking is
    treated as a defect for the same reason: a guard that fires on reads gets switched off, and one such
    case (`get-object-lock-configuration` matching a `lock-` verb) was found and fixed during testing.
  - `AGENTS.md` carries the rule so it travels with the repository, and the pre-production checklist now
    lists the audit log volume and the permanently-disabled state among the irreversible items — the
    checklist previously named SnapLock enablement but not either of these.
  - **Deciding not to use privileged delete removes the exposure entirely**, since the audit log volume is
    only required in order to use it. That is now the first thing the checklist asks.

- **Verified against a live file system through the ONTAP REST API**, which reaches behaviour the AWS API
  does not expose. Recorded in [limits](docs/ja/reference/limits/) with the environment and the access path.
  - **A SnapLock audit log volume locks the volume, its SVM, and the whole file system from deletion for at
    least six months — Enterprise mode included.** This is the most consequential constraint recorded so
    far, and it corrects an earlier implication in this repository: the previous text said releasing the
    designation "requires an ONTAP-level operation", which reads as though ONTAP-level access solves it.
    **It does not.** The SVM-level designation can be released via ONTAP REST — after unmounting, which is
    itself a required first step — but the volume's own `is_audit_log` field is read-only, so the volume
    stays undeletable until retention expires. The scope beyond the volume is documented by AWS in a
    warning; the operation-by-operation results are measured here. Creating one during this verification is
    why a single verification volume remains in the environment.
  - **The 1,023 snapshot ceiling is now measured, not just cited** — and the measurement changed the advice.
    On a 100 MiB volume creation stopped at **694** with `No space left on device`; after growing the same
    volume to 8 GiB it stopped at exactly **1,023** with `Cannot exceed maximum number of snapshots.` So
    **1,023 is the ceiling given enough space**, and on a small volume the space limit binds first — with an
    error that, as with inode exhaustion, names capacity rather than the real cause. Each snapshot cost
    roughly **150 KiB even on an empty volume**, which matters when planning retention against the 5%
    default snapshot reserve.
  - **A failed volume deletion cannot be diagnosed from the AWS API.** `delete-volume` is accepted, moves to
    `DELETING`, then silently returns to `CREATED` — no error, no `AdministrativeActions` entry. The reason
    appeared only in the ONTAP REST job message. Worse, **blockers surface one at a time**: clearing the
    first revealed a second, with no way to see the full list up front.
  - **A leftover backup blocks deletion while looking like something else.** ONTAP reported a SnapMirror
    relationship, but the visible relationship list held only an unrelated entry on another SVM and the
    source-side query returned nothing. The actual cause was an `AVAILABLE` backup, identifiable by the
    `backup-<backup-id>` snapshot it leaves on the volume. Hence the practical note to delete verification
    volumes with `SkipFinalBackup=true`, or the final backup blocks the next deletion.
  - **The ONTAP version is obtainable after all**, which corrects a limitation stated throughout the earlier
    read-only work. `DescribeFileSystems` does not return `FileSystemTypeVersion`, but ONTAP REST
    `GET /api/cluster?fields=version` returns `NetApp Release 9.17.1P7D1`. Only one of the two file systems
    was queried, so the sections resting on the other still carry no version — stated per section rather
    than applied to all of them.
  - The access path is recorded because it is the part that generalizes: a **Session Manager port-forward**
    to the management endpoint needs **no additional IAM permission on the instance and puts no password
    into SSM command history**, unlike passing credentials through `send-command --parameters`.

- **Five claims verified with create, modify and delete operations** against a live file system, recorded
  in [limits](docs/ja/reference/limits/) with the environment and method. Two of the seven candidates were
  declined and two turned out not to be measurable this way; all four are listed with the reason.
  - **The strongest result is inode exhaustion.** On a 20 MiB volume: 566 inodes total, **96 already used
    on an empty volume**, 470 files created to reach 100%. At that point `df -h` still showed **19M with
    448K used (3%)**, creating a new file failed with **`No space left on device`**, and **writing to an
    existing file still succeeded.** So the error names the wrong resource, and the symptom is partial —
    creation stops while writes continue, which is a harder failure to diagnose than a total stop.
  - **DP volumes cannot be backed up** — confirmed with a control: the same `CreateBackup` call succeeded
    on an RW volume, so the rejection is not a permissions or environment artefact.
  - **The CLI tiering default is now causal, not correlational**: a volume created via AWS CLI with no
    `TieringPolicy` came back `SNAPSHOT_ONLY` / cooling `2`. The console side remains unverified and is
    labelled as such.
  - **SnapLock**: `PERMANENTLY_DISABLED` is terminal, with both `ENABLED` and `DISABLED` rejected. And the
    retention mode is fixed in a stronger sense than "cannot be changed" — **`UpdateVolume` has no
    parameter for it at all**, the same shape as deployment type.
  - Also recorded three boundaries found by trying: **`CreateSnapshot` is OpenZFS-only** so ONTAP snapshots
    are outside the AWS API; a **SnapLock audit log volume cannot be deleted through the AWS API** and can
    only be mounted at `/snaplock_audit_log`; and **`UpdateVolume` is asynchronous and records no
    `AdministrativeAction`**, so a 200 response is not confirmation. That last one produced a false
    "silently ignored" diagnosis during the work, which is recorded rather than quietly corrected.
  - Not measured, with reasons stated: 4,091 backups (impractical), the 90%/98% tiering thresholds
    (**declined** — cannot be isolated from live volumes on the same file system), and patch-time I/O pauses
    (needs a maintenance window plus sustained load). The 1,023 snapshot ceiling was listed here as needing
    ONTAP credentials; it has since been measured, above.
- **Case studies are now findable by industry and by workload**, via a new linked index of
  [published FSx for ONTAP case studies](docs/ja/case-studies/public-case-studies.md). Both axes reach the
  same material, because a matching workload is often more useful than a matching industry and a reader
  arriving with either attribute should land somewhere.
  - Industry axis: energy, semiconductor/EDA, financial services, healthcare, medical devices, telecom,
    public health and education, media, and IT — plus one account whose industry is not disclosed.
    Workload axis: NAS migration, SQL Server, EDA, SaaS tenancy, hybrid and branch caching, media
    production, and multi-Region deployment.
  - **Figures from those accounts are deliberately not restated.** Most published case studies omit the
    ONTAP version, Region, configuration and measurement method, which puts them below `documented` in
    this repository's terms — they establish that an organization published an account, not a value to
    design against. A seven-point "what to check while reading" table makes that judgement transferable
    instead of asking readers to take it on trust.
  - Industry-specific *design* material is listed separately from case studies, since an EDA design-guidance
    paper is more use for a decision than an EDA success story. TR-4937 is cited **by report number rather
    than URL**, because that distribution URL moves and a number does not.
  - The directory now separates **three** kinds rather than two: public, field, and verification.
- **`case-studies/` has its first entry**, and the directory now distinguishes **two kinds**: field cases
  from technical-support work, and **verification cases from this repository's own environment.** The
  distinction exists so a reader cannot mistake whose environment is being described — both are
  single-environment observations, but only one comes from an engagement.
  - The first entry is a verification case: [a documented default did not
    reproduce](docs/ja/case-studies/documented-default-did-not-reproduce.md), written about the inode
    correction in this same release. It is the shape the template asks for and rarely gets — an account of
    **being wrong**, with the three things that did not go as expected stated plainly: the cause was the
    absence of measurement rather than weak research, **the incorrect table was the more usable one**
    (specific thresholds beat "measure it yourself" as guidance), and the observation was a *negative*
    result, which supports "not seen here" but not "does not exist".
  - **No engagement case studies were invented.** Case studies are accounts of real work; fabricating them
    would misrepresent experience rather than merely misstate a fact. The directory index stays honest
    about having one entry.
- **`reference/comparison/` now has content**, where the index previously read "none added yet". Two
  matrices, both following the directory's own authoring rules — trade-offs stated symmetrically
  including for the recommended option, a "how to choose" section, and a dated comparison point.
  - [Data protection methods](docs/ja/reference/comparison/data-protection-methods.md): snapshot, volume
    backup, AWS Backup and SnapMirror, plus the two SnapLock modes as a separate axis since **immutability
    is not a recovery method**. Frames the four as **not alternatives** — they cover different failure
    domains and are combined rather than chosen between. The constraint that decides DR designs gets its
    own section: only read-write volumes can be backed up, so backing up a SnapMirror replica is not
    available and the backup has to be taken on the source side.
  - [Tiering policies](docs/ja/reference/comparison/tiering-policies.md): `NONE`, `SNAPSHOT_ONLY`, `AUTO`,
    `ALL`, organized around the two axes that actually differ — what gets moved, and whether a read pulls
    it back. Includes the **measured defaults** and states plainly that while `AUTO` and `SNAPSHOT_ONLY`
    volumes coexisted in one file system, **which creation path produced which was not recorded, so the
    causal claim was not verified** — only the values.
- **First `verified` entries from a live environment**, in [limits](docs/ja/reference/limits/): SSD IOPS
  defaulting to 3 per GiB, `AUTO` cooling defaulting to 31 days and `SNAPSHOT_ONLY` to 2 across 32
  volumes, first-generation Single-AZ running one HA pair, the maintenance window format, and the absence
  of any deployment-type parameter on `update-file-system`. All matched the documentation.
  - Recorded with the environment and method the evidence policy requires, including two honest gaps:
    **the ONTAP version could not be captured** (`DescribeFileSystems` returned no
    `FileSystemTypeVersion`), and the measurement was **read-only observation** — nothing was created,
    modified or deleted.
  - A **"not yet measured" table** lists what stays `documented` and names the operation each would
    require, so the boundary between observed and cited is visible rather than implied. No note was
    promoted to `verified` wholesale, because no note's central thesis was reproduced end to end — only
    specific values were.
- Note: [p99 is not available from volume operation-time metric pairs](docs/ja/domains/performance/notes/what-you-cannot-read-from-cloudwatch.md).
  The volume read/write/metadata latency pairs expose **total time and total operation count, with `Sum`
  as the valid statistic** — so dividing each pair yields a period average and does not produce a request
  distribution. Obtain p99 from client or other request-level telemetry. Other FSx for ONTAP CloudWatch
  metrics support other statistics and per-dimension series.
  - The reproducibility finding: **burst credits sway a benchmark.** A file system accrues credits while
    below baseline and spends them to exceed it, so the same test run with a depleted balance returns a
    different number. A benchmark that does not record `FileServerDiskThroughputBalance` and
    `FileServerDiskIopsBalance` before starting is not reproducible even when the procedure is identical.
  - Also settles two questions by stating what does **not** exist: **there is no per-protocol bandwidth
    allocation** — NFS, SMB, iSCSI and S3 access points share one HA pair's budget along with background
    tasks, and the only documented prioritization is client traffic over background work. And **cache size
    cannot be set directly**; in-memory and NVMe cache size is determined solely by throughput capacity,
    so "give it more cache" means "raise throughput capacity".
- Note: [the AD dependency lasts the lifetime, not just the join](docs/ja/domains/multiprotocol-identity/notes/ad-dependency-lasts-the-lifetime.md).
  A valid service account is required **for the lifetime of the file system**, because replacing a failed
  file system or SVM and patching ONTAP both require unjoining and rejoining the domain. So an expired
  credential is **symptomless in normal operation** and surfaces at the next maintenance window. If no
  maintenance window occurs within 14 days after an ONTAP patch is released, the service proceeds with
  maintenance. "AD integration is working" is a statement
  about normal operation only.
  - Two AD-side actions silently break things: **moving the computer objects FSx for ONTAP created**, and
    **deleting the directory while an SVM is joined**. Both leave the SVM misconfigured.
  - Join failure names two causes — unmet port requirements or insufficient service account permissions on
    the target OU — and **the error text does not distinguish them**, so checking both in order is the
    correct procedure rather than a thorough one.
  - For dual-protocol access, records the layer usually missed: protocol **version** is enabled separately,
    so NFS v3 can be disabled while NFS is enabled, and v3 needs six ports where v4 needs only TCP 2049.
- Note: [an S3 access point authorizes every request as one identity](docs/ja/domains/data-utilization/notes/reaching-data-without-copies.md).
  `FileSystemIdentity` is the identity used to authorize **all** file access requests made through an S3
  access point, so **the original per-file ACLs do not carry into anything reading through it.** IAM and
  CloudTrail still show who called, but the file-system layer never evaluated whether that person could
  read the file.
  - This is the starting point for AI and RAG permission design, not a detail: permissions are flattened
    at the moment the index is built, so retrieval scoping has to be designed **in the index** — either
    one index and access point per permission boundary, or permission metadata carried in the index and
    filtered at query time. Leaving it to file ACLs does not work on this path.
  - Covers the three ways to reach data without copying and what each costs: S3 access points, FlexClone,
    and FlexCache. **FlexCache suits read-heavy workloads with infrequent changes**, because a change at
    the origin requires the cache to refresh — and cache misses and writes are both bound by the link to
    the origin, so the path decides the performance rather than the cache existing.
  - Both FlexCache and FlexClone are **ONTAP CLI only**, which is another instance of the IaC boundary.
- Note: [enabling SnapLock is not the same as locking](docs/ja/domains/data-protection/notes/snaplock-and-layered-ransomware-readiness.md).
  SnapLock carries **three separate irreversible decisions**: enabling it on a volume, the retention mode
  (`COMPLIANCE` or `ENTERPRISE`, which cannot be changed once set), and permanently disabling privileged
  delete, which is a terminal state. And enabling SnapLock locks nothing by itself — the retention period
  and the WORM transition do.
  - Privileged delete is narrower than it sounds. It is Enterprise-only, requires a **SnapLock audit log
    volume in the same SVM** first (minimum retention six months), and **cannot be used on a file whose
    retention has already expired** — a normal delete is what works then. Reading it as "an admin can
    always delete" produces the wrong runbook.
  - Ransomware readiness is written as four layers with each limit stated: prevention via FPolicy only
    catches extension-driven behaviour, detection is not recovery, snapshots live in the same file system
    and die with the volume, and SnapLock Compliance buys immutability at the price of **not being able to
    delete it yourself either**, which is a capacity commitment for the length of the retention period.
- Note: [maintenance proceeds if no window occurs within 14 days after a patch release](docs/ja/playbooks/05-operate/notes/maintenance-cannot-be-deferred.md).
  ONTAP patching is performed by the service and typically occurs once every several weeks. The 14-day
  condition applies **after a patch is released**: if no maintenance window occurs in that period,
  maintenance proceeds. It is not a statement that maintenance occurs every 14 days.
  - Two states make patching materially worse, and both are avoidable in advance. **SSD above 90% causes
    throughput to be throttled for the duration of patching** — a third consequence of that band, on top
    of the caching change already recorded. And on Multi-AZ, **missing routes with no room left in the
    route table disconnect connected clients** for the duration of patching.
  - The I/O pause happens **twice**, not once: failover before patching a file server and failback after,
    each under 60 seconds. Whether that is acceptable is decided by application timeouts, not by the
    storage figure, so the drill measures the application rather than the platform.
  - Also recorded: offline volumes are brought online for the patching window and are **not accessible to
    clients** while that lasts, so a deliberately offline volume does not stay offline.
- Note: [the IaC boundary is set by the API surface](docs/ja/playbooks/04-build/notes/what-iac-cannot-reach.md).
  What to manage in IaC is settled before it is decided, because some settings simply cannot be reached
  that way. File systems, SVMs, volumes, backups and tags are template-managed; **SMB encryption
  enforcement, the volume inode maximum and FlexVol-to-FlexGroup conversion are ONTAP CLI only.** So a
  successful template does not mean a complete configuration, and verification has to cover two layers.
  - The trap in the template itself: **`RootVolumeSecurityStyle` on an SVM is `Replacement`**, so changing
    it recreates the SVM. That is a different situation from volume-level security style, which is
    modifiable.
  - **Omitting `SvmAdminPassword` costs least privilege**: without it, managing that SVM requires
    `fsxadmin`, which is a file-system-wide administrator. Setting it allows `vsadmin` instead.
  - FlexClone has an interaction worth knowing before relying on it for test environments: **creating a
    clone after an SSD decrease operation has started pauses that operation** until the clone is deleted.
- Note: [the rollback window closes when clients start writing](docs/ja/playbooks/03-migrate/notes/where-the-rollback-window-closes.md).
  A SnapMirror destination is **read-only until the relationship is broken**, and breaking it does not
  affect the source — so rollback is free right up until clients write to the destination. After that,
  going back means discarding those writes or reversing the replication direction. **There is no "undo
  the cutover" operation**, which is why the note frames rollback as a data decision rather than a
  configuration one.
  - The largest schedule risk is elsewhere: **incremental transfer depends on the newest common snapshot**,
    so deleting SnapMirror's snapshots on the source forces a full baseline transfer again.
  - Records that downtime is bounded by `quiesce` through remount, not by transfer time, so the thing to
    shorten is the cutover procedure. And that `Idle` means "not transferring", not "current" — data
    recency is read from `Last Transfer End Timestamp`.
- Note: [tiering defaults differ by creation method](docs/ja/playbooks/06-optimize/notes/tiering-defaults-differ-by-creation-method.md).
  **The default tiering policy depends on how the volume was created.** The console defaults to `Auto`
  with a 31-day cooling period; the AWS CLI, the API and the ONTAP CLI default to `Snapshot Only` with
  2 days. Those policies do not move the same data — `Snapshot Only` never tiers user data — so a
  console-built test environment and an IaC-built production environment tier differently while both
  look like "the default".
  - Whether a read pulls data back to SSD also depends on the policy **and on the access pattern**:
    under `Auto` a random read promotes the block back to primary while a sequential read (an antivirus
    scan, for instance) leaves it cold, and under `ALL` a read never promotes. So `ALL` keeps paying
    capacity-pool request charges on data that is read repeatedly.
  - Records an ordering rule the repository had not stated: **try changes in order of reversibility**,
    not expected impact. Tiering policy and storage efficiency are reversible, throughput is reversible
    with a failover, and adding HA pairs is not reversible at all — so it goes last.
- Note: [at-rest encryption is automatic; in-transit conditions differ by method](docs/ja/domains/security-governance/notes/what-the-platform-gives-and-what-stays-yours.md).
  Encryption at rest cannot be disabled and covers data and metadata. Key selection remains a creation-time
  decision: omitting `KmsKeyId` uses the Amazon FSx-managed key, while a KMS key that you manage can be
  specified. There is no shared in-transit default. Nitro encryption is automatic when its EC2 client,
  generation, Region and network-path conditions hold; SMB encryption is off when the SVM is created and
  can be required per SVM or share; NFS Kerberos and IPsec each have their own prerequisites. Requiring SMB
  encryption also **disconnects clients that do not support it**, so it is a security change and an
  availability change at once.
  - The finding most likely to surface during an audit: **SMB access auditing records only the first
    read and the first write per object.** Opens, deletes, renames and unlinks are recorded, but
    "how many times did this user read this file" cannot be answered from the log.
  - Deliberately stops at what gets asked and what can be stated as fact. Compliance determinations
    belong to the reader's own audit and legal process, so the note makes that boundary explicit.
    Question 5 of that module, on the OT/IT boundary, is left unanswered rather than filled with
    material this repository has no source for.
- Note: [billing splits into provisioned and consumed](docs/ja/domains/cost/notes/provisioned-versus-consumed.md).
  SSD capacity, SSD IOPS and throughput are billed on **what is provisioned** — unused space included —
  while capacity pool and backups are billed on **what is consumed**. Most estimate errors sit on that
  line. Capacity pool additionally carries **per-read and per-write request charges**, so tiering data
  that turns out to be read regularly can cost more rather than less.
  - **Deduplication and compression do not lower the bill.** They reduce consumed space, but SSD is
    billed on provisioned capacity, so nothing changes until provisioned capacity is actually reduced.
    Reporting the gain as "free space" hides that the invoice did not move.
  - Also corrects an assumption in the other direction: **cross-AZ replication traffic for Multi-AZ is
    included in the throughput capacity price**, so treating it as a separate transfer charge overstates
    the cost of Multi-AZ. And 3 IOPS/GB is included, so raising IOPS is not automatically billable.
- Note: [deployment type is decided once](docs/ja/playbooks/02-design/notes/deployment-type-is-decided-once.md).
  **Deployment type cannot be changed after creation** — not even Single-AZ 1 to Single-AZ 2 — and the
  same single choice fixes the scale-out ceiling. Only second-generation Single-AZ supports more than one
  HA pair, so "start on Multi-AZ and add pairs when performance runs short" is not a path that exists;
  it becomes a rebuild and a data migration.
  - Adding HA pairs has consequences the checklist did not cover: the new pair arrives with **matching
    SSD capacity**, so it is a cost decision too; **existing volumes must be moved and clients remounted**
    before anything gets faster; the pairs **cannot be removed**; and **block protocols are supported
    only on file systems with six or fewer pairs**. The documentation does not establish what happens
    to existing LUNs or connections while pair seven is added.
  - Covers file-system-level irreversibility, complementing the volume- and SVM-level table already in
    the pre-production checklist rather than restating it.
- `llms.txt` now carries a **findings section** listing each note with a one-line statement of what it
  establishes. Previously the file described the taxonomy — the twelve modules and the two axes — so an
  agent reading it learned how the repository is organized but not that any findings existed. It also
  states the coverage count, so an agent is not left to infer that an empty module is an oversight.
  - Mermaid node labels containing a colon are now quoted. Nothing was known to be broken; a malformed
    diagram renders as an error box on GitHub and no gate in this repository parses Mermaid, so the
    failure mode is silent and worth closing off rather than trusting.
- Note: [free space does not mean you can still write](docs/ja/playbooks/01-assess/notes/counting-bytes-is-not-counting-files.md).
  A volume counts files, directories **and snapshot copies** as inodes, and once inodes are exhausted
  the volume rejects writes even with capacity left. AWS documents the default as **one inode per
  32 KiB only up to 648 GiB**, then 21,251,126 regardless of size. A later 2026-08-06 observation did
  not reproduce that cap and is recorded below; the documented calculation must not be treated as the
  observed default.
  - The note originally published break-even average file sizes derived from the documented cap — roughly
    **505 KiB on a 10 TiB volume, or 2.5 MiB on a 50 TiB volume**. These were documented arithmetic,
    not measurements, and were later removed after the contrary observation below. Raising the limit is
    bounded at one inode per 4 KiB and 2 billion per volume.
  - The rest of the inventory is organized by **which later decision consumes each measurement**, on the
    principle that an item is only worth collecting if a decision changes based on its value — and that
    the items skipped are the ones that resurface as irreversible settings. Each row links to the note
    that establishes the dependency, so 01-assess now acts as the entry point into the rest of the repo.
  - Also recorded: protocol inventory taken from configuration is wrong in both directions (enabled but
    unused shares, and paths absent from the register), and a performance baseline recorded without the
    region, generation and statistic cannot be compared against after migration.
- Note: [monitoring fails on averages](docs/ja/playbooks/05-operate/notes/monitoring-fails-on-averages.md).
  Which statistic you graph has to be decided before the threshold, because `Average` hides saturation
  for two structural reasons: **odd-numbered file servers are preferred and even-numbered ones are
  standby**, so averaging them roughly halves the reading by design; and utilization metrics emit one
  data point per aggregate, while a FlexVol lives on exactly one aggregate — so the saturated aggregate
  is precisely the one holding the affected volume. The alarm recipe in the AWS documentation uses
  `MAX(StorageCapacityUtilization)` for the same reason.
  - 80% is a recommendation, not the only threshold. **At 90% capacity-pool reads stop being cached on
    SSD, and at 98% tiering stops entirely.** Recovery from 98% requires getting back under 90%, not
    just under 98%.
  - A third failure mode is not fixable by choosing a statistic: **client traffic is prioritized over
    background tasks** (tiering, storage efficiency, backups), so those fall behind at peak without
    alarming. `NetworkThroughputUtilization` counts that background traffic too, which is why high
    network utilization does not imply high client load.
  - Also recorded: all writes land on SSD first regardless of tiering policy and metadata always stays
    there, so an `All`-tiered volume still consumes SSD at roughly 1:10; and if deleting data does not
    free SSD, snapshots are still holding it — which makes retention design part of capacity design.
- Note: [having snapshots is not the same as being able to recover](docs/ja/domains/data-protection/notes/snapshots-are-not-a-recovery-plan.md).
  Snapshot, backup, and SnapMirror cover **different failure domains**, and the mechanism most people
  rely on does not survive the failure they most fear: a snapshot lives inside the same file system,
  which is why restores are fast and also why the snapshot is lost along with the volume or file system.
  - The finding most likely to break a DR design: **read-write is the only volume type that can be
    backed up.** Data-protection, load-sharing-mirror, and FlexCache/SnapMirror destination volumes
    cannot be. So "replicate to another Region with SnapMirror, then back up the replica" does not
    work — the backup has to be taken on the source side.
  - Restores are not unconditional. If a snapshot newer than the restore target is tied to an existing
    backup, **the restore is refused** until the newer side is removed. That is a constraint people
    tend to discover mid-incident, so the note puts it in the drill rather than in a warning box.
  - Recovery time depends on generation: second-generation file systems give read access within minutes
    of starting a restore, while first-generation waits for the whole volume. The same RTO cannot be
    claimed for both.
- Note: [FSx for ONTAP S3 AP is not "S3 you can use as S3"](docs/ja/domains/data-utilization/notes/s3-access-point-constraints.md).
  Access points attached to an FSx for ONTAP volume carry restrictions that bucket access points do
  not: ONTAP 9.17.1 or later, same AWS account and same Region for **creation**. The same-account
  rule does not prohibit cross-account data use; both the access point policy and the caller's
  identity-based policy must allow that request.
  - Enabling S3 access points **lowers the volume-count ceiling** — 500 to 491, and 1,000 to 975 at
    two HA pairs or 903 at twelve. More pairs means a larger reduction, so "add pairs to get more
    volumes" does not hold.
  - Object size limits are kept as a link to the sibling repository rather than restated. They are
    measurements, and a measurement separated from its environment gets misused. The note does carry
    the operationally important part: the whole-object limit is evaluated at
    `CompleteMultipartUpload`, so an oversized upload fails *after* transferring everything, which
    makes client-side validation the only cheap check.
- Note: [throughput is not set by one value](docs/ja/domains/performance/notes/where-throughput-is-determined-and-shared.md).
  The ceiling depends on generation, AZ configuration, and **region** — first-generation file systems
  reach half the documented IOPS and throughput outside four named regions. Raising the throughput
  setting alone does not reach the ceiling either; it requires a matching SSD capacity and IOPS
  configuration.
  - The placement constraint most likely to be designed around wrongly: the Amazon FSx API reports
    exactly one aggregate for a FlexVol, and each HA pair has one aggregate. A file system can scale to
    twelve HA pairs, while that FlexVol's path remains on the HA pair owning its aggregate. Using more
    than one pair in a single namespace requires a FlexGroup.
  - Also recorded that adding HA pairs raises the **minimum** throughput, not just the maximum, so
    it is a cost decision as well as a performance one.
- Note: [ACL preservation is a privilege problem, not a tool problem](docs/ja/playbooks/03-migrate/notes/preserving-acls-during-migration.md).
  SMB migrations lose ACLs for two reasons that have nothing to do with tool capability — the defaults
  do not include them, and an account without the right privilege skips unreadable ACLs silently and
  still exits successfully. `robocopy` defaults to `/COPY:DAT`, which carries no ACLs at all; DataSync
  carries DACLs but not SACLs unless asked. "No errors" is therefore not evidence of preservation, and
  the note gives the sample comparison that is.
- **A version-compatibility gate in the migration decision tree.** When the source is ONTAP,
  SnapMirror is only a candidate if the source and destination version combination appears in the
  compatibility matrix — so the tree now asks that before recommending it, and gives three routes
  when the answer is no: upgrade the source, upgrade through an intermediate version, or switch to a
  method that is not SnapMirror.
  - Recorded explicitly that **"within N versions" is not a usable rule.** Compatibility is defined
    by a matrix, not an arithmetic window, and the matrix absorbs cloud-only releases,
    platform-limited releases, and constraints that only apply once a feature is enabled.
  - Also recorded that the destination version is not a free choice — AWS manages it — and that
    FSx for ONTAP supports volume-level SnapMirror only, so a plan that assumes synchronous
    replication does not hold.
- **An index of published primary sources**, at
  [`docs/ja/case-studies/public-references.md`](docs/ja/case-studies/public-references.md).
  Information about FSx for ONTAP is split across an AWS side and a NetApp side, and reading only one
  hides constraints documented on the other. The page maps where things are rather than summarising
  them, because summaries go stale while the structure lasts.
  - It also carries a weighting table: the same `evidence` discipline applied to external sources.
    A Q&A answer is a field observation, a vendor case study reports what worked and rarely what
    constrained it, and a number without its measurement environment is unusable regardless of how
    official the source is.
  - Individual bloggers are deliberately not listed. A curated list of people cannot be kept current,
    and inclusion or omission reads as a judgement. The page gives search strategies and a single
    test instead: does the article state its ONTAP version, region, and configuration.
- **The two first-touch guides are now available in all eight languages.** `navigation.md` and
  `evidence-policy.md` join the hub READMEs, so a reader arriving in their own language can find
  their way and understand the confidence signals before deciding whether to act.
  - Scope is deliberate: first-touch material only. Anything carrying a number, a limit, or an
    irreversible operation stays at ja + en. A mistranslated navigation label sends someone to the
    wrong page and they notice; a mistranslated design judgment does not announce itself.
  - Every Tier 1 document now declares which version is authoritative. Japanese is authoritative for
    technical accuracy; the other languages say so and invite corrections. These translations are
    machine-assisted and not natively reviewed before publication, and a reader deciding whether to
    act is entitled to know that.
  - `docs/i18n-terms.md`: the never-translate list, fixed renderings for the twelve terms that carry
    a judgment, and the authority wording per language. Without a fixed table the same term drifts
    between files, and drift in a word like "irreversible" changes what a reader believes is allowed.
- **Environment-first entry point** in the navigation guide (ja, en): pick the row matching your
  configuration — migration source, protocol mix, AD dependency, running vs greenfield — and get a
  reading order. The existing entry points branch on "what do you want to know", which assumes the
  reader already knows where their question belongs.
- **"Before adopting into production"** in the evidence policy (ja, en): what to confirm per evidence
  tier, the adoption sequence, and the rule that irreversible settings cannot skip a test
  environment. The tiers said how far a finding could be trusted but never how to act on one.
- First note: [security style determines the permission model](docs/ja/domains/multiprotocol-identity/notes/security-style-and-permission-evaluation.md)
  — why denying ID mapping does not block SMB on NTFS-style volumes, and why a check run as a member
  of the file system administrators group produces a false negative.
- First checklist: [pre-production review](docs/ja/playbooks/04-build/checklists/pre-production-review.md)
  — scoped to two questions only, what cannot be changed later and what hits a limit, with an
  explicit table of irreversible items.
- Authoring rule: every diagram repeats its information in prose or a table. Mermaid does not render
  everywhere, is not reliably reachable by a screen reader, and is not extractable by a crawler.
- `tools/new_note.py` template now carries a "verify in your own environment" section, so the path
  from reading a note to adopting it is part of every note rather than an afterthought.
- Repository scaffold: two-axis content model (`playbooks/` lifecycle × `domains/` topic)
- Evidence-tier discipline (`verified` / `documented` / `field-observation` / `hypothesis`) with
  frontmatter enforcement in `tools/validate_frontmatter.py`
- Validation tooling, standard library only: frontmatter schema, cross-language parity,
  public-output audit, internal link resolution
- Three-tier localization policy with `docs/i18n-manifest.txt` gating promotion to 8 languages
- Root `README` in 8 languages; `docs/ja|en/navigation.md` and `evidence-policy.md`
- Anonymization policy and template for `case-studies/`
- `reference/`: migration-method decision tree, comparison and limits conventions, glossary
- `llms.txt` and `AGENTS.md` for AI agent and crawler consumption
- CI: docs quality gate, markdown lint, PR title check, gitleaks secret scan

- **`AGENTS.md` documented a `--verify-parity` flag that was never implemented.** The check it
  described does exist and always has — `check_language_links()` in `sync_lang_switcher.py` runs
  unconditionally and reports the offending file and line rather than a set difference — so the
  correction is to describe the mechanism instead of the flag. The original spec item lived on in the
  documentation after the implementation solved it differently, which left an agent reading
  `AGENTS.md` to conclude the gate was missing.
- **The English coverage policy is now stated rather than implied.** English is complete through
  Tier 2 (hubs, guides, all twelve module READMEs) and opt-in below it, with two conditions for
  translating a note: it answers a Tier 2 question an English reader will reach, and its content has
  settled. The stopping point is deliberate — Tier 3 carries the numbers, thresholds, and
  irreversible operations, where a mistranslation does not announce itself.
- **`llms.txt` claimed three decision trees where one exists.** It listed flowcharts for protection
  scheme and protocol selection alongside the migration method tree. Corrected to describe the one
  that is actually written, rather than leaving a promise for a reader or a crawler to follow.
- **Two questions in the 02-design module README were answered by sections that address something
  else.** "How to divide file systems and SVMs" pointed at what happens when an HA pair is added, and
  "how to size capacity and throughput" pointed at the ceiling of a single HA pair. Both questions are
  now stated as what those sections do answer, and the original two are listed as `_未追加_` — the
  first use in a module README of a marker the hubs have documented in all eight languages.
- **A heading and its five referrers said "how to present trade-offs".** The section is about weighing
  options for one's own decision, not explaining them to someone else, so it is now
  「トレードオフの見比べかた」 / "How to weigh trade-offs".
- **Every number was removed from the coverage statement.** The note and checklist counts had been
  rewritten twice in a single session, and the "some answers are still unwritten" qualifier became an
  understatement the moment the last question was answered. The statement now carries only the module
  completeness fact — which cannot rot, because the twelve modules are a fixed set and all are filled —
  and points readers at the `_未追加_` marker in each module README, so **coverage is reported next to the
  gap instead of in a summary that has to be maintained.**
  - The enumerated note list in the six first-touch hubs was replaced with a pointer to the module
    navigation for the same reason: adding a note meant editing nine files. Those titles were deliberately
    untranslated Japanese anyway, so a pointer carries the same information at a third of the edit surface.
    The `ja` and `en` hubs keep the full list with per-note descriptions, since both are fully maintained.
- **Coverage is now stated at module level only.** With all twelve modules filled, the eight hub READMEs
  and `llms.txt` say "all 12 modules have content (11 `notes/`, 1 `checklists/`)" and then note that
  answers are still missing at the question level — **without giving a number for it.** A count of
  answered questions would live in nine files across eight languages and would need editing on every
  note added, which is how the previous claim went stale. The module count is stable now that it is
  complete; the question-level gap is signposted in each module README instead, next to the gap itself.
- **Localized content moved under `docs/<lang>/`.** A document's language is now its directory
  rather than a filename suffix; `README.<lang>.md` no longer exists anywhere. The root `README.md`
  stays as the Japanese hub, so `docs/ja/README.md` deliberately does not exist. Because every
  language now sits at the same depth, a translation is a copy plus text replacement — relative
  links are identical across languages.
  - `playbooks/`, `domains/`, `case-studies/` → `docs/ja/…`, with English module READMEs at `docs/en/…`
  - `reference/` → `docs/ja/reference/` (bilingual single files, not split per language yet)
  - Diagram and image assets → `docs/_assets/{diagrams,images}`
- Language switchers are generated from what exists on disk by `tools/sync_lang_switcher.py`
  instead of being hand-maintained, so a missing translation is an absent link rather than a
  broken one. Enforced by `make switcher-check`.
- `tools/check_links.py` now also checks `llms.txt`, which was silently exempt because it is not
  a `.md` file — the one entry point crawlers read first.
- `tools/new_note.py` accepts both `domains/performance` and `docs/ja/domains/performance`.

### Corrected

- **The container-datastore decision tree no longer says the container route is unconfirmed on real hardware.**
  It said the measurements covered only the EC2 rehost route. A sibling repository has since checked
  ECS on EC2 + NFS (2026-11-10), EKS on EC2 + Trident NFS and iSCSI (2026-10-29), and Fargate + S3 Access
  Points on ECS and EKS (2026-11-10), each as one small-scale observation in ap-northeast-1. The tree
  keeps `evidence: documented` for its branch conditions and cites those checks as the sibling's.
  - **New section: persistent storage for pods isolated with Nitro Sandbox.** A Trident NFS PV failed
    in an isolated pod while an EBS PV worked (one observation, EKS Auto Mode). Trident iSCSI and
    NVMe/TCP were not tested. The documentation page does not mention third-party CSI drivers; the
    clarification and the NFS / block support were filed as public issues, which are not acceptance
    by AWS.

- **`StorageEfficiencyEnabled` is not "lost by a restore" — it is a CLI default.** The backup-copy note and
  the limits reference both stated the attribute was not carried over, on the evidence that a restored
  volume read `true` while its source read `false`. Running the same restore through the console showed the
  field **pre-selected to the source value**, and it restored as `false`. The `true` came from omitting the
  field in the CLI `--ontap-configuration`; it is the API default when the field is absent, not restore
  behaviour. Both documents now say so. **This is the second claim in this work that a single observation on
  a single interface got wrong** — the first being the transient `DP` volume type — and both were caught the
  same way: by performing the operation a second way rather than by re-reading the first result.
- **`SecurityStyle` reads empty on a restored volume through both interfaces.** Previously recorded as a
  single unreproduced observation. It now reproduces across the CLI and the console, so the caveat narrows
  rather than disappears: both runs used the same UNIX-style source volume, and other security styles were
  not tested.
- **"Backups cannot protect against a Region-level failure" was true and is now false.** Three documents
  stated it as a constraint — `docs/ja/reference/comparison/data-protection-methods.md` and the JA and EN
  copies of `snapshots-are-not-a-recovery-plan.md` — in the comparison tables, the misconception tables,
  the decision flows, and the how-to-choose steps. Backups can be copied to another Region and account as
  of August 2026, so the conclusion drawn from the constraint no longer follows. **The underlying sentence
  was never wrong and still is not**: a restore target is confined to the Region where the backup is
  stored. What changed is which Regions a backup can be stored in, so all four places now separate "where
  a backup can live" from "where it can be restored to", and say that creating the destination file system
  lands on RTO. A reader who designed against the earlier text and concluded that SnapMirror was the only
  cross-Region option was reading a claim that held when it was written. **This is the failure mode the
  evidence tiers do not catch**: `documented` was the correct tier, the source was cited correctly, and the
  citation went stale underneath it without the document history recording a change.
- **A failed volume deletion *can* be diagnosed from the AWS API.** An earlier entry in this release claimed
  it could not, and that only the ONTAP job message carried the reason. That was wrong, and it was the same
  class of mistake as the incident it was describing: concluding without reading what was already available.
  `DescribeVolumes` returns `LifecycleTransitionReason`, which in this case read
  `Cannot delete the volume because it contains unexpired log files.` — **more precise than ONTAP**, which
  enumerates five possible conditions. Only `Lifecycle` and `AdministrativeActions` had been read.
  - What survives: the `delete-volume` **response** carries no reason and `AdministrativeActions` stays
    `null`, so a follow-up `DescribeVolumes` is required. The transition from `DELETING` back to `CREATED`
    as the failure signal is documented behaviour.
  - Also recorded: the AWS troubleshooting page for failed SVM and volume deletions does **not** list
    SnapLock audit log volumes among the causes, so that page alone does not lead to this diagnosis. The
    feature request raised on the false premise was retracted with AWS Support and replaced by a
    documentation request for that page.

- **Five escape routes were tried and all five were closed.** Deleting the SnapLock audit log volume
  before its retention expires failed from both the AWS API and ONTAP REST, clearing the SVM-side audit
  log designation succeeded without making the volume deletable, the volume-side `is_audit_log` field is
  read-only, taking the volume offline did not help, and privileged delete of the WORM log files had
  already been permanently disabled. The section stops hedging on that basis: the volume and its file
  system are fixed in place until 2027-02.

- **The inode arithmetic in the assess note was measured and did not reproduce.** The note published a
  break-even average file size table derived from the documented statement that volumes of 648 GiB or
  more all default to 21,251,126 inodes. Reading `FilesCapacity` on a live file system showed inode
  capacity **scaling linearly with volume size instead**: 100 GiB → 3,112,959, 1 TiB → 31,876,709,
  2 TiB → 63,753,417, and a FlexGroup at the same ratio. The 2 TiB to 1 TiB ratio is **exactly 2.0**, and
  both are above 648 GiB, so the cap did not apply in this environment.
  - All four values match `size × 0.95 ÷ 32 KiB` to within 1–24 inodes, consistent with the documented
    default ratio being applied to post-reserve capacity at every size rather than capping.
  - The published table implied ~505 KiB at 10 TiB and ~2.5 MiB at 50 TiB as the point where inodes run
    out first. **Those figures are removed**, since a linear default puts the break-even near 32 KiB at
    any size — a materially different design conclusion.
  - The note's thesis is unaffected and is now stated as the actionable form: inodes are finite and
    exhausting them stops writes with capacity to spare, so **read `FilesCapacity` rather than assuming a
    number.** Both the documented and the measured value are recorded side by side in
    [limits](docs/ja/reference/limits/), which is what that page's own recording rule requires.
  - This is the repository's own argument landing on itself: the arithmetic was correct, its premise was
    documented, and it still did not survive a measurement.

- **All eight hub READMEs claimed `notes/` was not yet populated.** That stopped being true once the
  first notes landed, and it was the most misleading sentence in the repository: it sat on the landing
  page and told first-time readers there was nothing to read. The statement is now a count — 8 of 12
  modules have content — and it names the four modules that are still question-definition only, so the
  claim degrades into being merely out of date rather than actively wrong.
  - Each hub now carries an **"available today" list**, so a reader reaches the material without first
    having to learn the two-axis navigation. In the six first-touch languages the note titles are
    deliberately **left in Japanese**: a title here states a finding, and findings stay out of
    machine-assisted translation. The heading and lead-in are localized, because those are navigation.
  - Reverse links added where a document already pointed at the topic: the pre-production checklist now
    links to the restore drill and the monitoring note, the migration decision tree links to the
    inventory note, and the ACL note links back to the inventory item covering ACL readability.
- **The pre-production checklist cited an AWS Prescriptive Guidance URL that returns 404.** The page
  appears to have been moved or retired since it was indexed. The affected claim — tier latency
  levels — is now sourced to the AWS Storage Blog sizing article, which states it directly. Re-sourcing
  also surfaced a more actionable fact that has been added: tiering behaviour changes by utilization
  band, and stops entirely at 98% SSD, not merely degrading past the 80% recommendation.
- `tools/check_links.py --external` reported false failures for hosts that redirect a `HEAD` to a
  landing or sign-in page returning 404 while `GET` answers 200. A failure is now confirmed with
  `GET` before being reported. Reporting working links as broken trains people to ignore the check.
