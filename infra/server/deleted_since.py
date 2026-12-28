"""Which documents were deleted after a backup was made, from S3's list of versions.

    aws s3api list-object-versions --bucket <bucket> | python3 deleted_since.py 20261228T210000Z

Prints "<name> <version>" for each: the version to bring back. Standard library only, as
write_env.py. A document is never changed under its name, so its newest version is the document.
"""

import json
import re
import sys
from datetime import UTC, datetime

SAFE = re.compile(r"[A-Za-z0-9._/-]+")


def deleted_since(answer: str, backup: str) -> list[tuple[str, str]]:
    made = datetime.strptime(backup, "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)
    listed = json.loads(answer or "{}")
    gone = {
        marker["Key"]
        for marker in listed.get("DeleteMarkers") or []
        if marker["IsLatest"] and datetime.fromisoformat(marker["LastModified"]) >= made
    }
    newest: dict[str, tuple[datetime, str]] = {}
    for version in listed.get("Versions") or []:
        name, at = version["Key"], datetime.fromisoformat(version["LastModified"])
        if name in gone and (name not in newest or at > newest[name][0]):
            newest[name] = (at, version["VersionId"])
    if any(not SAFE.fullmatch(name) for name in newest):
        raise ValueError("a name in the bucket is not one of ours")
    return sorted((name, version) for name, (_, version) in newest.items())


if __name__ == "__main__":
    for found in deleted_since(sys.stdin.read(), sys.argv[1]):
        print(*found)
