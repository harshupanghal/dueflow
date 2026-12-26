"""Turn the settings kept in AWS Parameter Store into the .env file Docker Compose reads.

    aws ssm get-parameters-by-path --path /dueflow/production --with-decryption | python3 write_env.py

Standard library only: it runs on the server, outside the app's container. It never prints a value
in an error, because errors end in the release log, which anyone can read.
"""

import json
import re
import sys

REQUIRED = ("DOMAIN", "POSTGRES_PASSWORD", "SESSION_SECRET", "FILE_KEY_CURRENT")
NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def env_file(answer: str) -> str:
    settings = {p["Name"].rsplit("/", 1)[1]: p["Value"] for p in json.loads(answer)["Parameters"]}
    if missing := [name for name in REQUIRED if not settings.get(name)]:
        raise ValueError(f"missing in Parameter Store: {', '.join(missing)}")
    if f"FILE_KEY_{settings['FILE_KEY_CURRENT']}" not in settings:
        raise ValueError("FILE_KEY_CURRENT names a key that is not in Parameter Store")
    for name, value in settings.items():
        # Between single quotes Compose takes a value as it is, so only these could break out.
        if not NAME.fullmatch(name) or any(c in value for c in "'\n\r"):
            raise ValueError(f"{name} has a character that cannot be used")
    return "".join(f"{name}='{settings[name]}'\n" for name in sorted(settings))


if __name__ == "__main__":
    try:
        sys.stdout.write(env_file(sys.stdin.read()))
    except (ValueError, KeyError) as exc:
        reason = (
            "the answer from Parameter Store is not readable" if isinstance(exc, KeyError) else exc
        )
        sys.exit(f"settings: {reason}")
