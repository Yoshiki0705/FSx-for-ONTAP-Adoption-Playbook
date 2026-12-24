#!/usr/bin/env bash
# Configures what CloudFormation does not create: AD users and groups, SMB shares on both services,
# share access, SMB encryption and Multichannel, and the FSLogix NTFS ACLs. Runs every step on Mgmt01
# through SSM Run Command and stops at the first failure. Every step is safe to re-run.
#   scripts/post-deploy.sh           # steps 10-61 (everything that needs no RDS SAL subscription)
#   scripts/post-deploy.sh 30 35     # only the named steps
# Steps 70 and 80 (session hosts) need the RD Licensing server from docs/rds-sal-setup.md first, so the
# default run stops before them: scripts/post-deploy.sh 70; (after the reboot) 70; then 80.
# Then run the checks: scripts/run-on.sh Rdsh01 scripts/remote/checks/z1-z3-smb-security.ps1
# shellcheck source=lib/common.sh disable=SC1091
. "$(dirname "$0")/lib/common.sh"

SELECTED=" $* "
for f in "$ROOT"/scripts/remote/setup/[0-9][0-9]-*.ps1; do
  step=$(basename "$f" | cut -c1-2)
  if [ "$SELECTED" != "  " ]; then case "$SELECTED" in *" $step "*) ;; *) continue ;; esac
  elif [ "$step" -ge 70 ]; then continue; fi
  # "# runs-on: Dfsn01 Dfsn02" in a script picks the instances; the default is Mgmt01.
  targets=$(sed -n 's/^# runs-on: *//p' "$f" | head -1); targets=${targets:-Mgmt01}
  for t in $targets; do
    echo "step $step: $(basename "$f") on $t"
    if ! ssm_run "$t" "$f" "$ROOT/results/logs/build/post-deploy-$(basename "$f" .ps1)-$t-$(date -u +%Y%m%dT%H%M%SZ).log"; then
      echo "step $step failed on $t. Read the log above, fix the cause, then: scripts/post-deploy.sh $step" >&2
      exit 1
    fi
  done
done
echo "post-deploy finished. Clients keep their SMB sessions; sign out or reboot them before testing."
