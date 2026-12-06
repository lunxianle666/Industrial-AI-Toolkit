"""Checksum and transaction support for project-scoped installs."""
import contextlib
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import shutil
import tempfile
import zipfile

INDEX = "manifests/files.json"
STATE = "state.json"
RELEASE_ID = re.compile(r"[a-f0-9]{64}")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def dump(data):
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def atomic_json(path, data):
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=".pending-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(dump(data))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def link(path):
    return path.is_symlink() or path.is_junction()


def safe_name(name):
    path = PurePosixPath(name)
    if (name != path.as_posix() or not path.parts or path.is_absolute()
            or any(part in {".", ".."} or part.endswith((" ", ".")) or PureWindowsPath(part).is_reserved()
                   or any(c in part for c in '\\:<>|?*"') or any(ord(c) < 32 for c in part)
                   for part in path.parts)):
        raise ValueError("Invalid relative file name")
    return path


def file_map(base, excluded=()):
    files = {}
    seen = set()
    if link(base):
        raise ValueError("Linked payload directory")
    for path in base.rglob("*"):
        name = path.relative_to(base).as_posix()
        safe_name(name)
        if link(path) or name.casefold() in seen:
            raise ValueError("Linked or case-colliding payload entry")
        seen.add(name.casefold())
        if path.is_file() and name not in excluded:
            files[name] = {"size":path.stat().st_size, "sha256":digest(path)}
    return files


def check_payload(source):
    actual = file_map(source, {INDEX})
    manifest = read_json(source / INDEX)
    if manifest.get("schema") != 1 or actual != manifest["files"]:
        raise ValueError("Payload checksum or membership mismatch")
    return digest(source / INDEX)


def get_modules(payload):
    return read_json(payload / "manifests/modules.json")["modules"]


def release_path(home, identifier):
    if not isinstance(identifier, str) or not RELEASE_ID.fullmatch(identifier):
        raise ValueError("Invalid release identifier")
    path = home / "releases" / identifier
    if any(link(p) for p in (home, path.parent, path)):
        raise ValueError("Linked installation or release")
    return path


def read_state(home):
    path = home / STATE
    if link(home) or link(path) or not path.is_file():
        raise ValueError("Managed installation state is missing or linked")
    state = read_json(path)
    if state["schema"] != 1:
        raise ValueError("Unsupported installation state")
    return state


@contextlib.contextmanager
def write_lock(home):
    if link(home) or link(home / ".lock"):
        raise ValueError("Linked installation or lock")
    home.mkdir(parents=True, exist_ok=True)
    with (home / ".lock").open("ab+") as stream:
        import msvcrt
        if stream.tell() == 0:
            stream.write(b"\n")
            stream.flush()
        stream.seek(0)
        msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        yield


def log(home, op, status, release=None):
    record = {"utc":datetime.now(timezone.utc).isoformat(),"operation":op,"status":status,"release":release}
    logfile = home / "events.jsonl"
    if not link(logfile):
        with contextlib.suppress(OSError):
            with logfile.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(record) + "\n")
    return record


def install(home, source, enabled, operation):
    if home.resolve().is_relative_to(source.resolve()):
        raise ValueError("Choose an installation directory outside the source payload")
    identifier = check_payload(source)
    modules = get_modules(source)
    with write_lock(home):
        if (home / STATE).exists():
            state = read_state(home)
        elif any(p.name not in {".lock", "releases", "events.jsonl"} for p in home.iterdir()):
            raise ValueError("Choose an empty or managed install directory")
        else:
            state = {"schema":1,"current":None,"previous":None}
        current = state["current"]
        if operation == "update" and not current:
            raise ValueError("Update requires an active installation")
        names = set((current or {}).get("enabled", ["catalog","nc-offline"]))
        names = (names & set(modules)) | set(enabled)
        if names - set(modules):
            raise ValueError("Unknown module")
        next_state = {"release":identifier,"enabled":sorted(names)}
        destination = release_path(home, identifier)
        destination.parent.mkdir(exist_ok=True)
        if destination.exists():
            if check_payload(destination) != identifier:
                raise ValueError("Cached release failed verification")
        else:
            with tempfile.TemporaryDirectory(dir=destination.parent, prefix=".stage-") as temp:
                staged = Path(temp) / "payload"
                shutil.copytree(source, staged, symlinks=True)
                if check_payload(staged) != identifier:
                    raise ValueError("Staged release failed verification")
                staged.rename(destination)
        if current == next_state:
            return log(home, operation, "UNCHANGED", identifier)
        atomic_json(home / STATE, dict(state, previous=current, current=next_state))
        return log(home, operation, "PASS", identifier)


def change(home, operation, module=None, action=None):
    with write_lock(home):
        state = read_state(home)
        current = state["current"]
        if operation == "uninstall":
            if current is None:
                return log(home, operation, "UNCHANGED")
            state.update(current=None, previous=current)
        elif operation == "rollback":
            previous = state["previous"]
            if previous == current:
                raise ValueError("No previous state")
            if previous and check_payload(release_path(home, previous["release"])) != previous["release"]:
                raise ValueError("Previous release failed verification")
            state.update(current=previous, previous=current)
        else:
            if not current:
                raise ValueError("Install the toolkit first")
            if module == "catalog" or module not in get_modules(release_path(home,current["release"])):
                raise ValueError("Required or unknown module")
            enabled = set(current["enabled"])
            (enabled.add if action == "enable" else enabled.discard)(module)
            next_state = dict(current, enabled=sorted(enabled))
            if current == next_state:
                return log(home, operation, "UNCHANGED", current["release"])
            state.update(current=next_state, previous=current)
        atomic_json(home / STATE, state)
        return log(home, operation, "PASS", (state["current"] or {}).get("release"))


def backup(home, archive):
    if archive.resolve().is_relative_to(home.resolve()):
        raise ValueError("Choose a backup path outside the installation")
    with write_lock(home):
        state = read_state(home)
        files = {STATE:{"size":(home / STATE).stat().st_size,"sha256":digest(home / STATE)}}
        ids = {row["release"] for row in (state["current"],state["previous"]) if row}
        for identifier in sorted(ids):
            source = release_path(home, identifier)
            if check_payload(source) != identifier:
                raise ValueError("Installed release failed backup verification")
            files.update({(source / n).relative_to(home).as_posix():r for n,r in file_map(source).items()})
        with tempfile.TemporaryDirectory(dir=archive.parent,prefix=".backup-") as temporary:
            fresh = Path(temporary) / "package.zip"
            with zipfile.ZipFile(fresh,"x",compression=zipfile.ZIP_DEFLATED) as zipped:
                for name in files:
                    zipped.write(home / name,name)
                zipped.writestr("backup-manifest.json",dump({"schema":1,"files":files}))
            with zipfile.ZipFile(fresh) as zipped:
                if zipped.testzip():
                    raise ValueError("Backup CRC check failed")
            os.link(fresh,archive)
    return {"status":"PASS","files":len(files),"sha256":digest(archive)}


def restore(home, archive):
    if home.exists() or link(home):
        raise ValueError("Choose a new restore directory")
    home.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(archive) as zipped, tempfile.TemporaryDirectory(dir=home.parent,prefix=".restore-") as temp:
        names = zipped.namelist()
        manifest = json.loads(zipped.read("backup-manifest.json"))
        files = manifest["files"]
        if (manifest["schema"] != 1 or set(names) != set(files) | {"backup-manifest.json"}
                or len({n.casefold() for n in names}) != len(names)):
            raise ValueError("Backup membership mismatch")
        stage = Path(temp) / "payload"
        stage.mkdir()
        for name, row in files.items():
            item = safe_name(name)
            if name != STATE and (len(item.parts) < 3 or item.parts[0] != "releases"
                                  or not RELEASE_ID.fullmatch(item.parts[1])):
                raise ValueError("Unmanaged backup member")
            target = stage.joinpath(*item.parts)
            if zipped.getinfo(name).file_size != row["size"]:
                raise ValueError("Backup member size mismatch")
            target.parent.mkdir(parents=True,exist_ok=True)
            with zipped.open(name) as src, target.open("xb") as dst:
                shutil.copyfileobj(src,dst)
            if digest(target) != row["sha256"]:
                raise ValueError("Backup member checksum mismatch")
        state = read_state(stage)
        for row in (state["current"],state["previous"]):
            if row and check_payload(release_path(stage,row["release"])) != row["release"]:
                raise ValueError("Restored release verification failed")
        stage.rename(home)
    return {"status":"PASS","files":len(files)}

