# ARP/AI detection mail via EMS — rebuild the test environment from two templates and two scripts

An Amazon FSx for NetApp ONTAP (FSx for ONTAP) test environment that mails one EMS event,
`callhome.arw.activity.seen`, when Autonomous Ransomware Protection (ARP/AI) detects possible
ransomware activity. CloudFormation creates the AWS resources; a script on the mail host sets up the
ONTAP side (mail server, destination, filter, notification, ARP) through the ONTAP REST API and runs
the tests.

It is the environment behind two notes in this repository (FSx for ONTAP Adoption Playbook), both in
Japanese:

| Note | What it covers |
|---|---|
| [EMS 通知は優先サブネットの外へ直接は出ない](../../docs/ja/domains/observability/notes/ems-notifications-stay-in-the-preferred-subnet.md) (日本語) | Where mail, syslog and webhook notifications can reach, relay and proxy designs, Multi-AZ, TLS, SMTP AUTH, host names, no retry |
| [ARP/AI の検知は callhome.arw.activity.seen で通知する](../../docs/ja/domains/data-protection/notes/arp-detection-is-notified-by-callhome-arw-activity-seen.md) (日本語) | Which EMS event signals a detection, auxiliary events that are off by default, how to trigger a detection on dummy data |

**For test accounts only.** It uses dummy data, creates no mail server that relays to the internet,
and must not be pointed at a production file system or at existing notification settings: `event
config` is cluster-wide, and the original `mail_server=localhost` could not be restored on the test
file systems (see [Constraints found on the test file systems](#constraints-found-on-the-test-file-systems)).

## What gets created

| Part | What | How |
|---|---|---|
| FSx for ONTAP | A file system of the chosen deployment type (`SINGLE_AZ_1` by default; see [Choosing the generation](#choosing-the-generation)), one SVM, three test volumes (4 GiB each, UNIX) | `template.yaml` (`AWS::FSx::FileSystem`, `StorageVirtualMachine`, `Volume`). Automatic backups are off (0 days) |
| fsxadmin password | Generated in AWS Secrets Manager | `template.yaml`. Only the mail host's role can read it |
| Mail host | Amazon EC2 with Postfix (25 plain, 587 TLS required, 2525 and 2526 for the SMTP AUTH tests), a local Maildir, Dovecot IMAP on 127.0.0.1 only | `template.yaml` UserData |
| Relay host (optional) | Amazon EC2 with Postfix that accepts plain SMTP from ONTAP and forwards to the mail host's 587 with TLS required | `EnableTlsRelayHost=true` |
| Webhook probe (optional) | An AWS Lambda function URL that logs what it receives. The mail host also runs Squid (package defaults, port 3128) and, during the webhook phases, an HTTP receiver on 8080 | `EnableWebhookProbe=true` for the function URL; Squid is always installed by UserData. On the test file system Squid was installed by hand with the same package defaults; the UserData line was added afterwards and has not had its own run. Squid's defaults allow only RFC 1918 clients, so on `MULTI_AZ_1` (whose management IP comes from `EndpointIpAddressRange`) add that range to its `localnet` ACL |
| Security group | Self-referencing only; nothing is reachable from outside | `template.yaml` |
| Isolated VPC (optional) | Four subnets (two for the file system, one for hosts, one for the NAT gateway), a NAT gateway and one private route table | `network-template.yaml` (`./run.sh net-deploy` / `net-destroy`) |
| ONTAP notification settings | SMTP server, mail destination, exact-match filter, notification | `scripts/arp_ems_verify.py setup` |
| Tests | P1 (route and exclusion with `event generate`), P2 (a real ARP/AI detection), plus the checks listed under [Steps](#steps) | `scripts/arp_ems_verify.py <phase>` |

The two mail paths the scripts test:

| Path | Hops |
|---|---|
| Direct | ONTAP management LIF → SMTP 25, plain → mail host Postfix → Maildir → IMAP on 127.0.0.1 |
| Through a relay | ONTAP management LIF → SMTP 25, plain → relay host Postfix → SMTP 587, TLS required → mail host Postfix → Maildir |

**Put the mail host, the relay and the proxy in the file system's preferred subnet.** Notifications
did not reach any other subnet (see the constraints below), which is why `HOST_SUBNET_ID` is left
empty by default.

## Prerequisites

| Item | What is needed |
|---|---|
| Account and Region | A test account. Only `ap-northeast-1` was tested |
| Subnet | One private subnet that can reach the OS package repositories (dnf), or the isolated VPC from `network-template.yaml` |
| Operator machine | AWS CLI v2, Python 3, and permission to create the stacks and use AWS Systems Manager Run Command. The scripts run on the mail host through Run Command |
| Cost | The file system (1024 GiB SSD, 128 MBps) and one or two EC2 instances, billed by the hour, plus a NAT gateway with the isolated VPC. One full run takes about two and a half hours |

## Steps

```bash
# Optional: an isolated VPC in an unused /16. Use its VpcId and FsSubnetAId outputs below.
VPC_CIDR=<unused /16> ./run.sh net-deploy
export STACK=arp-ems-mail-demo VPC_ID=<vpc-id> SUBNET_ID=<subnet-id> ENABLE_TLS_RELAY=true
# Multi-AZ: also DEPLOYMENT_TYPE=MULTI_AZ_1 STANDBY_SUBNET_ID=<subnet-id> ROUTE_TABLE_IDS=<rtb-id>
# Other generations: DEPLOYMENT_TYPE=SINGLE_AZ_2 THROUGHPUT_PER_HA=1536 [HA_PAIRS=2] (see below)
./run.sh deploy                     # CloudFormation, about 18 minutes
./run.sh ready                      # waits until the mail host is ready
./run.sh phase setup                # ONTAP notification settings
./run.sh phase p1                   # exact-match filter, about 12 minutes
./run.sh phase p2-prepare           # enable ARP and mount the volumes
./run.sh phase p2-run               # create and encrypt dummy data
./run.sh phase p2-observe <ISO-UTC> # observe until 45 minutes after the last encryption start (20-minute slices)
./run.sh phase p2-collect           # EMS log, notification history, mailbox
./run.sh phase check-tls-relay      # optional: the path through the TLS relay
./run.sh phase check-imap           # read the mailbox over IMAP
./run.sh pack                       # copy the evidence to ./evidence/<stack>/
./run.sh destroy                    # delete the stack and check for leftovers
./run.sh net-destroy                # optional: delete the isolated VPC
```

`run_all.sh` runs the same sequence from deploy to destroy. Further phases of
`scripts/arp_ems_verify.py` reproduce the remaining checks in the notes: `check-dns`,
`check-dns-config`, `auth-tests`, `dns-tests`, `unreachable`, `syslog-stall`, `syslog-capture`, `restore-attempt`,
`webhook-tests` and `webhook-proxy`. The `unreachable` phase needs `HOST_SUBNET_ID` set to a subnet
other than the file system's, and the webhook phases need `ENABLE_WEBHOOK=true`.

`syslog-capture` repeats `syslog-stall` while capturing packets on both sides: `tcpdump` on the receiver (`syslog_tls_udp.pcap`) and `debug network tcpdump` on the file system (`syslog_stall_ontap.trc`, written to the first test volume and copied back over NFS). `./run.sh pack` brings both files back with the other evidence. `tcpdump-probe` only checks that the diagnostic-privilege commands work.

### Phases for Multi-AZ reach

These reproduce the [Multi-AZ section of the reach note](../../docs/ja/domains/observability/notes/ems-notifications-stay-in-the-preferred-subnet.md#multi-az-でノードごとに到達した範囲) (日本語).
Deploy with `DEPLOYMENT_TYPE=MULTI_AZ_1 ENABLE_STANDBY_HOST=true` to get a second host (`StandbyHost`)
with the same receivers in the standby subnet. Add `ENABLE_WEBHOOK=true` for the internet webhook checks.

| Phase | What it checks |
|---|---|
| `maz-check <minutes>` | About once a minute: which node holds the management LIF, `mail_server` validation to each host, `event notification destination check -node` from each node to each host, and the internet webhook through the proxy on each host |
| `maz-dual <minutes>` | One probe event every 45 s to destinations on both hosts; switches `mail_server` and `proxy_url` when the management LIF moves |
| `gen-node` | One probe per node with `event generate -node`, to a UDP syslog destination on each host |
| `mail-node <MAIL_HOST_IP\|STANDBY_IP>` / `wh-node <...>` | The same per-node probe by mail, or by internet webhook through the proxy on the named host |
| `dest-check` | `event notification destination check` from each node to an HTTP destination on each host |
| `ems-cleanup` | Deletes leftover notifications, destinations and test filters, and reads them back |

Run the receiver on the standby host at the same time with `./run.sh phase-standby sink <seconds>`.
Trigger a failover by changing the throughput capacity (`aws fsx update-file-system ... ThroughputCapacity=<new value>`);
on the measured run the management LIF moved about 2 minutes after the request and came back about 12 minutes later.

### Phases for the EMS access methods

These reproduce the [EMS routes and use cases note](../../docs/ja/domains/observability/notes/ems-event-routes-by-use-case.md) (日本語).

| Phase | What it checks |
|---|---|
| `ems-rest-native` | Creates a filter and a syslog destination through the documented REST API (`/api/support/ems/filters`, `/destinations`) and sends one event through them |
| `ems-catalog` | Counts the EMS catalog by use case (capacity, replication, authentication, protocols, protection, hardware) and reads the three built-in filters |
| `ems-names <name...>` / `ems-find <pattern...>` | Whether event names exist in the catalog, and which names match a pattern |
| `gen-deliver <name...>` | Generates each event with placeholder arguments and checks the EMS log and a UDP syslog receiver |
| `ems-snmp` | Tries to add an SNMP traphost and an `snmp` destination (both were refused for fsxadmin) |
| `ems-hostname` | A syslog destination given as the EC2 private DNS name instead of an IP address |
| `role-cmds <word...>` | The fsxadmin role's command directories that contain the given words |
| `ro-role <secret>` | Tries to create a read-only ONTAP role three ways (REST, CLI passthrough, SSH); all three were refused for fsxadmin |
| `lif-watch <minutes>` | Logs the node that holds the management LIF, to time a failover |
| `gen-events <count> <seconds>` | Generates placeholder events at an interval, for the poller tests |
| `real-capacity` | Fills volumes `capa` (autosize on), `capb` (autosize off) and `capc` (tree quota) to raise capacity and quota events; create the three volumes first |
| `nearly-full` | Fills `capb` slowly, to see `monitor.volume.nearlyFull` before `monitor.volume.full` |
| `attack-snapshot-delete <volume> <yes\|no>` | Tries to delete the attack snapshot over REST, with or without `clear-suspect` first |

CloudWatch Logs syslog ingestion runs from the operator machine:

```bash
export AWS_SYSLOG_CLI=<aws CLI that has `logs put-syslog-configuration`>
./run.sh cwl-up                 # log group, VPC endpoint in SUBNET_ID, resource policy, syslog configuration
./run.sh phase ems-cwl-syslog   # one event per destination form (IP or DNS name; UDP, TCP 1514, TLS 6514)
./run.sh cwl-query              # what reached the log group in the last hour
./run.sh cwl-down               # delete what cwl-up created
```

`AWS_SYSLOG_CLI` exists because the syslog configuration API is newer than some AWS CLI installs. On the
measured run the Homebrew AWS CLI v2 2.38.3 lacked it, and a `pip`-installed AWS CLI 1.46.3 (botocore 1.43.62)
had it.

`evidence/` is ignored by git. It holds the stack outputs and test output of your own run.

### Choosing the generation

`DEPLOYMENT_TYPE` takes `SINGLE_AZ_1`, `MULTI_AZ_1`, `SINGLE_AZ_2`, `MULTI_AZ_2`, `SINGLE_AZ_3` and `MULTI_AZ_3`.
`THROUGHPUT_PER_HA` sets `ThroughputCapacityPerHAPair` and `HA_PAIRS` sets `HAPairs` (more than 1 only for
`SINGLE_AZ_2` and `SINGLE_AZ_3`). The template's `Rules` reject a throughput value that does not belong to the
chosen type before any resource is created; the values are those listed for `ThroughputCapacityPerHAPair` in the
[CloudFormation reference](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-properties-fsx-filesystem-ontapconfiguration.html).

| Generation | Measured here | Notes |
|---|---|---|
| First (`_1`) | Yes, Single-AZ and Multi-AZ | All results in the notes |
| Second (`_2`) | No | The template accepts it; no stack has been created with it. Storage capacity and costs are higher than the first generation |
| Third (`_3`) | No | Same as the second generation |

Four invalid combinations (`SINGLE_AZ_2` at 128 MBps, `SINGLE_AZ_1` with 2 HA pairs, `MULTI_AZ_3` at 1024 MBps,
`SINGLE_AZ_1` at 384 MBps) were rejected by the `Rules` with no resource created (`create-stack`, 2026-12-29). A change set
created with the same values reached `CREATE_COMPLETE`, so check the values with `create-stack`, not with a change set.

## ONTAP settings the script applies

What ran on the test file systems is the ONTAP REST CLI passthrough (`/api/private/cli/...`) as
fsxadmin. The SSH CLI column is based on NetApp's public command reference and was not run here.

| # | REST CLI passthrough (run) | SSH CLI (from the public reference, not run) |
|---|---|---|
| 1 | `PATCH event/config` `mail_server=<IP>:25`, `mail_from` | `event config modify -mail-server <IP>:25 -mail-from <sender>` |
| 2 | `POST event/notification/destination` `name`, `email` | `event notification destination create -name <dest> -email <recipient>` |
| 3 | `POST event/filter` `filter_name` | `event filter create -filter-name <filter>` |
| 4 | `POST event/filter/rule/add` `type=include`, `message_name=callhome.arw.activity.seen` | `event filter rule add -filter-name <filter> -type include -message-name callhome.arw.activity.seen` |
| 5 | `GET event/filter`, `POST event/filter/test` | `event filter show -filter-name <filter>`, `event filter test -filter-name <filter>` |
| 6 | `POST event/notification` `filter_name`, `destinations` | `event notification create -filter-name <filter> -destinations <dest>` |

## Constraints found on the test file systems

ONTAP 9.19.1P4D1 and 9.19.1P4D3, first generation, `ap-northeast-1`, 2026-12-01 to 2026-12-14 (UTC).
Each item was observed once unless a count is given.

| Item | What happened |
|---|---|
| Where the receiver can be | Only in the file system's preferred subnet. The cluster's management vserver has no routes and fsxadmin cannot add one (`network route create` returns HTTP 403). No TCP SYN reached a receiver in another subnet. Reach anything further away through a relay or proxy in that subnet |
| TLS | ONTAP uses neither STARTTLS nor implicit TLS, even when the server advertises STARTTLS. Port 465 fails validation with `Timeout was reached` |
| SMTP AUTH | Succeeds only against a server that accepts AUTH PLAIN without TLS. A server that allows AUTH only after STARTTLS rejects the mail with `554` |
| Host names | `mail_server` must be an IP address (a syslog destination accepted the publicly resolvable DNS name of a VPC endpoint). A host name returns `Could not resolve hostname`; creating cluster DNS or a hosts entry as fsxadmin returns HTTP 403, and the data SVM's DNS is not used by EMS |
| Multi-AZ failover | While the management LIF ran on the standby node, notifications were not delivered to the preferred-subnet receiver and were not resent after failback; a receiver in the standby subnet got them (2026-12-29). Only the node holding the management LIF delivered over TCP, and only to its own subnet. `mail_server` and `proxy_url` are cluster-wide and must be switched; right after the move the change failed with `ring "Management" is offline` for about a minute. On Single-AZ, delivery continued during failover |
| Receiver down | ONTAP neither kept nor resent the mail within 10 minutes. Nothing was recorded in the notification history and no EMS event marked the failure |
| Webhook receiver returns HTTP 500 | No retry within 10 minutes |
| Validation on change | Changing `mail_server` makes ONTAP connect to the new server; if that fails, the setting is not changed |
| Right after a change | An event sent immediately after the change went to the previous server. The script waits 15 seconds |
| Identical synthetic events | A second `event generate` with the same arguments was not logged. The script puts a timestamp in the arguments |
| Restoring `localhost` | Fails with `Timeout was reached` (every run). `mail_server` can be cleared with `-` |
| Auxiliary ARP events | `arw.new.file.extn.seen` and `arw.snapshot.created` are off by default. This environment leaves them off |
| Syslog over TLS | While a TLS syslog destination held its connection without answering, the other syslog destinations stopped too (observed three times). Mail continued |

## Triggering a detection on its own

`scripts/arp_detection_test.py` is the part of P2 that triggers a detection: it creates dummy text
files and encrypts them with `openssl` into a new extension. It works on any test volume with ARP
enabled, without the mail setup.

```bash
# On a client with the test volume mounted over NFS. Give it an empty directory.
python3 arp_detection_test.py /mnt/arp-test/run1 --yes
# Default: 3,000 files of 4 KiB in 30 directories, then after 120 s encrypt each into .arpx7 and delete the original
```

Without `--yes`, or when the directory is not empty, it exits without doing anything. On the test
file systems, detection (`callhome.arw.activity.seen`) followed 8 to 18 minutes after the encryption
started; allow at least 40 minutes before concluding there was none. This standalone script was run
locally to check file creation and encryption only; the same steps ran on FSx for ONTAP as part of P2.

## Teardown

`./run.sh destroy` deletes the stack, force-deletes the fsxadmin secret, and counts what is left
with the `Purpose=arp-ems-mail-test` tag (file systems, FSx for ONTAP backups, EC2 instances, security groups).
Automatic backups are 0 days, so no final backup is created. `./run.sh net-destroy` deletes the
isolated VPC.
