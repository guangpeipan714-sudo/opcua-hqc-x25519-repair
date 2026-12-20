"""Build the indexed Linux variant in a separate directory, preserving original inputs."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

THIS = Path(__file__).resolve().parent
HYBRID = Path("plugins/crypto/hybrid")
BASE_HASH = "0d7ce9a30893772efb919ab8f37f41131fa8b71ebfbe5d9a5254d347db8cb9cb"

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def execute(cmd, log):
    with log.open("wb") as f:
        p = subprocess.run([str(a) for a in cmd], stdout=f, stderr=subprocess.STDOUT)
    if p.returncode:
        raise RuntimeError(log.read_text(errors="replace")[-3500:])

def prepare(repo, work, oqs):
    work.mkdir(parents=True,exist_ok=False)
    full = repo/"source"/HYBRID/"ua_securitypolicy_hybrid.c"
    if sha(full) != BASE_HASH:
        raise ValueError("This extension targets the measured Repair source tree.")
    src = work/"source"
    shutil.copytree(repo/"source",src,symlinks=True)
    unit = src/HYBRID/full.name
    text = unit.read_text()
    start = text.index("static UA_StatusCode persistentReplay(")
    end = text.index("\n#endif",start)
    body = text[:start]+'#include "indexed_replay.inc"\n'+text[end:]
    flag = "#if defined(UA_HYBRID_REPLAY_PERSISTENCE) && defined(__linux__)"
    old = "    return UA_HYBRID_REPLAY_CAPACITY;"
    assert body.count(old)==1
    body = body.replace(old,flag+"\n    return replayMaxRecords();\n#else\n"+old+"\n#endif")
    unit.write_text(body)
    inc = unit.with_name("indexed_replay.inc")
    shutil.copyfile(THIS/inc.name,inc)
    install = work/"install"
    arc = oqs/"lib/liboqs.a"
    execute(["cmake","-S",src,"-B",work/"lib-build","-DCMAKE_BUILD_TYPE=Release",
             "-DCMAKE_INSTALL_PREFIX="+str(install),"-DOPEN62541_VERSION=v1.4.14",
             "-DBUILD_SHARED_LIBS=ON","-DUA_ENABLE_ENCRYPTION=OPENSSL",
             "-DUA_ENABLE_HYBRID_SECURITYPOLICY=ON","-DUA_NAMESPACE_ZERO=REDUCED",
             "-DUA_MULTITHREADING=100","-DUA_LOGLEVEL=100","-DUA_BUILD_EXAMPLES=OFF",
             "-DUA_BUILD_UNIT_TESTS=OFF","-DCMAKE_EXPORT_COMPILE_COMMANDS=ON",
             "-DOQS_INCLUDE_DIR="+str(oqs/"include"),"-DOQS_LIBRARY="+str(arc),
             "-DCMAKE_C_FLAGS=-DUA_HYBRID_REPLAY_PERSISTENCE=1"],work/"cmake.log")
    execute(["cmake","--build",work/"lib-build","--parallel","4"],work/"compile.log")
    execute(["cmake","--install",work/"lib-build"],work/"install.log")
    lib = install/"lib/libopen62541.so.1.4.14"
    report = {"base_unit":sha(full),"new_unit":sha(unit),"indexed_replay.inc":sha(inc),
              "build.py":sha(THIS/"build.py"),"liboqs":sha(arc),"libopen62541":sha(lib),
              "compiler":subprocess.check_output(["cc","--version"],text=True).splitlines()[0],
              "openssl":subprocess.check_output(["openssl","version"],text=True).strip()}
    (work/"build.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report),flush=True)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo",type=Path,default=THIS.parents[1])
    ap.add_argument("--work",type=Path,required=True)
    ap.add_argument("--oqs-build",type=Path,default=Path.home()/"liboqs/build")
    opt=ap.parse_args()
    prepare(opt.repo.resolve(),opt.work.resolve(),opt.oqs_build.resolve())
