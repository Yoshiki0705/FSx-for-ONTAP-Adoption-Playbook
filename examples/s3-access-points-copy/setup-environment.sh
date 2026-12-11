#!/usr/bin/env bash
#
# Create the two secrets (if missing) and deploy the CloudFormation stack.
#
# The two secrets, both JSON {"username": ..., "password": ...} with a 24-character random password:
#   <NamePrefix>-fsx-ontap-fsxadmin-credentials   the file system's fsxadmin user (the template sets the file
#                                             system password from it; ontap-setup.py logs in with it)
#   <NamePrefix>-smb-local-user                   the local SMB user smbtest that ontap-setup.py creates on the SVM
#
# With --existing-file-system-id the stack puts its SVM on that file system and creates none. The
# fsxadmin secret is then not created: --fsxadmin-secret must name an existing secret that already holds
# that file system's fsxadmin password, and nothing here reads or changes the password.
#
# With --existing-svm-id as well, the volumes go in that SVM and no SMB secret is created (setup-ontap.sh
# then configures no SMB on the SVM). With --existing-volume-id as well, the stack creates only one S3
# Access Point on that volume, as --access-point-user-type and --access-point-user-name (both required).
#
# Next step: setup-ontap.sh, with the same --region, --stack-name and --name-prefix. Last step: teardown.sh.
#
# Requires: aws, python3. Passwords are generated locally, written to Secrets Manager through a
# file with mode 0600, and never printed.
set -euo pipefail

STACK_NAME="s3ap-copy-test"
NAME_PREFIX="copytest"
VPC_ID=""
SUBNET_ID=""
REGION="${AWS_REGION:-${AWS_DEFAULT_REGION:-}}"
EXISTING_FS=""
EXISTING_SVM=""
EXISTING_VOL=""
AP_USER_TYPE=""
AP_USER_NAME=""
AP_ORIGIN="Internet"
FSX_SECRET=""
EXTRA_PARAMS=()

usage() {
  cat <<'USAGE'
Usage: setup-environment.sh --vpc-id vpc-... --subnet-id subnet-... [options]
  --stack-name NAME      CloudFormation stack name. Default: s3ap-copy-test
  --name-prefix PREFIX   Prefix for names and secrets. Default: copytest
  --region REGION        Default: AWS_REGION or AWS_DEFAULT_REGION
  --param KEY=VALUE      Extra template parameter (repeatable), for example
                         --param ThroughputCapacity=256 --param CreateDataSync=false
  --existing-file-system-id fs-...
                         Put the SVM on this existing file system instead of creating one. Needs
                         --fsxadmin-secret, a free SVM slot, and security groups on the file system
                         that already allow the client (see the README)
  --fsxadmin-secret NAME Existing secret {"username":"fsxadmin","password":...} for that file system
  --existing-svm-id svm-...
                         Use this SVM of the existing file system instead of creating one. No SMB
                         server, local user, share or name mapping is created on it
  --existing-volume-id fsvol-...
                         Create only one S3 Access Point on this volume of the existing SVM. Needs
                         --access-point-user-type and --access-point-user-name
  --access-point-user-type UNIX|WINDOWS
  --access-point-user-name NAME
                         The one file system user every request through the access point runs as.
                         Required with --existing-volume-id; with --existing-svm-id alone, WINDOWS
                         and a user of the SVM's SMB server also create the NTFS-volume access point
  --access-point-network-origin Internet|VPC
                         For --existing-volume-id. Default Internet. Fixed at creation
Creates, if they do not exist:
  <NamePrefix>-fsx-ontap-fsxadmin-credentials   {"username":"fsxadmin","password":...} (new file system only)
  <NamePrefix>-smb-local-user                   {"username":"smbtest","password":...}
An existing secret with that name is reused and its value is not checked. Pass the same --region,
--stack-name and --name-prefix to setup-ontap.sh and teardown.sh when they differ from the defaults.
USAGE
}

while [ $# -gt 0 ]; do
  case "$1" in
    --stack-name) STACK_NAME="$2"; shift 2 ;;
    --name-prefix) NAME_PREFIX="$2"; shift 2 ;;
    --vpc-id) VPC_ID="$2"; shift 2 ;;
    --subnet-id) SUBNET_ID="$2"; shift 2 ;;
    --region) REGION="$2"; shift 2 ;;
    --param) EXTRA_PARAMS+=("$2"); shift 2 ;;
    --existing-file-system-id) EXISTING_FS="$2"; shift 2 ;;
    --fsxadmin-secret) FSX_SECRET="$2"; shift 2 ;;
    --existing-svm-id) EXISTING_SVM="$2"; shift 2 ;;
    --existing-volume-id) EXISTING_VOL="$2"; shift 2 ;;
    --access-point-user-type) AP_USER_TYPE="$2"; shift 2 ;;
    --access-point-user-name) AP_USER_NAME="$2"; shift 2 ;;
    --access-point-network-origin) AP_ORIGIN="$2"; shift 2 ;;
    -h | --help) usage; exit 0 ;;
    *) echo "unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
done
[ -n "$VPC_ID" ] && [ -n "$SUBNET_ID" ] && [ -n "$REGION" ] || { usage >&2; exit 2; }
export AWS_DEFAULT_REGION="$REGION" AWS_PAGER=""
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [ -n "$EXISTING_FS" ]; then
  [ -n "$FSX_SECRET" ] || { echo "--existing-file-system-id needs --fsxadmin-secret" >&2; exit 2; }
  aws secretsmanager describe-secret --secret-id "$FSX_SECRET" >/dev/null \
    || { echo "secret $FSX_SECRET not found; it must already hold the fsxadmin password of $EXISTING_FS" >&2; exit 2; }
  [ "$(aws fsx describe-file-systems --file-system-ids "$EXISTING_FS" --query 'FileSystems[0].VpcId' --output text)" = "$VPC_ID" ] \
    || { echo "file system $EXISTING_FS is not in $VPC_ID" >&2; exit 2; }
else
  FSX_SECRET="${FSX_SECRET:-${NAME_PREFIX}-fsx-ontap-fsxadmin-credentials}"
fi
if [ -n "$EXISTING_SVM" ]; then
  [ -n "$EXISTING_FS" ] || { echo "--existing-svm-id needs --existing-file-system-id" >&2; exit 2; }
  [ "$(aws fsx describe-storage-virtual-machines --storage-virtual-machine-ids "$EXISTING_SVM" \
    --query 'StorageVirtualMachines[0].FileSystemId' --output text)" = "$EXISTING_FS" ] \
    || { echo "SVM $EXISTING_SVM is not on $EXISTING_FS" >&2; exit 2; }
fi
if [ -n "$EXISTING_VOL" ]; then
  [ -n "$EXISTING_SVM" ] || { echo "--existing-volume-id needs --existing-svm-id" >&2; exit 2; }
  case "$AP_USER_TYPE" in UNIX | WINDOWS) ;; *)
    echo "--existing-volume-id needs --access-point-user-type UNIX or WINDOWS" >&2; exit 2 ;;
  esac
  [ -n "$AP_USER_NAME" ] || { echo "--existing-volume-id needs --access-point-user-name" >&2; exit 2; }
  [ "$(aws fsx describe-volumes --volume-ids "$EXISTING_VOL" \
    --query 'Volumes[0].OntapConfiguration.StorageVirtualMachineId' --output text)" = "$EXISTING_SVM" ] \
    || { echo "volume $EXISTING_VOL is not in $EXISTING_SVM" >&2; exit 2; }
fi
SMB_SECRET="${NAME_PREFIX}-smb-local-user"

ensure_secret() { # name username description
  local name="$1" user="$2" desc="$3" tmp
  if aws secretsmanager describe-secret --secret-id "$name" >/dev/null 2>&1; then
    echo "==> secret exists: $name"
    return
  fi
  tmp="$(mktemp)"
  chmod 600 "$tmp"
  python3 - "$user" >"$tmp" <<'PY'
import json
import secrets
import string
import sys

alphabet = string.ascii_letters + string.digits
# One of each class first, so the value meets the Amazon FSx and ONTAP complexity rules.
chars = [secrets.choice(string.ascii_lowercase), secrets.choice(string.ascii_uppercase), secrets.choice(string.digits)]
chars += [secrets.choice(alphabet) for _ in range(21)]
secrets.SystemRandom().shuffle(chars)
print(json.dumps({"username": sys.argv[1], "password": "".join(chars)}))
PY
  aws secretsmanager create-secret --name "$name" --description "$desc" \
    --secret-string "file://$tmp" --tags Key=Purpose,Value=s3ap-copy-test >/dev/null
  rm -f "$tmp"
  echo "==> created secret: $name"
}

if [ -z "$EXISTING_FS" ]; then
  ensure_secret "$FSX_SECRET" fsxadmin "fsxadmin for the disposable S3 Access Points copy-test file system. Delete with the environment."
else
  echo "==> using existing secret $FSX_SECRET for $EXISTING_FS (not created, not changed)"
fi
if [ -z "$EXISTING_SVM" ]; then
  ensure_secret "$SMB_SECRET" smbtest "Local SMB user smbtest on the copy-test SVM. Delete with the environment."
fi

[ -n "$EXISTING_SVM" ] && EXTRA_PARAMS+=("ExistingSvmId=$EXISTING_SVM")
[ -n "$EXISTING_VOL" ] && EXTRA_PARAMS+=("ExistingVolumeId=$EXISTING_VOL" "AccessPointNetworkOrigin=$AP_ORIGIN")
[ -n "$AP_USER_TYPE" ] && EXTRA_PARAMS+=("AccessPointUserType=$AP_USER_TYPE")
[ -n "$AP_USER_NAME" ] && EXTRA_PARAMS+=("AccessPointUserName=$AP_USER_NAME")
if [ -n "$EXISTING_FS" ]; then
  EXTRA_PARAMS+=("ExistingFileSystemId=$EXISTING_FS")
  echo "==> deploying stack $STACK_NAME in $REGION on existing file system $EXISTING_FS"
else
  echo "==> deploying stack $STACK_NAME in $REGION (the file system takes about 20 to 30 minutes)"
fi
aws cloudformation deploy \
  --stack-name "$STACK_NAME" \
  --template-file "$HERE/fsxontap-s3ap-copy-test.yaml" \
  --capabilities CAPABILITY_IAM \
  --no-fail-on-empty-changeset \
  --parameter-overrides \
    "NamePrefix=$NAME_PREFIX" "VpcId=$VPC_ID" "SubnetId=$SUBNET_ID" \
    "FsxAdminSecretName=$FSX_SECRET" ${EXTRA_PARAMS[@]+"${EXTRA_PARAMS[@]}"}

FS_ID="$(aws cloudformation describe-stacks --stack-name "$STACK_NAME" \
  --query "Stacks[0].Outputs[?OutputKey=='FileSystemId'].OutputValue" --output text)"
[ -z "$EXISTING_FS" ] && aws secretsmanager tag-resource --secret-id "$FSX_SECRET" --tags "Key=FileSystemId,Value=$FS_ID" >/dev/null
[ -z "$EXISTING_SVM" ] && aws secretsmanager tag-resource --secret-id "$SMB_SECRET" --tags "Key=FileSystemId,Value=$FS_ID" >/dev/null
echo "==> file system $FS_ID. Next: setup-ontap.sh --stack-name $STACK_NAME --name-prefix $NAME_PREFIX"
