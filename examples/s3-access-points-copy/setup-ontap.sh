#!/usr/bin/env bash
#
# Configure what CloudFormation cannot: the workgroup SMB server, the local SMB user, the SMB shares
# and the name mapping (through the ONTAP REST API, run on the client by Systems Manager Run
# Command), then the S3 Access Point on the NTFS volume (through the Amazon FSx API).
#
# Idempotent. Run it again after a partial failure.
#
# Use the same --region, --stack-name and --name-prefix as setup-environment.sh. It prints the UUID of
# each volume (ontap-setup.py) and ends with "==> done"; it exits 1 when an S3 Access Point is FAILED
# or MISCONFIGURED, or when an --verify probe fails.
#
# Requires: aws, base64, python3.
set -euo pipefail

STACK_NAME="s3ap-copy-test"
NAME_PREFIX="copytest"
REGION="${AWS_REGION:-${AWS_DEFAULT_REGION:-}}"
VERIFY="false"

usage() {
  cat <<'USAGE'
Usage: setup-ontap.sh [--stack-name NAME] [--name-prefix PREFIX] [--region REGION] [--verify]
  --verify   also NFS-mount ct_dsnfs and ct_src and SMB-mount ct_ntfs on the client, write and remove
             one file on each, and write one object through each S3 Access Point
USAGE
}
while [ $# -gt 0 ]; do
  case "$1" in
    --stack-name) STACK_NAME="$2"; shift 2 ;;
    --name-prefix) NAME_PREFIX="$2"; shift 2 ;;
    --region) REGION="$2"; shift 2 ;;
    --verify) VERIFY="true"; shift ;;
    -h | --help) usage; exit 0 ;;
    *) echo "unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
done
[ -n "$REGION" ] || { usage >&2; exit 2; }
export AWS_DEFAULT_REGION="$REGION" AWS_PAGER=""
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

out() { aws cloudformation describe-stacks --stack-name "$STACK_NAME" \
  --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text; }
FS_ID="$(out FileSystemId)"
SVM_ID="$(out SvmId)"
SVM_CREATED="$(out SvmCreatedByStack)"
VOLS_CREATED="$(out VolumesCreatedByStack)"
case "$SVM_CREATED" in "" | None) SVM_CREATED="true" ;; esac
case "$VOLS_CREATED" in "" | None) VOLS_CREATED="true" ;; esac
param() { aws cloudformation describe-stacks --stack-name "$STACK_NAME" \
  --query "Stacks[0].Parameters[?ParameterKey=='$1'].ParameterValue | [0]" --output text; }
ACCOUNT="$(aws sts get-caller-identity --query Account --output text)"
# ---- An access point on an existing volume: nothing to configure in ONTAP, and a read-only check.
if [ "$VOLS_CREATED" = "false" ]; then
  AP="$(out ExistingVolumeAccessPointName)"
  for _ in $(seq 1 60); do
    state="$(aws fsx describe-s3-access-point-attachments --names "$AP" \
      --query 'S3AccessPointAttachments[0].Lifecycle' --output text)"
    echo "    access point $AP: $state"
    case "$state" in CREATING | UPDATING) sleep 10 ;; *) break ;; esac
  done
  [ "$state" = "AVAILABLE" ] || {
    echo "the access point is not AVAILABLE; see LifecycleTransitionReason in describe-s3-access-point-attachments" >&2
    exit 1; }
  if [ "$VERIFY" = "true" ]; then
    # Read-only on an existing volume: list one key, so the check writes nothing to data someone else owns.
    echo "==> read-only check through $AP (ListObjectsV2, one key)"
    if aws s3api list-objects-v2 --bucket "arn:aws:s3:${REGION}:${ACCOUNT}:accesspoint/${AP}" --max-keys 1 \
        --query 'KeyCount' --output text; then
      echo "    OK: $AP"
    else
      echo "    FAILED: $AP (an AccessDenied here is the file system user's permission on the volume root," >&2
      echo "    or, for a VPC network origin, a caller outside the VPC)" >&2
      exit 1
    fi
  fi
  echo "==> done"
  exit 0
fi
CLIENT_ID="$(out ClientInstanceId)"
SVM_NAME="$(aws fsx describe-storage-virtual-machines --storage-virtual-machine-ids "$SVM_ID" \
  --query 'StorageVirtualMachines[0].Name' --output text)"
SVM_DNS="$(aws fsx describe-storage-virtual-machines --storage-virtual-machine-ids "$SVM_ID" \
  --query 'StorageVirtualMachines[0].Endpoints.Nfs.DNSName' --output text)"
MGMT_DNS="$(aws fsx describe-file-systems --file-system-ids "$FS_ID" \
  --query 'FileSystems[0].OntapConfiguration.Endpoints.Management.DNSName' --output text)"
FSX_SECRET="$(out FsxAdminSecretName)"
case "$FSX_SECRET" in "" | None) FSX_SECRET="${NAME_PREFIX}-fsx-ontap-fsxadmin-credentials" ;; esac
SMB_SECRET="${NAME_PREFIX}-smb-local-user"

ssm_run() { # script text -> prints stdout, returns 1 unless Success
  local params cid status
  params="$(python3 -c 'import json,sys; print(json.dumps({"commands":[sys.argv[1]],"executionTimeout":["900"]}))' "$1")"
  cid="$(aws ssm send-command --instance-ids "$CLIENT_ID" --document-name AWS-RunShellScript \
    --parameters "$params" --query Command.CommandId --output text)"
  for _ in $(seq 1 120); do
    status="$(aws ssm get-command-invocation --command-id "$cid" --instance-id "$CLIENT_ID" \
      --query Status --output text 2>/dev/null || echo Pending)"
    case "$status" in Success | Failed | Cancelled | TimedOut) break ;; esac
    sleep 5
  done
  aws ssm get-command-invocation --command-id "$cid" --instance-id "$CLIENT_ID" \
    --query 'StandardOutputContent' --output text
  [ "$status" = "Success" ] && return 0
  aws ssm get-command-invocation --command-id "$cid" --instance-id "$CLIENT_ID" \
    --query 'StandardErrorContent' --output text >&2
  return 1
}

echo "==> waiting for the client to register with Systems Manager and finish its bootstrap"
for _ in $(seq 1 60); do
  [ "$(aws ssm describe-instance-information --filters "Key=InstanceIds,Values=$CLIENT_ID" \
    --query 'InstanceInformationList[0].PingStatus' --output text 2>/dev/null)" = "Online" ] && break
  sleep 10
done
for _ in $(seq 1 30); do
  if ssm_run 'test -f /var/log/client-bootstrap.done && echo ready' 2>/dev/null | grep -q ready; then break; fi
  sleep 10
done

echo "==> ONTAP REST setup on the client"
PAYLOAD="$(base64 <"$HERE/ontap-setup.py" | tr -d '\n')"
VERIFY_FLAG=""
[ "$VERIFY" = "true" ] && VERIFY_FLAG="--verify"
SMB_ARGS="--secret-smb '$SMB_SECRET'"
[ "$SVM_CREATED" = "false" ] && SMB_ARGS="--skip-smb"
ssm_run "echo '$PAYLOAD' | base64 -d >/tmp/ontap-setup.py && python3 /tmp/ontap-setup.py \
  --mgmt '$MGMT_DNS' --svm '$SVM_NAME' --nfs-host '$SVM_DNS' --region '$REGION' \
  --secret-fsx '$FSX_SECRET' $SMB_ARGS $VERIFY_FLAG; rc=\$?; rm -f /tmp/ontap-setup.py; exit \$rc"

AP_NAME="${NAME_PREFIX}-ntfs-ap"
NTFS_USER=""
if [ "$SVM_CREATED" = "false" ]; then
  # Existing SVM: no SMB user of ours exists. Use the stack's Windows user, if one was given.
  if [ "$(param AccessPointUserType)" = "WINDOWS" ] && [ -n "$(param AccessPointUserName)" ]; then
    NTFS_USER="$(param AccessPointUserName)"
  fi
fi
if [ "$SVM_CREATED" = "false" ] && [ -z "$NTFS_USER" ]; then
  echo "==> skipped S3 Access Point $AP_NAME: existing SVM and no WINDOWS AccessPointUserName"
  AP_NAME=""
elif aws fsx describe-s3-access-point-attachments --names "$AP_NAME" \
  --query 'S3AccessPointAttachments[0].Name' --output text 2>/dev/null | grep -qx "$AP_NAME"; then
  echo "==> S3 Access Point exists: $AP_NAME"
else
  # Filter by this stack's SVM: an existing file system can hold a ct_ntfs volume in another SVM.
  NTFS_VOL="$(aws fsx describe-volumes --filters "Name=storage-virtual-machine-id,Values=$SVM_ID" \
    --query "Volumes[?Name=='ct_ntfs'].VolumeId | [0]" --output text)"
  if [ -n "$NTFS_USER" ]; then
    WIN_USER="$NTFS_USER"
  else
    WIN_USER="CTSMBSRV\\$(aws secretsmanager get-secret-value --secret-id "$SMB_SECRET" --query SecretString --output text \
      | python3 -c 'import json,sys; print(json.load(sys.stdin)["username"])')"
  fi
  echo "==> creating S3 Access Point $AP_NAME on $NTFS_VOL as WINDOWS user $WIN_USER"
  # JSON, not CLI shorthand: shorthand keeps the escaped backslash, the name becomes
  # CTSMBSRV\\smbtest, and the attachment goes to FAILED ("Failed to lookup the provided user").
  AP_CFG="$(mktemp)"
  python3 -c 'import json,sys; print(json.dumps({"VolumeId": sys.argv[1], "FileSystemIdentity": {"Type": "WINDOWS", "WindowsUser": {"Name": sys.argv[2]}}}))' \
    "$NTFS_VOL" "$WIN_USER" >"$AP_CFG"
  aws fsx create-and-attach-s3-access-point --name "$AP_NAME" --type ONTAP \
    --ontap-configuration "file://$AP_CFG" --query 'S3AccessPointAttachment.Lifecycle' --output text
  rm -f "$AP_CFG"
fi
for _ in $(seq 1 60); do
  # shellcheck disable=SC2086  # AP_NAME is empty when the NTFS access point was skipped
  state="$(aws fsx describe-s3-access-point-attachments --names "${NAME_PREFIX}-dst-ap" $AP_NAME \
    --query 'S3AccessPointAttachments[].Lifecycle' --output text)"
  echo "    access points: $state"
  case "$state" in *CREATING* | *UPDATING*) sleep 10 ;; *) break ;; esac
done
case "$state" in *FAILED* | *MISCONFIGURED*)
  echo "an S3 Access Point is not AVAILABLE; see LifecycleTransitionReason in describe-s3-access-point-attachments" >&2
  exit 1 ;;
esac

if [ "$VERIFY" = "true" ]; then
  echo "==> one PutObject, GetObject and DeleteObject through each S3 Access Point"
  for ap in "${NAME_PREFIX}-dst-ap" $AP_NAME; do
    ARN="arn:aws:s3:${REGION}:${ACCOUNT}:accesspoint/${ap}"
    printf 'probe\n' >/tmp/ap-probe.txt
    if aws s3api put-object --bucket "$ARN" --key ap-probe.txt --body /tmp/ap-probe.txt >/dev/null \
      && aws s3api get-object --bucket "$ARN" --key ap-probe.txt /tmp/ap-probe.out >/dev/null \
      && aws s3api delete-object --bucket "$ARN" --key ap-probe.txt >/dev/null; then
      echo "    OK: $ap"
    else
      echo "    FAILED: $ap"
      AP_FAILED="true"
    fi
  done
  rm -f /tmp/ap-probe.txt /tmp/ap-probe.out
  [ "${AP_FAILED:-false}" = "false" ] || exit 1
fi
echo "==> done"
