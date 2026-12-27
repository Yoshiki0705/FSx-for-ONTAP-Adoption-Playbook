---
title: Moving from a DFS namespace to direct share paths on FSx for ONTAP — an alias, Group Policy and DFS removal, measured in order
lifecycle: [migrate, operate]
domains: [client-access]
evidence: verified
verified_on: 2026-12-20
region: ap-northeast-1
ontap_version: 9.19.1P4D3
lang: en
---
# How do you stop using a DFS namespace and use direct share paths on FSx for ONTAP?

Create an alias, rewrite the Group Policy targets, confirm that DFS is no longer used, then delete DFS.

## What you will learn

- Six steps for moving an Amazon FSx for NetApp ONTAP share from behind a DFS namespace to an alias path on the SVM, and for deleting DFS, with what was measured at each step
- When a Windows client switches after a Group Policy target is rewritten (drive mappings and logon scripts differ)
- That the iPhone Files app opened the alias path before and after DFS was removed

## What this note does not answer

- A DFS folder with several targets, and DFS Replication (neither exists in the test environment)
- An iPhone that connects to the alias with Kerberos (the iPhone connected with NTLMv2), and an iPad
- Performance and cost

## Prerequisite level

intermediate

## Body

<a id="how-do-you-stop-using-a-dfs-namespace-and-use-direct-share-paths-on-fsx-for-ontap"></a>
[🏠 Repository home](../../../README.md) | [Domain — Client Access](../README.md)

---

### Conclusion

**What moves is the name users connect to, not the data.** In a DFS namespace, the namespace server holds the table that maps a path to a share; the FSx for ONTAP volume has no DFS setting. Moving a volume changes nothing while clients still point at the DFS path. Rewrite the connection targets to an alias of the SVM and then delete DFS.

| Step | Action | Reversible? | Result in the test environment |
|---|---|---|---|
| 1 | Check the current state (namespace layout, every place that writes a DFS path) | Read only | A step for your own environment. Skipped here, because the namespace was built for the test |
| 2 | Create an alias for the SVM (NetBIOS alias, DNS CNAME, SPN) | Delete to revert (deletion not tested) | Created. The CNAME took about 3–4 minutes to reach both domain controllers |
| 3 | Rewrite the Group Policy targets to the alias path | Rewrite back (rewriting back not tested) | The drive mapping switched in the live session; the logon-script drive switched at re-logon |
| 4 | Confirm clients use the alias and that DFS is no longer used | Read only | Windows showed a Kerberos ticket for the alias. The iPhone opened a document through the alias. Checking that DFS is no longer used is shown as a method only and was not run in the test environment |
| 5 | Delete the DFS folder | Recreate to revert (the data is untouched) | After deletion, documents were visible through the alias and through the SVM's direct path |
| 6 | Delete the DFS root | Recreate to revert | After deletion, the iPhone showed the documents and opened one in Word. Recreating took about 1 second per object |

> **Tier**: `verified` — 2026-12-18 and 12-20, ap-northeast-1, FSx for ONTAP first generation Single-AZ, AWS Managed Microsoft AD (a domain name ending in `.local`), one Windows client and one iPhone (iOS 27.2.1).
> **Each observation was made once.** These are not results from repeated runs.

---

### Test configuration

| Item | Detail |
|---|---|
| Namespace | A domain-based DFS namespace on one Windows Server namespace server. The folder `ontap` targets a folder inside the SVM share `nippo` |
| FSx for ONTAP | One SVM added to an existing file system. The SMB server is joined to Active Directory. ONTAP 9.19.1P4D3 (recorded for the environment up to 12-17; 12-18 and 12-20 used the same file system and were not rechecked) |
| User group | A test domain user and one group granted Modify on the share's folder |
| Clients | One domain-joined Windows client (real sign-in through autologon) and one iPhone (VPN connected) |
| Alias | `fsontap-alias` (an alias for the SVM) |

---

### Step 1: checking the current state

**Before any change, list three things.** I skipped this step, because I built the namespace myself.

1. The namespace root, its folders and each folder's targets (`Get-DfsnRoot`, `Get-DfsnFolder`, `Get-DfsnFolderTarget`)
2. Every place that writes a DFS path (Group Policy drive mappings, logon scripts, application settings, shortcuts)
3. That each target share is an SVM share reachable through an alias

---

### Step 2: the SVM alias

**Three things must be in place together.** If one is missing, a client cannot connect through the alias.

1. Add a NetBIOS alias to the ONTAP SMB server (equivalent to the CLI `vserver cifs add-netbios-aliases`; run here through the ONTAP REST private CLI path)
2. Create a CNAME for the alias in the domain's DNS, pointing at the SVM's SMB DNS name
3. Register `HOST/<alias>` and `HOST/<alias>.<domain>` as SPNs on the SVM's computer object

```powershell
Set-ADComputer -Identity <SVM NetBIOS name> -ServicePrincipalNames @{ Add = "HOST/<alias>", "HOST/<alias>.<domain>" }
```

**A CNAME took about 3–4 minutes to reach the second domain controller after it was created on the first.** Until then, only the controller where I created it returned the alias. Confirm that both controllers resolve the alias before step 3.
Connecting to an alias with Kerberos needs an SPN for the alias. Here, after registering the SPNs, a Windows client obtained a Kerberos ticket for the alias. The control without SPNs was not measured.

---

### Step 3: rewriting the Group Policy targets

**A drive mapping (Group Policy Preferences) and a logon script switched at different times.**

| Setting type | `gpupdate /target:user /force` in the live session | Re-logon |
|---|---|---|
| Drive mapping (H:) | Switched to the alias (no sign-out needed) | Alias |
| Drive mapped by a logon script (J:) | Did not switch | Alias. A Kerberos ticket `cifs/<alias>` was present |

Where a logon script maps the drive, connections to the DFS path stay until each user logs on again. **Allow time for one full round of re-logons before step 5.**
The logon script could not be placed in NETLOGON (the test directory's delegated administrator has no write access there). Placed under the GPO's own folder (`SYSVOL\...\Policies\{GUID}\User\Scripts\Logon`), it ran.

---

### Step 4: confirming the alias is used and DFS is not

| Client | How it was checked | Result |
|---|---|---|
| Windows | The targets in `net use` and the Kerberos tickets in `klist` | After re-logon, both drives pointed at the alias and the `cifs/<alias>` ticket was present |
| iPhone | In the Files app, "Connect to Server" with `smb://<alias>.<domain>/<share>`, then a look at the documents in the folder | Documents were visible. On the ONTAP side there were two sessions (one opened by the SVM name, one by the alias), both from the test user over NTLMv2, SMB 3.1.1 |

**Both iPhone connections, including the one through the alias, used NTLMv2, not Kerberos.** The record cannot tell which session belongs to which name. The SPNs are for Windows clients that use Kerberos.
**On the first two connections (the second was a reopening two minutes later), opening the share nippo showed "Content Unavailable".** About 50 minutes later, documents were visible through both the alias and the SVM name. After that, opening the same alias again after disconnecting, five times (including reconnecting the VPN), showed the documents every time. The cause of the first two failures is not identified.
To confirm DFS is no longer used, check that `requests processed` of `DFS Namespace Service Referrals` on the namespace server stops increasing. [The iPhone Files app cannot follow DFS folders](ios-files-app-and-dfs-namespaces.md) shows how to read the counter. I did not run this check in the test environment (reason: time). **How long to wait after it stops increasing depends on your business cycle (for example, month-end processing).** That wait was not measured.

---

### Steps 5 and 6: deleting DFS

**Only the namespace entries are removed; the data on the share is untouched.** Delete the folder first, then the root.

```powershell
Remove-DfsnFolder -Path '\\<domain>\<root>\<folder>' -Force
Remove-DfsnRoot   -Path '\\<domain>\<root>' -Force
```

| After deleting | Result |
|---|---|
| The folder | The iPhone showed documents through the alias. Windows listed the same two documents through the SVM's direct path. The DFS path no longer existed |
| The root | The namespace no longer existed. After disconnecting and reopening the alias, the iPhone showed the documents and opened one in Word |

---

### Going back to DFS

**Recreate the root and the folder.** `New-DfsnRoot` and `New-DfsnFolder` each took about 1 second. After recreating, a Windows client listed the documents through the DFS path. Rewriting the Group Policy targets from the alias back to the DFS path was not measured.

---

### What was not measured

| Item | Reason category |
|---|---|
| Why the first alias connection showed "Content Unavailable" | Technically hard (five reopenings did not reproduce it, and there is no device-side record) |
| Behavior with a domain name that does not end in `.local` | Time (rebuilding the environment takes about 53 minutes, plus redoing the measurements with a different domain name) |
| DFS with several targets, DFS Replication, standalone namespaces | Out of scope (not in the test environment) |
| A Windows connection when no SPN is registered (control) | Time |
| An iPhone connecting to the alias with Kerberos | Technically hard (the conditions under which the iPhone picks NTLMv2 were not investigated) |
| An iPad (iPadOS), and devices other than the iPhone | No device available |
| Time for the CNAME to propagate and for re-logons to finish across many clients | Out of scope (one Windows client and one iPhone) |
| The DFS referral-counter check in step 4, and the wait after referrals stop increasing | Time |
| Changing the alias target, deleting the alias, and rewriting Group Policy targets from the alias back to DFS | Time |

---

## Steps to check in your own environment

**What to check in each environment is that the alias resolves and that a document opens through the alias path.** All of it can be checked read-only, before any change.

| # | Step | What it shows |
|---|---|---|
| 1 | On a client, resolve the alias (`Resolve-DnsName <alias>.<domain>`, with each of the two domain controllers as `-Server`) | The CNAME has propagated to both controllers |
| 2 | On a client, list the alias path (`Get-ChildItem \\<alias>.<domain>\<share>`) | A connection through the alias works and the documents are visible (this also succeeds with NTLM, so check Kerberos in the next step) |
| 3 | On a client, run `klist` | The Windows client connects with Kerberos (`cifs/<alias>`) |

```powershell
Resolve-DnsName -Name '<alias>.<domain>' -Server '<domain controller IP>' -DnsOnly
Get-ChildItem -LiteralPath '\\<alias>.<domain>\<share>'
klist
```

### Expected result

```text
Both domain controllers return the CNAME, and the alias path lists the documents.
If the connection uses Kerberos, klist shows a cifs/<alias> ticket (Windows client).
If there is no ticket but the documents are visible, the connection uses NTLM
```

These commands only read; they change nothing in DNS, SPNs or the namespace.

## Read next

[The iPhone Files app cannot follow DFS folders](ios-files-app-and-dfs-namespaces.md)

<!-- lang-switcher:start -->
🌐 [日本語](../../../../ja/domains/client-access/notes/leaving-dfs-for-direct-share-paths.md) | [English](leaving-dfs-for-direct-share-paths.md) | [🏠 Repository home](../../../README.md)
<!-- lang-switcher:end -->
