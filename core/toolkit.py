"""Project-scoped Industrial AI Toolkit entry."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import deploy

ROOT = Path(__file__).resolve().parents[1]
CONFIG = "configs/toolkit.example.json"


def home(args):
    base = Path("D:/") if Path("D:/").is_dir() else Path(os.environ["LOCALAPPDATA"])
    return args.home or base / "Industrial-AI-Toolkit"


def active(args):
    if not args.home:
        return ROOT, None
    row = deploy.read_state(args.home)["current"]
    if not row:
        raise ValueError("Installation detached. Use rollback or install.")
    return deploy.release_path(args.home,row["release"]), row


def require(row, module):
    if row and module not in row["enabled"]:
        raise ValueError("Required module is disabled")


def config(args, payload=ROOT):
    values = deploy.read_json(payload / CONFIG)
    overrides = deploy.read_json(args.config) if args.config else {}
    if not isinstance(overrides,dict) or set(overrides) - set(values) or any(
            value is not None and (not isinstance(value,str) or not Path(value).is_absolute())
            for value in overrides.values()):
        raise ValueError("Configuration accepts documented absolute paths or null")
    return values | overrides


def find_nx(settings, auto):
    if settings["nx_home"]:
        locations = [Path(settings["nx_home"])]
    elif auto:
        locations = [Path(os.environ[k]) for k in ("NX_HOME","UGII_BASE_DIR") if os.environ.get(k)]
        locations.extend(Path(drive) / folder for drive in ("D:/","C:/") for folder in
                         ("Program Files/Siemens/NX 12.0","UG-NX12","Siemens/NX12"))
    else:
        return None
    return next((p for p in locations if (p/"NXBIN/run_journal.exe").is_file()
                 and (p/"NXBIN/managed/NXOpen.dll").is_file()), None)


def nx_version(nx):
    if not nx:
        return None
    env = dict(os.environ, TOOLKIT_VERSION_FILE=str(nx/"NXBIN/run_journal.exe"))
    return subprocess.check_output(["powershell.exe","-NoProfile","-Command",
        "(Get-Item -LiteralPath $env:TOOLKIT_VERSION_FILE).VersionInfo.FileVersion"],
        env=env, text=True, stderr=subprocess.DEVNULL, timeout=20).strip()


def dependencies(executable, expected):
    if not executable or not Path(executable).is_file():
        return "MISSING"
    code = ("import sys; from importlib.metadata import version; "
            "assert sys.version_info[:2] == (3,12); "
            "assert all(version(k)==v for k,v in " + repr(expected) + ".items())")
    result = subprocess.run([executable,"-I","-B","-c",code],capture_output=True,
                            stdin=subprocess.DEVNULL,timeout=20)
    return "PASS" if result.returncode == 0 else "VERSION_OR_PACKAGE_MISMATCH"


def nx_run(nx, journal, work, profile_env=None):
    scratch = work.resolve()
    if not all(str(p).isascii() for p in (nx,journal,scratch)):
        raise ValueError("Stage the NX12 journal and its inputs in an ASCII working directory")
    scratch.mkdir(parents=True,exist_ok=True)
    profile = Path(tempfile.mkdtemp(prefix="nx-profile-",dir=scratch))
    cleaned = {"PYTHONHOME","PYTHONPATH","PYTHONSTARTUP","PYTHONUSERBASE",
               "UGII_CUSTOM_DIRECTORY_FILE","UGII_SITE_DIR","UGII_GROUP_DIR"}
    env = {k:v for k,v in os.environ.items() if k.upper() not in cleaned}
    for key,folder in (("LOCALAPPDATA","local"),("APPDATA","roaming"),
                       ("UGII_USER_DIR","user"),("UGII_TMP_DIR","tmp")):
        path = profile / folder
        path.mkdir()
        env[key] = str(path)
    env.update(UGII_BASE_DIR=str(nx),NX_HOME=str(nx),TEMP=env["UGII_TMP_DIR"],TMP=env["UGII_TMP_DIR"],
               PYTHONDONTWRITEBYTECODE="1",PYTHONNOUSERSITE="1",TOOLKIT_NX_WORK=str(scratch))
    env.update(profile_env or {})
    with (profile/"native.stdout.log").open("xb") as log:
        with subprocess.Popen([str(nx/"NXBIN/run_journal.exe"),str(journal)],cwd=scratch,env=env,
                              stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT) as proc:
            try:
                code = proc.wait(timeout=180)
            except subprocess.TimeoutExpired:
                proc.kill()
                code = proc.wait(timeout=20)
    return {"status":"PASS" if code == 0 else "FAIL", "scope":"PROCESS_EXIT",
            "pid":proc.pid,"exit_code":code,"journal_sha256":deploy.digest(journal),
            "log":profile.name+"/native.stdout.log"}


def doctor(args, payload):
    settings = config(args,payload)
    lock = deploy.read_json(payload/"manifests/dependencies.json")
    nx = find_nx(settings,not args.no_auto_nx)
    version = nx_version(nx)
    embedded = None
    license_status = "NOT_VERIFIED"
    if args.probe_dir and version == lock["nx_file_version"]:
        scratch = args.probe_dir.resolve()
        scratch.mkdir(parents=True,exist_ok=False)
        journal = scratch/"smoke.py"
        shutil.copyfile(payload/"cad/smoke.py",journal)
        result = nx_run(nx,journal,scratch)
        if result["status"] == "PASS" and (scratch/"nx_smoke.json").is_file():
            row = deploy.read_json(scratch/"nx_smoke.json")
            embedded = row["python"]
            if embedded == lock["nx_python"] and row["solid_count"] == 1:
                license_status = "PASS_NATIVE_MODELING_SAMPLE"
    return {"status":"PASS","python":sys.version.split()[0],"nx_file_version":version,
            "nx_runtime":"PASS" if version == lock["nx_file_version"] else "MISSING_OR_MISMATCH",
            "nx_embedded_python":embedded,"nx_license":license_status,
            "vtk_python":dependencies(settings["vtk_python"],lock["vtk"]),
            "mcp_python":dependencies(settings["mcp_python"],lock["mcp"]),
            "api_index":"AVAILABLE" if settings["api_index"] and Path(settings["api_index"]).is_file() else "MISSING"}


def register(args,payload,row):
    settings = config(args,payload)
    project = args.project.resolve()
    skill = ".agents/skills/industrial-ai-toolkit/SKILL.md"
    files = {project/skill:(payload/skill).read_text(encoding="utf-8-sig")}
    if args.mcp:
        require(row,"nxopen-mcp")
        if not all(settings[k] and Path(settings[k]).is_file() for k in ("api_index","mcp_python")):
            raise ValueError("Configure the MCP Python and authorized local index")
        command = json.dumps(settings["mcp_python"],ensure_ascii=False)
        arguments = ["-I","-B",str(payload/"integrations/launch_nxopen_mcp.py"),
                     "--index",settings["api_index"]]
        if args.home:
            arguments.extend(["--state",str(args.home/deploy.STATE)])
        params = json.dumps(arguments,ensure_ascii=False)
        files[project/".codex/config.toml"] = "[mcp_servers.nxopen_toolkit]\ncommand = "+command+"\nargs = "+params+"\n"
    for target,content in files.items():
        if any(deploy.link(p) for p in (target,*target.parents) if p.is_relative_to(project)):
            raise ValueError("Linked project registration destination")
        if target.exists() and target.read_text(encoding="utf-8-sig") != content:
            raise ValueError("Project configuration already exists with different content")
    written = []
    try:
        for target,content in files.items():
            if target.exists():
                continue
            target.parent.mkdir(parents=True,exist_ok=True)
            with target.open("x",encoding="utf-8",newline="\n") as stream:
                written.append(target)
                stream.write(content)
    except BaseException:
        for target in written:
            target.unlink()
        raise
    return {"status":"PASS","changed":len(written),"project_mcp":args.mcp}


def nc_check(path,dialect,payload):
    with path.open(encoding="ascii") as stream:
        content = stream.read(8_000_001)
    if len(content)>8_000_000 or "OFFLINE" not in path.name.upper() or "NOT FOR MACHINE" not in content[:256].upper():
        raise ValueError("Use an offline-marked teaching input under 8 MB")
    spec = importlib.util.spec_from_file_location("nc_parser",payload/"quality/nc_parser.py")
    parser = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(parser)
    if dialect == "AUTO":
        body = re.sub(r"\([^()]*\)", "", content).upper()
        units = {float(word) for letter,word in parser.WORD.findall(body) if letter == "G"}
        profiles = [name for name,codes in (("SIM01",{20,21}),("NX_GENERIC",{70,71})) if units & codes]
        if len(profiles) != 1:
            return {"status":"UNKNOWN","scope":"OFFLINE_WORD_ADDRESS_SUBSET",
                    "production_readiness":"NOT_VERIFIED","dialect":"UNDETERMINED",
                    "findings":[{"rule":"EXPLICIT_DIALECT_REQUIRED"}]}
        dialect = profiles[0]
    row = parser.parse(content,dialect)
    return {"status":"FAIL" if row["rules_failed"] else "LIMITED","scope":"OFFLINE_WORD_ADDRESS_SUBSET",
            "production_readiness":"NOT_VERIFIED","dialect":dialect,"units":row["units"],
            "moves":len(row["moves"]),"cycles":len(row["cycles"]),"findings":row["rules_failed"]}


def execute(args):
    command = args.command
    if command in {"install","update"}:
        source = args.source.resolve(strict=True) if args.source else ROOT
        if args.require_nx and nx_version(find_nx(config(args,source),not args.no_auto_nx)) != "12.0.0.27":
            raise ValueError("Required NX 12.0.0.27 installation is missing or incompatible")
        return deploy.install(home(args),source,args.enable or [],command)
    if command in {"uninstall","rollback","module"}:
        return deploy.change(home(args),command,getattr(args,"module",None),getattr(args,"action",None))
    if command in {"backup","restore"}:
        return (deploy.backup if command=="backup" else deploy.restore)(home(args),args.archive)
    if command == "config":
        with args.output.open("xb") as stream:
            stream.write((ROOT/CONFIG).read_bytes())
        return {"status":"PASS"}
    payload,row = active(args)
    if command == "verify":
        release = deploy.check_payload(payload)
        registry = deploy.get_modules(payload)
        for name,module in registry.items():
            if module["path"] and not (payload/deploy.safe_name(module["path"])).exists():
                raise ValueError("Registered module entry is missing")
        if row and (release != row["release"] or set(row["enabled"])-set(registry)):
            raise ValueError("Invalid installation state")
        return {"status":"PASS","release":release,"files":len(deploy.read_json(payload/deploy.INDEX)["files"])}
    if command == "discover":
        modules = deploy.get_modules(payload)
        if args.module:
            modules = {args.module:modules[args.module]}
        enabled = row["enabled"] if row else ["catalog","nc-offline"]
        return {"status":"PASS","guide":"README.md","production_readiness":"NOT_VERIFIED",
                "modules":{name:dict(item,enabled=name in enabled) for name,item in modules.items()}}
    if command == "doctor":
        return doctor(args,payload)
    if command == "register":
        return register(args,payload,row)
    if command == "nx-run":
        require(row,"nx-journal")
        nx = find_nx(config(args,payload),not args.no_auto_nx)
        if nx_version(nx) != "12.0.0.27":
            raise ValueError("NX 12.0.0.27 is required")
        return nx_run(nx,args.journal.resolve(strict=True),args.work)
    if command == "nc-check":
        require(row,"nc-offline")
        return nc_check(args.input,args.dialect,payload)
    require(row,"vtk-mesh")
    settings = config(args,payload)
    if dependencies(settings["vtk_python"],deploy.read_json(payload/"manifests/dependencies.json")["vtk"]) != "PASS":
        raise ValueError("Configure the isolated VTK Python environment with the pinned versions")
    result = subprocess.run([settings["vtk_python"],"-I","-B",str(payload/"quality/mesh_check.py"),
                             "--enable","--unit","mm",str(args.input.resolve(strict=True))],
                            stdin=subprocess.DEVNULL,capture_output=True,encoding="utf-8",timeout=90)
    if result.returncode not in (0,2):
        raise RuntimeError("Mesh process failed")
    return json.loads(result.stdout)


def parse_args():
    top = argparse.ArgumentParser(description=__doc__)
    commands = top.add_subparsers(dest="command",required=True)
    for name in ("install","update","uninstall","rollback","module","verify","doctor","discover",
                 "backup","restore","config","register","nx-run","nc-check","mesh-check"):
        cmd = commands.add_parser(name)
        cmd.add_argument("--home",type=lambda v:Path(v).absolute(),help="Managed installation directory")
        if name in {"install","update","doctor","register","nx-run","mesh-check"}:
            cmd.add_argument("--config",type=Path,help="Explicit local path configuration")
        if name in {"install","update","doctor","nx-run"}:
            cmd.add_argument("--no-auto-nx",action="store_true")
        if name in {"install","update"}:
            cmd.add_argument("--source",type=Path)
            cmd.add_argument("--enable",action="append")
            cmd.add_argument("--require-nx",action="store_true")
        if name in {"backup","restore"}:
            cmd.add_argument("--archive",type=Path,required=True)
        if name == "module":
            cmd.add_argument("action",choices=("enable","disable"))
            cmd.add_argument("module")
        if name == "discover":
            cmd.add_argument("module",nargs="?")
        if name == "doctor":
            cmd.add_argument("--probe-dir",type=Path)
        if name == "config":
            cmd.add_argument("--output",type=Path,required=True)
        if name == "register":
            cmd.add_argument("--project",type=Path,required=True)
            cmd.add_argument("--mcp",action="store_true")
        if name == "nx-run":
            cmd.add_argument("--journal",type=Path,required=True)
            cmd.add_argument("--work",type=Path,required=True)
        if name in {"nc-check","mesh-check"}:
            cmd.add_argument("--input",type=Path,required=True)
        if name == "nc-check":
            cmd.add_argument("--dialect",choices=("AUTO","NX_GENERIC","SIM01"),default="AUTO")
        if name == "mesh-check":
            cmd.add_argument("--unit",choices=("mm",),required=True)
    return top.parse_args()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    arguments = parse_args()
    try:
        result = execute(arguments)
        print(deploy.dump(result),end="")
        raise SystemExit(2 if result.get("status") in {"FAIL","UNKNOWN"} else 0)
    except (OSError,ValueError,KeyError,RuntimeError,subprocess.SubprocessError,zipfile.BadZipFile) as exc:
        detail = str(exc) if type(exc) is ValueError else type(exc).__name__
        print(deploy.dump({"status":"ERROR","operation":arguments.command,"reason":detail}),end="")
        raise SystemExit(2)

