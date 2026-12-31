#!/usr/bin/env bash
# Print the facts an agent answer must match, taken straight from the FSx for ONTAP and CloudWatch APIs.
# Usage: REGION=ap-northeast-1 ./ground-truth.sh fs-0123456789abcdef0
# shellcheck disable=SC2016  # backticks are JMESPath literals, not command substitution
set -euo pipefail
REGION="${REGION:-ap-northeast-1}"; FS="${1:?file system id}"
q() { aws fsx "$@" --region "$REGION" --output text; }
echo "name:        $(q describe-file-systems --file-system-ids "$FS" --query 'FileSystems[0].Tags[?Key==`Name`].Value|[0]')"
echo "deployment:  $(q describe-file-systems --file-system-ids "$FS" --query 'FileSystems[0].OntapConfiguration.DeploymentType')"
echo "capacity:    $(q describe-file-systems --file-system-ids "$FS" --query 'FileSystems[0].[StorageCapacity,OntapConfiguration.ThroughputCapacity]')"
# --query length(...) runs once per page, so count the items instead.
echo "volumes:     $(q describe-volumes --filters Name=file-system-id,Values="$FS" --query 'Volumes[].VolumeId' | wc -w | tr -d ' ')"
echo "svms:        $(q describe-storage-virtual-machines --filters Name=file-system-id,Values="$FS" --query 'StorageVirtualMachines[].StorageVirtualMachineId' | wc -w | tr -d ' ')"
echo "-- volumes not CREATED"
q describe-volumes --filters Name=file-system-id,Values="$FS" \
  --query 'Volumes[?Lifecycle!=`CREATED`].[VolumeId,Name,Lifecycle,LifecycleTransitionReason.Message]'
echo "-- SVMs: lifecycle and Active Directory status"
q describe-storage-virtual-machines --filters Name=file-system-id,Values="$FS" \
  --query 'StorageVirtualMachines[].[Name,Lifecycle,ActiveDirectoryConfiguration.NetBiosName,LifecycleTransitionReason.Message]'
echo "-- CloudWatch alarms mentioning the file system"
aws cloudwatch describe-alarms --region "$REGION" --output text \
  --query "MetricAlarms[?Dimensions[?Value=='${FS}']].AlarmName" | wc -w | tr -d ' '
