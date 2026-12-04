# Amazon EBS multi-AZ volumes — measure the write time against a single-AZ volume

The scripts here reproduce the measurement in
[EBS マルチ AZ ボリュームと FSx for ONTAP マルチ AZ の使い分け](../../docs/ja/domains/block-storage/notes/ebs-multi-az-volumes-and-fsx-multi-az.md):
the time of one 4 KiB synchronous write on an EBS multi-AZ volume, an EBS single-AZ volume, and,
when you have them, an Amazon FSx for NetApp ONTAP LUN (iSCSI) and NFS file, all from one instance.

The note records what was measured in `ap-northeast-1`, with what, and what was not measured.
Treat the numbers as one observation. The scripts exist so you can take your own.

## Files

| File | What it does | Runs where |
|---|---|---|
| `measure-sync-write.sh` | Writes 3,000 synchronous 4 KiB blocks to each destination, one at a time, and prints the time of one write. **Overwrites block devices.** | On the instance |
| `sample-replication-state.sh` | Prints `ReplicationDataState` and `FailoverReadiness` of a multi-AZ volume every few seconds | Anywhere with the AWS CLI |

Neither script creates or deletes an AWS resource. You create the volumes and the instance
yourself, so the blast radius is the two test volumes you name.

## Create the test volumes

Use AZ IDs, not AZ names: the mapping from name to ID differs per account.

```bash
aws ec2 describe-availability-zones --query 'AvailabilityZones[].[ZoneName,ZoneId]' --output text

# Multi-AZ gp3: active in <ACTIVE_AZ_ID>, standby in <STANDBY_AZ_ID>
aws ec2 create-volume --volume-type gp3 --size 12 \
  --availability-zone-id <ACTIVE_AZ_ID> \
  --multi-availability-zone-configuration \
  'ConfigurationType=multi-az-1,StandbyAvailabilityZones=[{AvailabilityZoneId=<STANDBY_AZ_ID>}]'

# Single-AZ gp3 of the same type, in the active AZ. The size differs so the two volumes can be
# told apart by size on the instance. Both are 3,000 IOPS and 125 MiB/s.
aws ec2 create-volume --volume-type gp3 --size 13 --availability-zone-id <ACTIVE_AZ_ID>
```

Attach both to a Nitro-based instance in the active AZ. A multi-AZ volume needs a Nitro instance
type that supports it; the user guide lists the exceptions. You need an AWS CLI that includes the
multi-AZ options: 2.43.2 has `create-volume --multi-availability-zone-configuration`, `failover-volumes`
and the replication fields of `describe-volume-status`; 2.38.3 had none of them.

## Measure

```bash
# On the instance. Find the devices by size (12 GiB multi-AZ, 13 GiB single-AZ).
lsblk -o NAME,SIZE,MOUNTPOINT

sudo ./measure-sync-write.sh --overwrite --warmup 240 --rounds 3 /dev/nvme1n1 /dev/nvme2n1
```

`--warmup` matters for the multi-AZ volume. It reports `insufficient-data` until it has been
written to, and in the measurement behind the note it became `in-sync` and `ready` 93.7 seconds
after writes began. While the warmup runs, watch the state from a second terminal:

```bash
./sample-replication-state.sh --volume-id <MULTI_AZ_VOLUME_ID> --region <REGION>
```

Start the measurement after the script reports `in-sync` and `ready`, and keep sampling during it.
A measurement taken while the state is `catching-up` or `out-of-sync` is not a multi-AZ number.

To add FSx for ONTAP, pass the multipath device (`/dev/mapper/<WWID>` after
[`../block-storage/`](../block-storage/README.md) has provisioned and connected the LUN) and a file
on an NFS mount as further destinations in the same run.

Two things seen when the scripts were run on a `t3.small` in `ap-northeast-1`:

- The first round on the multi-AZ volume was higher than the next one (2.92 ms, then 2.54 ms) even
  after a 240-second warmup. Discard the first round or take more than two.
- A file on `/tmp` reported 0.005 ms per write, which is not a storage figure: that file system did
  not honor the synchronous flags. Use a file on the file system you are asking about, such as an
  NFS mount.

## What the result means, and what it does not

| It is | It is not |
|---|---|
| The mean time of one 4 KiB synchronous write at queue depth 1 | An IOPS figure. EBS documents that multi-AZ write IOPS can be lower than single-AZ and advises testing with your own queue depth |
| Comparable across destinations measured in the same run | Comparable with a number from another instance type, AZ pair, or day |
| A block device against a block device, or a file against a file | A like-for-like comparison of a block device with an NFS file. The protocol is part of an NFS number |

## Cleanup

Detach and delete both volumes, and delete the instance if you created one for this. A multi-AZ
volume is billed at twice the single-AZ rate while it exists.
