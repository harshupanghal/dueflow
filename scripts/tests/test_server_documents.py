"""Documents on the server (infra/server): access for the app, the move to S3, and bringing back.

The scripts run for real, with stand-ins for ``aws`` and ``docker`` that write down each call.
"""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

SERVER = Path(__file__).resolve().parents[2] / "infra" / "server"
STAND_IN = """#!/usr/bin/env bash
echo "$(basename "$0") $*" >>"$CALLS"
case "$(basename "$0") $*" in
  *"${FAILS:-nothing fails}"*) exit 1 ;;
  *get-parameters-by-path*) cat "$PARAMETERS" ;;
  *assume-role*) echo '{"Version": 1}' ;;
  *list-object-versions*) cat "$VERSIONS" ;;
  *"volume inspect"*) echo "$VOLUME" ;;
  *"s3 cp --only-show-errors s3://"*) gzip </dev/null >"${!#}" ;; # a backup is fetched
esac
"""


class Server:
    def __init__(self, home: Path) -> None:
        self.home, self.calls = home, home / "calls"
        tools, volume = home / "bin", home / "volume"
        (volume / "documents" / "ws1").mkdir(parents=True)
        tools.mkdir()
        for name in ("aws", "docker"):
            (tools / name).write_text(STAND_IN)
            (tools / name).chmod(0o755)
        (home / "server.conf").write_text(
            f"PATH='{tools}:{os.environ['PATH']}'\n"
            "AWS_REGION='ap-south-1'\nPARAMETER_PATH='/p'\nBACKUP_BUCKET='backups'\n"
        )
        self.env = {
            **os.environ,
            "DUEFLOW_HOME": str(home),
            "CALLS": str(self.calls),
            "VOLUME": str(volume),
            "PARAMETERS": str(home / "parameters.json"),
            "VERSIONS": str(home / "versions.json"),
            "CRON_FILE": str(home / "cron"),
            "APP_USER": str(os.getuid()),
        }
        self.settings(DOCUMENT_BUCKET="documents", DOCUMENT_ROLE_ARN="arn:role")

    def settings(self, **more: str) -> None:
        values = {
            "DOMAIN": "dueflow.example.org",
            "POSTGRES_PASSWORD": "made-up",  # pragma: allowlist secret
            "SESSION_SECRET": "made-up",  # pragma: allowlist secret
            "FILE_KEY_CURRENT": "k1",
            "FILE_KEY_k1": "made-up",  # pragma: allowlist secret
            **more,
        }
        listed = [{"Name": f"/p/{name}", "Value": value} for name, value in values.items()]
        (self.home / "parameters.json").write_text(json.dumps({"Parameters": listed}))

    def release(self, name: str, fails: str = "") -> subprocess.CompletedProcess[str]:
        folder = self.home / "releases" / name
        shutil.copytree(SERVER, folder, ignore=shutil.ignore_patterns("__pycache__"))
        self.calls.write_text("")
        return self.run(folder, "deploy.sh", "image", fails=fails)

    def run(
        self, folder: Path, script: str, *words: str, fails: str = "", answer: str = ""
    ) -> subprocess.CompletedProcess[str]:
        env = {**self.env, **({"FAILS": fails} if fails else {})}
        return subprocess.run(  # noqa: S603
            ["/bin/bash", str(folder / script), *words],
            env=env,
            input=answer,
            capture_output=True,
            text=True,
            check=False,
        )

    def order(self, *parts: str) -> list[int]:
        """Where each part first stands among the calls; fails when it was never called."""
        calls = self.calls.read_text().splitlines()
        return [next(n for n, call in enumerate(calls) if part in call) for part in parts]


@pytest.fixture()
def server(tmp_path: Path) -> Server:
    return Server(tmp_path)


START, CHECK = " up -d --remove-orphans", "app.documents.open_store"
COPY, MOVE = "aws s3 sync", "aws s3 mv"


def test_a_release_copies_starts_checks_and_only_then_empties_the_folder(server: Server) -> None:
    done = server.release("one")
    assert done.returncode == 0, done.stdout + done.stderr
    order = server.order("assume-role", COPY, START, CHECK, MOVE)
    assert order == sorted(order)
    access = server.home / "files-access" / "credentials.json"
    assert access.read_text() == '{"Version": 1}\n' and access.stat().st_mode & 0o777 == 0o400
    assert [p.name for p in access.parent.iterdir()] == ["credentials.json"]
    assert "files-access.sh" in (server.home / "cron").read_text()


def test_a_version_that_cannot_keep_documents_goes_back_and_moves_nothing(server: Server) -> None:
    assert server.release("one").returncode == 0
    failed = server.release("two", fails=CHECK)
    assert failed.returncode == 1 and "The previous version is live again." in failed.stdout
    assert MOVE not in server.calls.read_text()
    assert (server.home / "current").resolve().name == "one"


@pytest.mark.parametrize("fails", ["assume-role", COPY])
def test_an_unreachable_bucket_stops_the_release_before_it_changes_anything(
    server: Server, fails: str
) -> None:
    failed = server.release("one", fails=fails)
    assert failed.returncode == 1 and "Nothing was changed." in failed.stdout
    assert START not in server.calls.read_text()
    assert "arn:role" not in failed.stdout + failed.stderr


def test_access_that_cannot_be_renewed_raises_the_alarm_and_keeps_the_last_one(
    server: Server,
) -> None:
    server.release("one")
    server.calls.write_text("")
    assert server.run(server.home / "current", "files-access.sh").returncode == 0
    assert "DocumentsUnreachable --value 0" in server.calls.read_text()
    failed = server.run(server.home / "current", "files-access.sh", fails="assume-role")
    assert failed.returncode != 0
    assert "DocumentsUnreachable --value 1" in server.calls.read_text()
    assert [p.name for p in (server.home / "files-access").iterdir()] == ["credentials.json"]


def test_without_a_bucket_documents_stay_in_the_folder(server: Server) -> None:
    server.settings()
    assert server.release("one").returncode == 0
    calls = server.calls.read_text()
    assert START in calls and not any(part in calls for part in ("assume-role", COPY, MOVE))


def test_a_restore_brings_back_what_was_deleted_after_the_backup(server: Server) -> None:
    server.release("one")
    current = server.home / "current"

    def version(name: str, number: str, at: str, **more: object) -> dict[str, object]:
        return {"Key": name, "VersionId": number, "LastModified": f"2026-12-{at}+00:00", **more}

    listed = {
        "Versions": [
            version("ws/a.bin", "a1", "20T10:00:00"),
            version("ws/a.bin", "a2", "21T10:00:00"),
            version("ws/b.bin", "b1", "20T10:00:00"),
            version("ws/c.bin", "c1", "20T10:00:00"),
        ],
        "DeleteMarkers": [
            version("ws/a.bin", "a3", "26T10:00:00", IsLatest=True),
            version("ws/b.bin", "b2", "24T10:00:00", IsLatest=True),  # before the backup
            version("ws/c.bin", "c2", "26T10:00:00", IsLatest=False),  # there again
        ],
    }
    (server.home / "versions.json").write_text(json.dumps(listed))
    server.calls.write_text("")
    done = server.run(current, "restore.sh", "20261225T210000Z", answer="restore\n")
    assert done.returncode == 0, done.stdout + done.stderr
    copied = [c for c in server.calls.read_text().splitlines() if "copy-object" in c]
    assert len(copied) == 1 and "documents/ws/a.bin?versionId=a2" in copied[0]
    order = server.order("list-object-versions", "copy-object", MOVE)
    assert order == sorted(order)
