#!/usr/bin/env bash
# Puts the passwords and keys in AWS Parameter Store, encrypted:  bash put-secrets.sh
# Makes the ones nobody needs to know, asks for the others without showing them, and never replaces
# one that is there. To change one: bash put-secrets.sh SMTP_PASSWORD
set -euo pipefail
export AWS_REGION="${AWS_REGION:-ap-south-1}"
path=/dueflow/production

there() { aws ssm get-parameter --name "$path/$1" >/dev/null 2>&1; }

# The value goes through a pipe, so it is never visible in the list of running programs.
put() { # name, value, overwrite
  printf '%s' "$2" | NAME="$path/$1" OVERWRITE="$3" python3 -c '
import json, os, sys
value = sys.stdin.read()
if not value or any(c in value for c in "\x27\n\r"):
    sys.exit("The value is empty or has a character that cannot be used.")
print(json.dumps({"Name": os.environ["NAME"], "Value": value, "Type": "SecureString",
                  "Overwrite": os.environ["OVERWRITE"] == "yes"}))' |
    aws ssm put-parameter --cli-input-json file:///dev/stdin >/dev/null
  echo "$1 saved."
}

make() { if there "$1"; then echo "$1 is there already."; else put "$1" "$2" no; fi; }

ask() { # name, question
  local value
  if there "$1"; then echo "$1 is there already."; return; fi
  read -rsp "$2 (not shown; Enter to skip): " value; echo
  if [ -n "$value" ]; then put "$1" "$value" no; else echo "$1 skipped."; fi
}

aws sts get-caller-identity >/dev/null || { echo "Sign in to AWS first: aws login" >&2; exit 1; }

case "${1:-}" in
  "")
    make POSTGRES_PASSWORD "$(python3 -c 'import secrets; print(secrets.token_hex(24))')"
    make SESSION_SECRET "$(python3 -c 'import secrets, base64; print(base64.b64encode(secrets.token_bytes(32)).decode())')"
    make FILE_KEY_k1 "$(python3 -c 'import secrets, base64; print(base64.b64encode(secrets.token_bytes(32)).decode())')"
    ask SMTP_PASSWORD "Gmail App Password"
    ask AI_API_KEY "AI key"
    ;;
  SMTP_PASSWORD | AI_API_KEY | SESSION_SECRET)
    read -rsp "New $1 (not shown): " value; echo
    put "$1" "$value" yes
    echo "It takes effect at the next release."
    ;;
  *) echo "Change only SMTP_PASSWORD, AI_API_KEY or SESSION_SECRET here: see docs/deploy-aws.md." >&2; exit 1 ;;
esac
