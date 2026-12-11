#!/usr/bin/env bash
#
# Remove everything this example creates, in the order that works, and read each piece back.
#
# Reports only unless --apply is given.
#
# Order: S3 Access Points -> bucket contents -> volumes (no final backup) -> SVM -> file system ->
# remaining backups -> CloudFormation stack -> secrets (only with --delete-secrets).
#
# Scope: only this stack's SVM (output SvmId) and what is on it. The file system and its backups are
# deleted only when the stack created the file system (output FileSystemCreatedByStack is true) and
# the file system carries the tag Purpose=s3ap-copy-test. On an existing file system (stack parameter
# ExistingFileSystemId) the other SVMs, their volumes and S3 Access Points, the file system and the
# fsxadmin secret are left alone.
# The file system objects go before the stack so that no volume is deleted by CloudFormation with a final
# backup, which is the Amazon FSx default and would leave billable backups behind.
#
# Requires: aws, python3.
set -euo pipefail

STACK_NAME="s3ap-copy-test"
NAME_PREFIX="copytest"
REGION="${AWS_REGION:-${AWS_DEFAULT_REGION:-}}"
APPLY="false"
DELETE_SECRETS="false"

usage() {
  cat <<'USAGE'
Usage: teardown.sh [--stack-name NAME] [--name-prefix PREFIX] [--region REGION]
                   [--delete-secrets] [--apply]
Without --apply nothing is removed; the report lists what would be.
  --delete-secrets  also force-delete <NamePrefix>-fsx-ontap-fsxadmin-credentials and
                    <NamePrefix>-smb-local-user without a recovery window. Without it they stay: they cost
                    $0.40 a month each, and a deleted secret name cannot be reused for 7 days when
                    deleted with a recovery window.
USAGE
}
while [ $# -gt 0 ]; do
  case "$1" in
    --stack-name) STACK_NAME="$2"; shift 2 ;;
    --name-prefix) NAME_PREFIX="$2"; shift 2 ;;
    --region) REGION="$2"; shift 2 ;;
    --delete-secrets) DELETE_SECRETS="true"; shift ;;
    --apply) APPLY="true"; shift ;;
    -h | --help) usage; exit 0 ;;
    *) echo "unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
done
[ -n "$REGION" ] || { usage >&2; exit 2; }
export AWS_DEFAULT_REGION="$REGION" AWS_PAGER=""

FAILED=0
say() { printf '%s\n' "$*"; }
act() { # description, then the command
  local d="$1"; shift
  if [ "$APPLY" = "true" ]; then say "==> $d"; "$@"; else say "[would] $d"; fi
}
readback() { # description, expected error text, command
  local d="$1" want="$2"; shift 2
  local o
  o="$("$@" 2>&1 || true)"
  if printf '%s' "$o" | grep -q "$want"; then say "    gone: $d"; else say "    STILL THERE or unreadable: $d"; FAILED=1; fi
}

stack_out() { aws cloudformation describe-stacks --stack-name "$STACK_NAME" \
  --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text 2>/dev/null || true; }

FS_ID="$(stack_out FileSystemId)"
SVM_ID="$(stack_out SvmId)"
FS_CREATED="$(stack_out FileSystemCreatedByStack)"
SVM_CREATED="$(stack_out SvmCreatedByStack)"
VOLS_CREATED="$(stack_out VolumesCreatedByStack)"
AP_EXISTING="$(stack_out ExistingVolumeAccessPointName)"
# Stacks from before these outputs existed always created their SVM and volumes.
[ -n "$SVM_ID" ] && [ -z "$SVM_CREATED" ] && SVM_CREATED="true"
[ -n "$SVM_ID" ] && [ -z "$VOLS_CREATED" ] && VOLS_CREATED="true"
# Stacks from before FileSystemCreatedByStack existed always created their file system.
[ -n "$FS_ID" ] && [ -z "$FS_CREATED" ] && FS_CREATED="true"
if [ "$FS_CREATED" = "true" ] && [ -n "$FS_ID" ]; then
  PURPOSE="$(aws fsx describe-file-systems --file-system-ids "$FS_ID" \
    --query "FileSystems[0].Tags[?Key=='Purpose'].Value | [0]" --output text 2>/dev/null || true)"
  if [ "$PURPOSE" != "s3ap-copy-test" ]; then
    say "file system $FS_ID has no tag Purpose=s3ap-copy-test; it will not be deleted"
    FS_CREATED="false"
  fi
fi
BUCKETS="$(stack_out BucketPlainName) $(stack_out BucketVersionedName)"
DIR_BUCKET="$(stack_out DirectoryBucketName)"
if [ -z "$FS_ID" ]; then
  say "stack $STACK_NAME not found or has no FileSystemId output; only the stack and secrets steps can run"
fi

empty_general_bucket() { # name
  python3 - "$1" <<'PY'
import json
import subprocess
import sys

b = sys.argv[1]


def aws(*a):
    r = subprocess.run(["aws", *a], capture_output=True, text=True)
    return json.loads(r.stdout) if r.stdout.strip() else {}


while True:
    d = aws("s3api", "list-object-versions", "--bucket", b, "--max-items", "500")
    items = [{"Key": x["Key"], "VersionId": x["VersionId"]} for x in d.get("Versions", []) + d.get("DeleteMarkers", [])]
    if not items:
        break
    subprocess.run(["aws", "s3api", "delete-objects", "--bucket", b, "--delete",
                    json.dumps({"Objects": items, "Quiet": True})], capture_output=True, check=True)
PY
}
empty_directory_bucket() { # name
  python3 - "$1" <<'PY'
import json
import subprocess
import sys

b = sys.argv[1]
while True:
    r = subprocess.run(["aws", "s3api", "list-objects-v2", "--bucket", b, "--max-items", "500"], capture_output=True, text=True)
    d = json.loads(r.stdout) if r.stdout.strip() else {}
    items = [{"Key": x["Key"]} for x in d.get("Contents", [])]
    if not items:
        break
    subprocess.run(["aws", "s3api", "delete-objects", "--bucket", b, "--delete",
                    json.dumps({"Objects": items, "Quiet": True})], capture_output=True, check=True)
PY
}

wait_gone() { # description, expected error text, command...
  local d="$1" want="$2"; shift 2
  for _ in $(seq 1 120); do
    # Capture first: under pipefail, `aws ... | grep -q` returns aws's own non-zero
    # status once the resource is gone, so the match would never count.
    local out
    out="$("$@" 2>&1 || true)"
    if grep -q "$want" <<<"$out"; then say "    gone: $d"; return; fi
    sleep 15
  done
  say "    STILL THERE after 30 minutes: $d"; FAILED=1
}

# A volume that an ONTAP audit configuration writes its logs to cannot be deleted. delete-volume
# returns DELETING, then the volume goes back to CREATED with a reason that says so, and the plain
# wait above would poll for 30 minutes before the SVM delete failed on it (2026-12-09). Stop at the
# reason instead, and say what removes it.
wait_volume_gone() { # volume id
  local v="$1" out
  for _ in $(seq 1 120); do
    out="$(aws fsx describe-volumes --volume-ids "$v" 2>&1 || true)"
    if grep -q 'VolumeNotFound' <<<"$out"; then say "    gone: volume $v"; return; fi
    if grep -q 'configured to hold audit logs' <<<"$out"; then
      say "    NOT deleted: volume $v is configured to hold audit logs."
      say "    Remove the SVM's ONTAP audit configuration first (ONTAP REST: PATCH then DELETE"
      say "    /api/protocols/audit/<svm-uuid>; the DELETE can answer 500 'Final consolidation is in"
      say "    progress' once, so retry it), then run this script again."
      exit 1
    fi
    sleep 15
  done
  say "    STILL THERE after 30 minutes: volume $v"; FAILED=1
}

# ---- 1. S3 Access Points on this stack's SVM's volumes
VOLS=""
if [ -n "$SVM_ID" ]; then
  # A file system this stack created goes away whole, so every volume on it is in scope (an SVM added by
  # hand cannot be deleted while it holds volumes). Otherwise only the volumes the stack itself lists
  # as its resources: never a volume of an existing SVM, and none at all with ExistingVolumeId.
  if [ "$FS_CREATED" = "true" ]; then
    VOLS="$(aws fsx describe-volumes --filters "Name=file-system-id,Values=$FS_ID" \
      --query 'Volumes[].VolumeId' --output text 2>/dev/null || true)"
  elif [ "$VOLS_CREATED" = "true" ]; then
    VOLS="$(aws cloudformation list-stack-resources --stack-name "$STACK_NAME" \
      --query "StackResourceSummaries[?ResourceType=='AWS::FSx::Volume'].PhysicalResourceId" --output text 2>/dev/null || true)"
  fi
  for v in $VOLS; do
    for ap in $(aws fsx describe-s3-access-point-attachments --filters "Name=volume-id,Values=$v" \
        --query 'S3AccessPointAttachments[].Name' --output text 2>/dev/null); do
      act "detach and delete S3 Access Point $ap (volume $v)" aws fsx detach-and-delete-s3-access-point --name "$ap" --query Lifecycle --output text
    done
  done
  if [ "$APPLY" = "true" ]; then
    for v in $VOLS; do
      wait_gone "S3 Access Points of volume $v" '"S3AccessPointAttachments": \[\]\|^$' \
        aws fsx describe-s3-access-point-attachments --filters "Name=volume-id,Values=$v" --output json
    done
  fi
fi

# ---- 2. bucket contents (every version and delete marker)
for b in $BUCKETS; do
  act "empty bucket $b (all versions and delete markers)" empty_general_bucket "$b"
done
[ -n "$DIR_BUCKET" ] && act "empty directory bucket $DIR_BUCKET" empty_directory_bucket "$DIR_BUCKET"

# ---- 3. FSx: volumes without final backup, this stack's SVM, and the file system only if the stack made it
if [ -n "$SVM_ID" ]; then
  for v in $VOLS; do
    TYPE="$(aws fsx describe-volumes --volume-ids "$v" --query 'Volumes[0].OntapConfiguration.StorageVirtualMachineRoot' --output text)"
    [ "$TYPE" = "True" ] && continue
    act "delete volume $v (SkipFinalBackup)" aws fsx delete-volume --volume-id "$v" \
      --ontap-configuration SkipFinalBackup=true --query Lifecycle --output text
  done
  if [ "$APPLY" = "true" ]; then
    for v in $VOLS; do
      TYPE="$(aws fsx describe-volumes --volume-ids "$v" --query 'Volumes[0].OntapConfiguration.StorageVirtualMachineRoot' --output text 2>/dev/null || echo gone)"
      [ "$TYPE" = "True" ] && continue
      wait_volume_gone "$v"
    done
  fi
  if [ "$SVM_CREATED" = "true" ]; then
    act "delete SVM $SVM_ID" aws fsx delete-storage-virtual-machine --storage-virtual-machine-id "$SVM_ID" --query Lifecycle --output text
    [ "$APPLY" = "true" ] && wait_gone "SVM $SVM_ID" 'StorageVirtualMachineNotFound' \
      aws fsx describe-storage-virtual-machines --storage-virtual-machine-ids "$SVM_ID"
  else
    say "    kept: SVM $SVM_ID (not created by this stack)"
    [ "$VOLS_CREATED" = "false" ] && say "    kept: the existing volume; the stack's S3 Access Point on it goes with the stack"
  fi
fi
if [ -n "$FS_ID" ] && [ "$FS_CREATED" != "true" ]; then
  say "    kept: file system $FS_ID (not created by this stack), its other SVMs, and the fsxadmin secret"
fi
if [ -n "$FS_ID" ] && [ "$FS_CREATED" = "true" ]; then
  for s in $(aws fsx describe-storage-virtual-machines --filters "Name=file-system-id,Values=$FS_ID" \
      --query 'StorageVirtualMachines[].StorageVirtualMachineId' --output text); do
    [ "$s" = "$SVM_ID" ] && continue
    act "delete SVM $s" aws fsx delete-storage-virtual-machine --storage-virtual-machine-id "$s" --query Lifecycle --output text
    [ "$APPLY" = "true" ] && wait_gone "SVM $s" 'StorageVirtualMachineNotFound' \
      aws fsx describe-storage-virtual-machines --storage-virtual-machine-ids "$s"
  done
  act "delete file system $FS_ID" aws fsx delete-file-system --file-system-id "$FS_ID" --query Lifecycle --output text
  [ "$APPLY" = "true" ] && wait_gone "file system $FS_ID" 'FileSystemNotFound' aws fsx describe-file-systems --file-system-ids "$FS_ID"

  # ---- 4. backups that outlived their volumes or the file system
  for bk in $(aws fsx describe-backups --filters "Name=file-system-id,Values=$FS_ID" \
      --query 'Backups[].BackupId' --output text 2>/dev/null); do
    act "delete backup $bk" aws fsx delete-backup --backup-id "$bk" --query Lifecycle --output text
  done
  say "    backups of $FS_ID still listed: $(aws fsx describe-backups --filters "Name=file-system-id,Values=$FS_ID" --query 'length(Backups)' --output text)"
fi

# ---- 5. the stack (instance, volumes, security groups, buckets, rule, log group, DataSync, roles)
if aws cloudformation describe-stacks --stack-name "$STACK_NAME" >/dev/null 2>&1; then
  act "delete stack $STACK_NAME" aws cloudformation delete-stack --stack-name "$STACK_NAME"
  if [ "$APPLY" = "true" ]; then
    if aws cloudformation wait stack-delete-complete --stack-name "$STACK_NAME"; then
      say "    gone: stack $STACK_NAME"
    else
      say "    stack deletion did not complete:"
      aws cloudformation describe-stack-events --stack-name "$STACK_NAME" \
        --query "StackEvents[?ResourceStatus=='DELETE_FAILED'].[LogicalResourceId,ResourceStatusReason]" --output text
      FAILED=1
    fi
  fi
fi

# ---- 6. secrets (the fsxadmin secret only when the stack created the file system)
if [ "$DELETE_SECRETS" = "true" ]; then
  SECRETS="${NAME_PREFIX}-smb-local-user"
  [ "$FS_CREATED" = "true" ] && SECRETS="${NAME_PREFIX}-fsx-ontap-fsxadmin-credentials $SECRETS"
  for s in $SECRETS; do
    if aws secretsmanager describe-secret --secret-id "$s" >/dev/null 2>&1; then
      act "force-delete secret $s" aws secretsmanager delete-secret --secret-id "$s" --force-delete-without-recovery --query Name --output text
      # A force delete returns before the secret disappears; poll instead of reading once.
      [ "$APPLY" = "true" ] && wait_gone "secret $s" ResourceNotFoundException aws secretsmanager describe-secret --secret-id "$s"
    fi
  done
fi

if [ "$APPLY" = "true" ]; then
  say "==> read-back"
  [ -n "$FS_ID" ] && [ "$FS_CREATED" = "true" ] && readback "file system $FS_ID" FileSystemNotFound aws fsx describe-file-systems --file-system-ids "$FS_ID"
  [ -n "$SVM_ID" ] && [ "$SVM_CREATED" = "true" ] && readback "SVM $SVM_ID" StorageVirtualMachineNotFound aws fsx describe-storage-virtual-machines --storage-virtual-machine-ids "$SVM_ID"
  for v in $VOLS; do readback "volume $v" VolumeNotFound aws fsx describe-volumes --volume-ids "$v"; done
  [ -n "$AP_EXISTING" ] && readback "S3 Access Point $AP_EXISTING" '"S3AccessPointAttachments": \[\]\|AccessPointNotFound\|S3AccessPointAttachmentNotFound' \
    aws fsx describe-s3-access-point-attachments --names "$AP_EXISTING" --output json
  readback "stack $STACK_NAME" "does not exist" aws cloudformation describe-stacks --stack-name "$STACK_NAME"
  for b in $BUCKETS; do readback "bucket $b" "404\|NoSuchBucket\|Not Found" aws s3api head-bucket --bucket "$b"; done
  [ -n "$DIR_BUCKET" ] && readback "directory bucket $DIR_BUCKET" "404\|NoSuchBucket\|Not Found" aws s3api head-bucket --bucket "$DIR_BUCKET"
  if [ "$FAILED" = "0" ]; then
    say "==> everything this example created is gone"
  else
    say "==> something is still there; see above"
    exit 1
  fi
else
  say "Nothing was removed. Re-run with --apply."
fi
