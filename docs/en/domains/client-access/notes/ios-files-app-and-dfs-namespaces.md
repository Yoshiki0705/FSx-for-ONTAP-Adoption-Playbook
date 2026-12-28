---

title: The iPhone Files app cannot follow DFS folders — a direct share connection and a presigned URL route both work
lifecycle: [design, operate]
domains: [client-access]
evidence: verified
verified_on: 2026-12-27
region: ap-northeast-1
ontap_version: 9.19.1P4D3
lang: en

---

# Can the iPhone Files app open a DFS namespace folder?

No. Connecting directly to the share works.
<!-- lang-switcher:start -->
🌐 [日本語](../../../../ja/domains/client-access/notes/ios-files-app-and-dfs-namespaces.md) | [English](ios-files-app-and-dfs-namespaces.md) | [🏠 Repository home](../../../README.md)
<!-- lang-switcher:end -->

## What you will learn

- That the iPhone Files app cannot open the target of a DFS folder, confirmed down to the server-side record showing it never asks for a referral (the lookup of where a folder points). A direct share connection works, and so does the presigned URL route that only FSx for ONTAP offers
- What fails visibly, and what fails without any message, when someone edits a document that another user has open
- What the Files app shows while the VPN is off, and a "Content Unavailable" seen right after a VPN reconnect (2026-12-27)

## What this note does not answer

- How an iPad behaves (no device was available, so the iPad was not tested), and how device management or app protection policies change the result
- Performance and cost

## Prerequisite level

intermediate

## Body

<a id="the-iphone-files-app-cannot-follow-dfs-folders"></a>
[🏠 Repository home](../../../README.md) | [Domain — Client Access](../README.md)

---

### Conclusion

**The iPhone Files app could not follow a DFS namespace folder.** The cause appears to be on the device, not in the file server: pointing the folder target at an IP address path gave the same result, and the server holds no record of a DFS referral request from the phone.

| Route | iPhone Files app | Notes |
|---|---|---|
| DFS path (domain name, or the namespace server) | The root and the folder names appear. **Opening a folder shows "Content Unavailable"** | Same whether the folder target is a name or an IP address |
| Directly to a share (`smb://` with server and share) | **Opens.** The document displayed, and Word edited and saved it | Same on Amazon FSx for Windows File Server and on Amazon FSx for NetApp ONTAP |
| S3 Access Points and a presigned URL (no VPN) | **Fetched in Safari and written back** | FSx for ONTAP only. There is no SMB lock, and a document with the same name is overwritten |

**Moving the file server to FSx for ONTAP does not resolve "the DFS path shows nothing".** The decision is between guiding users to the direct share and adding the S3 Access Points route.
> **Tier**: `verified` — measured 2026-12-14 to 17 and 12-27 in ap-northeast-1, FSx for ONTAP on ONTAP 9.19.1P4D3 (first generation, Single-AZ), one iPhone (iOS 27.2.1).
> **Each observation is a single run.** None is a repeated result.

---

### What was measured

| Item | Detail |
|---|---|
| Namespace | A domain-based DFS namespace. One Windows Server as the namespace server. The folder targets: one share on FSx for Windows File Server and one on FSx for ONTAP |
| Domain | AWS Managed Microsoft AD (Standard). The domain name ends in `.local` |
| Path from the device to the VPC | AWS Client VPN (mutual certificate authentication, split tunnel, the directory's DNS) and no VPN (Wi-Fi, mobile data) |
| Baseline (control) | A domain-joined Windows machine opens the same path and follows the referral |
| User | A test domain user, entered in the Files app as `NetBIOS-domain-name\user` |

---

### What the server recorded

**The device's screen alone does not show which DFS step stopped.** The namespace server's records are set beside the control Windows machine's.

| Record | Control Windows | iPhone |
|---|---|---|
| Sign-in to the namespace server (Security event 4624) and a connection to the `dfs` share (SMBServer/Connectivity event 4000) | Present | Present (NTLM V2) |
| A connection to `IPC$` | **Present** (used for referral requests) | **Absent** |
| `requests processed` of `DFS Namespace Service Referrals` | Rises each time | **Does not rise** |
| Connections to the two file servers | Present | **Absent** (present only when connecting directly) |

On 12-27 I counted on a Windows client. After clearing the referral cache, `requests processed` rose from 2 to 6 (+4) while I opened the DFS path 4 times and did not rise while I opened the alias path 4 times. After the DFS folder was deleted, failed DFS-path requests were counted in neither `requests processed` nor `requests failed`.

**The iPhone connects to the namespace root share and reads the folder names.** It does not ask the referral that resolves a folder's target. The "unknown error" in "Content Unavailable" cannot be traced to a step inside the device, because no device-side record was taken.

---

### Connecting directly

**In the Files app's Connect to Server, entering the share address opened it.**

1. Put only an address that starts with `smb://` (server and share) in the Server field. **Putting the user name in the form `name@domain` in the Server field gives "Invalid argument"**
2. Choose Registered User, then enter the user name in Name and the password in Password
3. On routes that need a VPN, first confirm the VPN shows "CONNECTED". **With the VPN down, the Files app still builds and shows a share list, and fails with "Content Unavailable" only when you open it.** The screen alone does not reveal that the VPN is off
4. To disconnect, tap the eject icon to the right of the server name in Shared, at the top level of Browse

For domain names ending in `.local`, Apple's support document explains that Apple devices might not resolve the names ([Apple Support](https://support.apple.com/en-us/101903)).
In this measurement Client VPN handed the directory's DNS to the device, so a direct connection by a `.local` name worked. A `.local` name without a VPN was not tried.

**The 2026-12-27 re-measurement (one run each) shows how the screen relates to the server-side record.**

- With the VPN off, I connected to the alias, the SVM name, the SVM IP, a non-existent name and 192.0.2.1, an address reserved for documentation, each with the share name at the end. All 5 showed the share name in the share list and "Content Unavailable" when opened. The screen is the same for a non-existent name, so it cannot tell whether name resolution or the connection stopped. Only a new connection one minute after the VPN was cut showed "Socket is not connected" (several conditions differed, so I cannot separate the reason)
- Right after I reconnected the VPN, "Content Unavailable" appeared. ONTAP had two NTLMv2 sessions of the test user that had authenticated. The Shared list still held the server entries created while the VPN was off. After I force-quit the Files app, both the alias and the SVM name opened
- The 2026-12-20 first failure (a share list, then "Content Unavailable" on opening the share) and this one show the same screen. The conditions differ (a first connection versus right after a VPN reconnect), so I cannot say the cause is the same, and I have not identified it
- I did not try ejecting the entries and force-quitting separately, so I cannot say which one fixed it. Every iPhone session observed was NTLMv2

![Four iPhone Files app screens with the VPN off: the alias nippo folder stuck on LOADING at 23:00, Content Unavailable at 23:00, the share list after reconnecting to the alias at 23:01, and a share list for a non-existent host name at 23:08.](../../../../_assets/images/ios-files-app-2026-12-27-vpn-off-en.png)

*Figure: with the VPN off, the share list is built even for a non-existent name; opening the share stays on LOADING and ends in Content Unavailable. Server names are masked.*

![Four iPhone screens: Content Unavailable on trial 2 at 23:20, Browse > Shared with 5 server entries at 23:20, 4 entries after ejecting the alias at 23:21, and the documents opening on trial 3 at 23:24.](../../../../_assets/images/ios-files-app-2026-12-27-stale-entries-en.png)

*Figure: after the VPN reconnect, trial 2 fails, the Shared list holds 5 entries, and trial 3 succeeds after the Files app is force-quit. Server names and a tag name are masked.*

![Three iPhone screens: the VPN disconnect confirmation at 23:27, the VPN profile showing DISCONNECTED at 23:27, and a new connection at 23:28 failing with "Socket is not connected".](../../../../_assets/images/ios-files-app-2026-12-27-socket-en.png)

*Figure: a fresh connection one minute after the VPN was cut fails with "Socket is not connected". VPN endpoint and server names are masked.*

So neither a share list nor "Content Unavailable" is evidence of whether the device reached the server.

---

### The route only FSx for ONTAP has (S3 Access Points)

**The same volume can be published over both SMB and S3 Access Points.** The device opens a presigned URL in Safari to fetch, and writes back. No VPN is needed.

| Item | Result |
|---|---|
| Fetch | Safari asks whether to download, and Word opened it. A document with a Japanese file name behaved the same |
| Write back | A PUT from a static HTML page to a presigned URL returned HTTP 200. The SMB side showed the same content |
| Owner of the written-back document | **Changed to the access point's file system user.** The permissions stayed as inherited from the folder, and other users could still use the document |
| Write back while another user holds the file in a deny-write open | **HTTP 403 (AccessDenied).** After the hold ended, the same URL returned 200 |

**This route has no lock.** A document with the same name is overwritten. A presigned URL works for anyone who has it until it expires, so production needs a portal with authentication.
If a device policy restricts saving from Word to the device (on the measured device, "On My iPhone" could not be selected), the sequence "fetch, edit, save on the device, upload" does not work.
Amazon FSx for Windows File Server has no S3 Access Points.

The time to read the same files over SMB and over S3 Access Points is in [a measurement from one Windows client](../../../../ja/domains/performance/notes/smb-s3-access-points-and-s3-standard-first-read-from-one-windows-client.md) (日本語). Those values come from a Windows client in the same Availability Zone, not from a device.

---

### Editing while another user has the document open

**On a directly connected share, a document that Windows held in a deny-write open (other users may only read) was edited in Word on the iPhone.**

| Observation | Result |
|---|---|
| The Files app list | On FSx for Windows File Server the document appeared **grey**, dated `1/01/01`, and would not open. On FSx for ONTAP it appeared normally and opened in Word |
| Word's autosave | The typed line showed on screen with no failure message. **It was not reflected in the server's document after the hold ended (2 of 3 runs).** In one run it was reflected later |
| Word the next day | In a run where it was not reflected, the typed line had also disappeared from Word's screen |
| Lock after closing the document | In one run the lock stayed for about 13 minutes after closing. It cleared when Word and the Files app were both quit |

**"It looks saved, but the server's document does not have it" is the failure users are least likely to notice.** In a workflow such as daily reports, where several people open the same document, it can occur when the side that opens with a share mode (Word does) overlaps with the iPhone Word's autosave.
A presigned URL write-back returns 403 in the same situation, so the failure is visible. The message says only "Access Denied", not that the document is in use.

---

### How to choose

**Each depends on what users do on the iPad or iPhone (read only, or edit) and whether they work from outside.**

| Option | Suits | Trade-off |
|---|---|---|
| Guide users to connect to the share directly | Reading and editing from the office or over a VPN | The device cannot use what DFS gives (folder moves that do not appear in the path). Works with FSx for Windows File Server and FSx for ONTAP alike |
| S3 Access Points and presigned URLs (including a portal with authentication) | No VPN, mostly reading | FSx for ONTAP only. No lock, so documents are overwritten. A device policy may stop the save step from working |
| Unify file server names behind a DNS alias | DFS features (spreading across servers) are not used | Needs Kerberos service name setup. Moving to an alias on FSx for ONTAP was measured in [another note](leaving-dfs-for-direct-share-paths.md) |

---

### What was not measured

| Item | Reason category |
|---|---|
| The iPad (iPadOS) Files app | No device available |
| The cause of the 12-27 "Content Unavailable", and whether force-quit or eject fixed it | Technically hard (no device-side record; not tried separately) |
| ONTAP session table while the VPN was off, and connection times | Time |
| A DFS path under a domain name that does not end in `.local` | Time (rebuilding without `.local` takes about 2 hours, so it was set aside) |
| A direct connection by a `.local` name without a VPN | Time |
| A presigned URL write-back to a document that Word has open in the normal way | Time (only a deny-write open was tried) |
| The conditions under which an edit made during a hold is reflected later | Technically hard to isolate (reflected in 1 of 3 runs, and the difference could not be identified) |
| Excel and PowerPoint, several devices, large files | Out of scope |

---

## Verify it in your environment

**Check on the namespace server whether the device asks for a referral when it opens a DFS folder.** The device's error screen alone does not show where it stopped.

| # | Step | What it shows |
|---|---|---|
| 1 | On the namespace server, note the referral count (command below) | The baseline |
| 2 | On the device, open the DFS path, then open a folder | The result on screen |
| 3 | Read the referral count again | **If it has not risen, the device is not asking for referrals** |
| 4 | Do the same from a domain-joined Windows machine | The control. On Windows it rises |

```powershell
$set = Get-Counter -ListSet 'DFS Namespace Service Referrals'
(Get-Counter -Counter $set.Paths).CounterSamples | Where-Object Path -like '*requests processed' | Select-Object Path, CookedValue
```

### Expected output

```text
Opening a folder from the control Windows machine raises requests processed. If it does not rise
for the device and the screen shows "Content Unavailable", the device's Files app is not
following the DFS referral
```

This command only reads the counter. It changes neither the namespace nor any share.

## Read next

[Moving from a DFS namespace to direct share paths on FSx for ONTAP](leaving-dfs-for-direct-share-paths.md)

[What an endpoint needs to reach S3 Access Points (日本語)](../../../../ja/domains/client-access/notes/what-an-endpoint-needs-to-reach-s3-access-points.md)
