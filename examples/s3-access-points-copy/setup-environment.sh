#!/usr/bin/env bash
#
# Create the two secrets (if missing) and deploy the CloudFormation stack.
#
# The two secrets, both JSON {"username": ..., "password": ...} with a 24-character random password:
#   <NamePrefix>-fsx-ontap-fsxadmin-credentials   the file system's fsxadmin user (the template sets the file
#                                             system password from it; ontap-setup.py logs in with it)
#   <NamePrefix>-smb-local-user                   the local SMB user smbtest that ontap-setup.py creates on the SVM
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
EXTRA_PARAMS=()

usage() {
  cat <<'USAGE'
Usage: setup-environment.sh --vpc-id vpc-... --subnet-id subnet-... [options]
  --stack-name NAME      CloudFormation stack name. Default: s3ap-copy-test
  --name-prefix PREFIX   Prefix for names and secrets. Default: copytest
  --region REGION        Default: AWS_REGION or AWS_DEFAULT_REGION
  --param KEY=VALUE      Extra template parameter (repeatable), for example
                         --param ThroughputCapacity=256 --param CreateDataSync=false
Creates, if they do not exist:
  <NamePrefix>-fsx-ontap-fsxadmin-credentials   {"username":"fsxadmin","password":...}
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
    -h | --help) usage; exit 0 ;;
    *) echo "unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
done
[ -n "$VPC_ID" ] && [ -n "$SUBNET_ID" ] && [ -n "$REGION" ] || { usage >&2; exit 2; }
export AWS_DEFAULT_REGION="$REGION" AWS_PAGER=""
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

FSX_SECRET="${NAME_PREFIX}-fsx-ontap-fsxadmin-credentials"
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

ensure_secret "$FSX_SECRET" fsxadmin "fsxadmin for the disposable S3 Access Points copy-test file system. Delete with the environment."
ensure_secret "$SMB_SECRET" smbtest "Local SMB user smbtest on the copy-test SVM. Delete with the environment."

echo "==> deploying stack $STACK_NAME in $REGION (the file system takes about 20 to 30 minutes)"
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
aws secretsmanager tag-resource --secret-id "$FSX_SECRET" --tags "Key=FileSystemId,Value=$FS_ID" >/dev/null
aws secretsmanager tag-resource --secret-id "$SMB_SECRET" --tags "Key=FileSystemId,Value=$FS_ID" >/dev/null
echo "==> file system $FS_ID. Next: setup-ontap.sh --stack-name $STACK_NAME --name-prefix $NAME_PREFIX"
