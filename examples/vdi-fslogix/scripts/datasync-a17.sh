#!/usr/bin/env bash
# A-17. AWS DataSync from FSx for Windows (home1\a17src) to FSx for ONTAP (home1\a17-<flag>), one task per
# SecurityDescriptorCopyFlags value. No agent: DataSync reaches both file systems through ENIs it creates
# in the preferred subnet, with the ClientSg security group (the file system security group accepts ClientSg).
#   scripts/datasync-a17.sh create   # 4 locations + 3 tasks, tagged Project and Prefix
#   scripts/datasync-a17.sh run      # runs the 3 tasks one after another and prints each result
#   scripts/datasync-a17.sh delete   # deletes the tasks and locations tagged with this Prefix
# The location user is the directory Admin (a member of the AWS Managed Microsoft AD group delegated to administer the file systems, which step 45 also
# put into the SVM's BUILTIN\Administrators). Its password goes from Secrets Manager into a 0600 temporary
# file read by the AWS CLI, and is never printed. Charges: per GB transferred (a few MB here).
# The SMB version is AUTOMATIC: with SMB3 every task failed with mount error(95) against the SVM (F-018).
# shellcheck source=lib/common.sh disable=SC1091
. "$(dirname "$0")/lib/common.sh"

FLAGS="NONE OWNER_DACL OWNER_DACL_SACL"
STATE="$ROOT/results/logs/a/datasync-a17-arns.txt"
# shellcheck disable=SC2054 # commas belong to the AWS CLI shorthand, not array separators
TAGS=(Key=Project,Value="$TAG_PROJECT" Key=Prefix,Value="$PREFIX" Key=Teardown,Value=required)

lower() { printf '%s' "$1" | tr '[:upper:]' '[:lower:]'; }

with_smb_json() { # with_smb_json <file> <python body>: writes JSON with the SMB credentials to <file>
  local f="$1" body="$2" pw
  umask 077
  pw=$(aws secretsmanager get-secret-value --secret-id "$PREFIX/directory-admin" --query SecretString --output text)
  PW_JSON="$pw" DOMAIN="$(out 02-directory DomainName)" python3 -c "$body" > "$f"
}

create() {
  local acct win_fs ontap_fs svm_id win_arn svm_arn sg_arn tmp loc_src loc t
  acct=$(aws sts get-caller-identity --query Account --output text)
  win_fs=$(out 04-fsx-windows FileSystemId); ontap_fs=$(out 03-fsx-ontap FileSystemId); svm_id=$(out 03b-ontap-svm SvmId)
  win_arn="arn:aws:fsx:$REGION:$acct:file-system/$win_fs"
  svm_arn="arn:aws:fsx:$REGION:$acct:storage-virtual-machine/$ontap_fs/$svm_id"
  sg_arn="arn:aws:ec2:$REGION:$acct:security-group/$(out 01-network ClientSgId)"
  tmp=$(mktemp -d); trap 'rm -rf "$tmp"' RETURN
  with_smb_json "$tmp/src.json" "
import json,os
pw=json.loads(os.environ['PW_JSON'])['password']
print(json.dumps({'FsxFilesystemArn':'$win_arn','SecurityGroupArns':['$sg_arn'],'Subdirectory':'/home1/a17src',
  'User':'Admin','Domain':os.environ['DOMAIN'],'Password':pw}))"
  loc_src=$(aws datasync create-location-fsx-windows --cli-input-json "file://$tmp/src.json" --tags "${TAGS[@]}" --query LocationArn --output text)
  echo "source $loc_src" > "$STATE"
  for t in $FLAGS; do
    with_smb_json "$tmp/dst.json" "
import json,os
pw=json.loads(os.environ['PW_JSON'])['password']
print(json.dumps({'StorageVirtualMachineArn':'$svm_arn','SecurityGroupArns':['$sg_arn'],'Subdirectory':'/home1/a17-$(lower "$t")',
  'Protocol':{'SMB':{'User':'Admin','Domain':os.environ['DOMAIN'],'Password':pw,'MountOptions':{'Version':'AUTOMATIC'}}}}))"
    loc=$(aws datasync create-location-fsx-ontap --cli-input-json "file://$tmp/dst.json" --tags "${TAGS[@]}" --query LocationArn --output text)
    task=$(aws datasync create-task --name "$PREFIX-a17-$(lower "$t")" --source-location-arn "$loc_src" --destination-location-arn "$loc" \
      --options "VerifyMode=ONLY_FILES_TRANSFERRED,OverwriteMode=ALWAYS,PreserveDeletedFiles=PRESERVE,TransferMode=ALL,PosixPermissions=NONE,Uid=NONE,Gid=NONE,SecurityDescriptorCopyFlags=$t,LogLevel=OFF" \
      --tags "${TAGS[@]}" --query TaskArn --output text)
    echo "$t $loc $task" >> "$STATE"
    echo "created: $t task=${task##*/}"
  done
}

run() {
  local t loc task ex st
  while read -r t loc task <&3; do
    [ "$t" = "source" ] && continue
    ex=$(aws datasync start-task-execution --task-arn "$task" --query TaskExecutionArn --output text)
    while :; do
      sleep 15
      st=$(aws datasync describe-task-execution --task-execution-arn "$ex" --query Status --output text)
      case "$st" in SUCCESS|ERROR) break ;; esac
    done
    aws datasync describe-task-execution --task-execution-arn "$ex" --output json \
      --query '{flag:Options.SecurityDescriptorCopyFlags,status:Status,files:FilesTransferred,verified:FilesVerified,bytes:BytesTransferred,start:StartTime,result:Result}' \
      | python3 -c 'import json,sys; d=json.load(sys.stdin); print(json.dumps(d, default=str))' | sed "s/^/$t: /"
  done 3< "$STATE"
}

delete() {
  local arn
  for arn in $(aws resourcegroupstaggingapi get-resources --tag-filters "Key=Prefix,Values=$PREFIX" \
                 --resource-type-filters datasync:task --query 'ResourceTagMappingList[].ResourceARN' --output text); do
    aws datasync delete-task --task-arn "$arn" && echo "deleted task ${arn##*/}"
  done
  for arn in $(aws resourcegroupstaggingapi get-resources --tag-filters "Key=Prefix,Values=$PREFIX" \
                 --resource-type-filters datasync:location --query 'ResourceTagMappingList[].ResourceARN' --output text); do
    aws datasync delete-location --location-arn "$arn" && echo "deleted location ${arn##*/}"
  done
}

case "${1:-}" in create) create ;; run) run ;; delete) delete ;; *) sed -n '2,10p' "$0"; exit 2 ;; esac
