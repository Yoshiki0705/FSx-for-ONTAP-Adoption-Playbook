#!/usr/bin/env bash
# Creates the Secrets Manager secret that AWS License Manager needs to configure the managed RD Licensing
# server: name prefix license-manager-user-, keys "username" and "password" (License Manager user guide,
# "Administrative credentials secret"). The directory Admin of the AWS Managed Microsoft AD is used; its
# password is copied from <prefix>/directory-admin without being printed. Idempotent.
# shellcheck source=lib/common.sh disable=SC1091
. "$(dirname "$0")/lib/common.sh"
exec </dev/null
name="license-manager-user-$PREFIX-admin"
if aws secretsmanager describe-secret --secret-id "$name" >/dev/null 2>&1; then echo "exists: $name"; exit 0; fi
umask 077; tmp=$(mktemp); trap 'rm -f "$tmp"' EXIT
aws secretsmanager get-secret-value --secret-id "$PREFIX/directory-admin" --query SecretString --output text |
  python3 -c 'import json,sys; print(json.dumps({"username": "Admin", "password": json.load(sys.stdin)["password"]}))' > "$tmp"
aws secretsmanager create-secret --name "$name" --description "RD Licensing server administrative credentials for License Manager" \
  --tags "Key=Project,Value=$TAG_PROJECT" "Key=Prefix,Value=$PREFIX" "Key=Teardown,Value=required" \
  --secret-string "file://$tmp" --query Name --output text
