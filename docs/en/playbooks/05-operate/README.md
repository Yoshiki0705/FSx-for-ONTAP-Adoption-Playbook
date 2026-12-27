# Playbook 05 — Operate

---

Covers monitoring, capacity management, incident response, and change management. You need both confirmation that things work and a plan for when they break.

---

## Read first

**This turns what you already have in hand into the next single page to read.** The table below it is
the table of contents; this is the entry point.

| What you have | Read first | What it settles |
|---|---|---|
| **An alert fired, or a number looks wrong** | [Monitoring fails on averages](notes/monitoring-fails-on-averages.md) | **why the statistic is chosen before the threshold.** A standby node drags the average down |
| **Authentication fails, or SMB stopped serving** | [fsxadmin gets locked](../../../ja/playbooks/05-operate/notes/admin-account-lockout-and-recovery.md) (日本語) / [Some SVMs cannot serve SMB](../../domains/multiprotocol-identity/notes/smb-service-lost-on-cifs-server-delete.md) | **two causes behind one symptom.** The REST response cannot tell them apart |
| **No monitoring in place yet** | [Observability route decision tree](../../../ja/reference/decision-trees/observability-route.md) (日本語) | **there is more than one route, and conditions narrow it first** - including what the route adds to the management path |

---

## Questions this module answers

| # | Question | Notes |
|---|---|---|
| 1 | What to monitor and where to set thresholds | [Monitoring fails on averages](notes/monitoring-fails-on-averages.md) |
| 2 | How to detect impending capacity exhaustion | [The SSD utilization bands and what changes at each](notes/monitoring-fails-on-averages.md#the-ssd-utilisation-bands-and-what-changes-at-each-point) |
| 3 | How to triage performance degradation | [Triage order](notes/monitoring-fails-on-averages.md#order-for-isolating-a-performance-regression) |
| 4 | How to handle ONTAP version updates | [Maintenance proceeds if no window occurs within 14 days after a patch release](../../../ja/playbooks/05-operate/notes/maintenance-cannot-be-deferred.md) (日本語) / One option for recording how the commands and REST APIs available to an administrator changed after an update: [ONTAP catalog snapshot Lambda](https://github.com/Yoshiki0705/FSx-for-ONTAP-Cyber-Resilience-Patterns/blob/main/solutions/ontap-catalog-snapshot/README.md) (日本語) |
| 5 | How to define first-response actions during an incident | [First response during an incident](../../../ja/playbooks/05-operate/notes/maintenance-cannot-be-deferred.md#インシデント時の初動) (日本語) |
| 6 | What to suspect when the admin account can no longer authenticate | [fsxadmin gets locked, and REST cannot tell you why](../../../ja/playbooks/05-operate/notes/admin-account-lockout-and-recovery.md) (日本語) |
| 7 | What to look at when a running SVM stops serving SMB | [An SVM that cannot serve SMB](../../domains/multiprotocol-identity/notes/smb-service-lost-on-cifs-server-delete.md) |
| 8 | What happens to availability when auditing runs continuously | [Destination exhaustion stops access](../../domains/security-governance/notes/audit-log-space-and-client-access.md) |
| 9 | How to run an inventory of local users | [No last-logon attribute exists; the inventory has to come from audit logs](../../domains/multiprotocol-identity/notes/local-user-inventory-without-last-logon.md) |
| 10 | Which route to monitor through | [Monitoring route decision tree](../../../ja/reference/decision-trees/observability-route.md) (日本語) / [Route selection checklist](../../../ja/domains/observability/checklists/route-selection.md) (日本語) |
| 11 | What operational risk monitoring itself introduces | [The number of monitored targets sets the blast radius of a lockout](../../../ja/domains/observability/notes/harvest-has-no-remote-write.md#ロック時の影響範囲を決める収集対象数) (日本語) |
| 12 | What NFS and SMB clients see during a failover | [During a failover, NetApp's 2023 deck says NFS I/O stalls and SMB drops the connection, while AWS says both are transparent](../../../ja/domains/client-access/notes/failover-looks-different-to-nfs-and-smb-clients.md) (日本語) |
| 13 | How to limit capacity and file count per qtree, and whether you can be notified through EMS (ONTAP's Event Management System) when a limit is crossed | [Quota rules and activation set a per-qtree limit; the FSx for ONTAP event catalog lists EMS messages for soft-limit crossings, but delivery was not tested](../../../ja/playbooks/05-operate/notes/qtree-quota-setup-and-ems-soft-limit-events.md) (日本語) |

---

## Structure

| Directory | Contents |
|---|---|
| [`notes/`](notes/) | Smallest unit of knowledge. One file = one concern. Frontmatter carries the `evidence` tier |

---

## How to read this

Always check the `evidence` field in each note's frontmatter.

| Tier | Meaning |
|---|---|
| `verified` | Reproduced by the author in the stated environment. `verified_on` gives the date |
| `documented` | Stated in vendor / AWS documentation. `source` gives the reference |
| `field-observation` | Observed once in the field, not reproduced. Do not generalize |
| `hypothesis` | Reasoned expectation, untested |

See the [Evidence Policy](../../evidence-policy.md) for the full criteria.

---

## Related

- [Browse by topic](../../navigation.md#topic-axis--domains)
- [Migration Method Decision Tree](../../../ja/reference/decision-trees/migration-method.md)
- [Navigation Guide](../../navigation.md)
- [Glossary](../../../ja/reference/glossary/)

---

<!-- lang-switcher:start -->
🌐 [日本語](../../../ja/playbooks/05-operate/README.md) | [English](README.md) | [🏠 Repository home](../../README.md)
<!-- lang-switcher:end -->
