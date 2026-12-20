"""Local storage, digest discrimination and real loopback tests. Uses disposable data."""
import argparse
import csv
import ctypes as ct
import hashlib
import json
import multiprocessing as mp
import os
from pathlib import Path
import platform
import shlex
import shutil
import signal
import socket
import struct
import subprocess
import tempfile
import time
from build import THIS, HYBRID, sha, execute

GOOD, DUP, FAIL = 0, 0x80130000, 0x80040000
FILE = "UA_HYBRID_REPLAY_CACHE_FILE"
MAGIC = b"HQCRK2"+bytes(9)+b"\x01"
PORT = 15979
HOST = "127.0.0.1"
def require(x, msg):
    if not x:
        raise RuntimeError(msg)

def compile_probes(repo, work, t):
    db = json.loads((work/"lib-build/compile_commands.json").read_text())
    flags = next(shlex.split(x["command"]) for x in db
                 if x["file"].endswith("/ua_securitypolicy_hybrid.c"))
    includes = [x for x in flags if x.startswith("-I")]
    for name, base in [("old",repo),("indexed",work)]:
        execute(["cc","-I"+str(base/"source"/HYBRID),*includes,
                 "-DUA_HYBRID_REPLAY_PERSISTENCE=1","-O2","-fPIC","-fvisibility=hidden",
                 "-ffunction-sections","-fdata-sections","-shared",THIS/"probe.c",
                 "-Wl,--gc-sections","-Wl,--wrap=fsync","-Wl,--no-undefined",
                 "-L"+str(work/"install/lib"),"-Wl,-rpath,"+str(work/"install/lib"),
                 "-lopen62541","-lcrypto","-o",t/(name+".so")],t/(name+".log"))
def probe(so,path):
    os.environ[FILE]=str(path)
    api=ct.CDLL(str(so))
    api.reserve.argtypes = [ct.c_char_p]
    api.reserve.restype = ct.c_uint32
    for f in (api.countKeys,api.limitKeys):
        f.restype=ct.c_size_t
        f.argtypes=[]
    api.failSync.restype=None
    api.digests.argtypes=[ct.c_char_p,ct.c_char_p,ct.c_uint32,ct.c_char_p,ct.c_void_p]
    api.digests.restype=ct.c_int
    return api
def key(i):
    return hashlib.sha256(b'RK-control'+i.to_bytes(8,'big')).digest()
def preset(path, n):
    with path.open("xb") as f:
        os.fchmod(f.fileno(),0o600)
        f.write(MAGIC)
        for i in range(n):
            f.write(key(i))
        f.flush()
        os.fsync(f.fileno())
def worker(so, path, i, gate, queue):
    api=probe(so,path)
    if gate is not None:
        gate.wait(timeout=30)
    queue.put(api.reserve(key(i)))
def compete(so, path, index, n):
    ctx=mp.get_context("spawn")
    gate=ctx.Barrier(n) if n>1 else None
    q=ctx.Queue()
    children=[ctx.Process(target=worker,args=(so,path,index,gate,q)) for _ in range(n)]
    for p in children:
        p.start()
    values=[q.get(timeout=45) for _ in children]
    for p in children:
        p.join(timeout=10)
        require(p.exitcode==0, "child failed")
    return sorted(values)

def controls(t, out):
    so=t/"indexed.so"
    path=t/"durable"
    old=probe(t/"old.so",path)
    require(old.limitKeys()==4096,"unexpected fixed capacity")
    with (out/"reservations.csv").open("w",newline="") as f:
        log=csv.writer(f)
        log.writerow(["variant","key_index","prior_records","result"])
        for i in range(4096):
            status=old.reserve(key(i))
            require(status==GOOD,("initial",i,status))
            log.writerow(["fixed",i,i,"Good"])
        require(old.reserve(key(4096))==FAIL and old.countKeys()==4096,"baseline boundary")
        log.writerow(["fixed",4096,4096,"BadResourceUnavailable"])
        api=probe(so,path)
        require(api.countKeys()==4096 and api.reserve(key(0))==DUP,"old records")
        for i in range(4096,16384):
            status=api.reserve(key(i))
            require(status==GOOD,("growing",i,status))
            log.writerow(["indexed",i,i,"Good"])
    require(api.countKeys()==16384,"count")
    data=path.read_bytes()
    require(data==MAGIC+b''.join(key(i) for i in range(16384)),"record mismatch")
    rechecks=[0,4095,4096,16383]
    for i in rechecks:
        require(compete(so,path,i,1)==[DUP], ("restart",i))
    winners=compete(so,path,16384,8)
    require(winners==[GOOD]+[DUP]*7,"same-key contention")
    require(api.reserve(key(16384))==DUP and api.countKeys()==16385,"catch-up")
    # Same initial bucket in the index, distinct keys.
    k1,k2=b'A'*32,b'A'*31+b'B'
    require([api.reserve(x) for x in [k1,k2,k1,k2]]==[GOOD,GOOD,DUP,DUP],"full key test")
    require(api.reserve(bytes(32))==GOOD and api.reserve(bytes(32))==DUP,"zero key")
    api.failSync()
    require(api.reserve(key(16385))==FAIL and api.reserve(key(0))==DUP,"fsync failure")
    # A written but unacknowledged record can survive a failed sync.
    require(api.reserve(key(16385))==DUP,"uncertain commit")
    require(api.reserve(key(16386))==GOOD,"post-sync recovery")
    for name, content in [('badheader',b'Z'*16),('tail',MAGIC+b'X'),
                          ('duplicated',MAGIC+key(1)+key(1)),('permissions',MAGIC)]:
        p=t/name
        p.write_bytes(content)
        p.chmod(0o644 if name=='permissions' else 0o600)
        require(probe(so,p).reserve(key(0))==FAIL and p.read_bytes()==content,name)
    p=t/"shrink"
    preset(p,5)
    require(probe(so,p).countKeys()==5,"warm shrink")
    os.truncate(p,16+4*32)
    require(api.reserve(key(5))==FAIL,"same-inode shrink")
    # Large fixture assembled in bulk. These are not protocol renewals.
    big=t/"bulk"
    n=1<<20
    preset(big,n)
    api=probe(so,big)
    initial=sha(big)
    require(api.countKeys()==n and api.reserve(key(n))==GOOD,"large append")
    for i in (0,n//2,n-1,n):
        require(api.reserve(key(i))==DUP,("large duplicate",i))
    require(big.stat().st_size==16+32*(n+1) and
            hashlib.sha256(big.read_bytes()[:-32]).hexdigest()==initial,"large prefix")
    return {"fixed_first_refusal_ordinal":4097,"accepted_via_original":4096,
            "additional_individually_synced":12288,"byte_verified_records":16384,
            "restarted_duplicate_indices_zero_based":rechecks,
            "contenders":len(winners),"wins":winners.count(GOOD),"duplicate_rejections":winners.count(DUP),
            "cross_process_catch_up":True,"shared_prefix_and_zero_keys":True,
            "failure_controls_passed":["sync_error","bad_header","partial_tail","duplicate_records",
                                      "excess_permissions","warm_file_shrink"],
            "bulk_preloaded_records":n,"after_single_append":api.countKeys(),
            "bulk_prefix_sha256":initial,"bulk_after_bytes":big.stat().st_size}

def discriminate(t,out):
    """Only byte-string inputs to the local digest routines. No network messages."""
    def u(i):return struct.pack(">I",i)
    def lp(s):return u(len(s))+s
    def h(x):return hashlib.sha256(x).digest()
    uri=b"urn:open62541:SecurityPolicy#HQC128X25519Basic256Sha256V2"
    cid,sid=h(b'client'),h(b'server')
    api=probe(t/'indexed.so',t/'unused')
    baseline=probe(t/'old.so',t/'unused')
    rows=[]
    for block in range(256):
        seen={}
        for nonce in [0,1]:
            ec=(b"HOPN\x02\x01\x01\x00"+u(2)+u(32)+u(2241)+u(32)+h(u(block)+u(nonce))
                +hashlib.shake_256(b"synthetic"+u(block)).digest(2241+32))
            require(len(ec)==2329,"length")
            for rid in [9,10]:
                q=h(b'open62541-hybrid-request-v2'+lp(uri)+cid+sid+u(1)+u(17)+u(rid)+lp(ec))
                rk=h(b'open62541-hybrid-replay-v2'+cid+sid+lp(ec))
                for impl in [baseline,api]:
                    b=ct.create_string_buffer(96)
                    require(impl.digests(cid,sid,rid,ec,b)==1 and b.raw==q+rk+q,"digest mismatch")
                seen[nonce,rid]=(q,rk)
                rows.append((block,nonce,rid,q.hex(),rk.hex()))
        require(len({v[0] for v in seen.values()})==4,"Q distinctness")
        require(len({v[1] for v in seen.values()})==2 and all(
            seen[i,9][1]==seen[i,10][1] for i in [0,1]),"RK classes")
    with (out/"digest_pairs.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow(["block","nonce_index","request_id","request_digest","replay_key"])
        w.writerows(rows)
    return {"blocks":256,"cells_per_block":4,"total_inputs":len(rows),
            "distinct_Q_per_block":4,"distinct_RK_per_block":2,
            "client_server_and_python_match":True,"both_source_variants":True}

def network(repo,work,t,out):
    bm=t/"benchmarks"
    shutil.copytree(repo/"benchmarks",bm)
    header=bm/"benchmark_common.h"
    header.write_text(header.read_text().replace("127.0.0.1:15870",HOST+":"+str(PORT)))
    certs=t/"certs"
    execute(["python3",bm/"generate_test_certs.py",certs],t/"cert.log")
    b=t/"bin"
    execute(["cmake","-S",bm,"-B",b,"-DCMAKE_BUILD_TYPE=Release",
      "-DOPEN62541_HYBRID_INSTALL="+str(work/"install"),
      "-DOPEN62541_SOURCE="+str(work/"source"),"-DOPEN62541_BINARY="+str(work/"lib-build"),
      "-DBENCHMARK_CERT_DIR="+str(certs),"-DCMAKE_C_FLAGS=-DBENCHMARK_PORT="+str(PORT)],t/"bm.log")
    execute(["cmake","--build",b,"--parallel","4","--target","benchmark_server",
             "renewal_benchmark_client"],t/"bmbuild.log")
    path=t/"network.db"
    preset(path,4095)
    os.environ[FILE]=str(path)
    env=dict(os.environ)
    for k in ("LD_LIBRARY_PATH","LD_PRELOAD"):
        env.pop(k,None)
    expected=work/"install/lib/libopen62541.so.1.4.14"
    require(str(expected.parent) in subprocess.check_output(
        ["ldd",b/"renewal_benchmark_client"],env=env,text=True),"client lib")
    results=[]
    for number in (1,2):
        before=path.read_bytes()
        count=(len(before)-16)//32
        log=t/("server%d.log"%number)
        with socket.socket() as sock:
            sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            sock.bind((HOST,PORT))
        with log.open("wb") as f:
            server=subprocess.Popen([b/"benchmark_server"],stdout=f,stderr=f,env=env)
            try:
                for _ in range(300):
                    if server.poll() is not None:raise RuntimeError(log.read_text()[-1000:])
                    try:
                        with socket.create_connection((HOST,PORT),timeout=.2):break
                    except OSError: time.sleep(.03)
                else:raise TimeoutError("server start")
                require(str(expected) in Path("/proc/%d/maps"%server.pid).read_text(),"server lib")
                client=subprocess.run([b/"renewal_benchmark_client","Hybrid","1","1000"],
                                env=env,timeout=20,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
                require(client.returncode==0,client.stdout[-900:])
            finally:
                if server.poll() is None:
                    server.send_signal(signal.SIGINT)
                    try: server.wait(timeout=10)
                    except subprocess.TimeoutExpired:server.kill();server.wait()
        require(server.returncode==0,log.read_text()[-500:])
        lines=[l for l in client.stdout.splitlines() if l.startswith("RENEWAL_")]
        (out/("loopback%d.log"%number)).write_text("\n".join(lines)+"\n")
        x=next(l.split(",") for l in lines if l.startswith("RENEWAL_SAMPLE,"))
        require(x[4]=="Good" and x[6]==x[7] and x[8]!=x[9] and int(x[11])==int(x[10])+1
             and x[12:]==["Good"]*3,"renewal")
        after=path.read_bytes()
        require(after.startswith(before) and len(after)==len(before)+64,"network storage")
        require(len(set(after[i:i+32] for i in range(16,len(after),32)))==count+2,"distinct")
        results.append(dict(server_start=number,preexisting=count,after_issue_and_renew=count+2,
             original_bytes_preserved=True,channel_unchanged=True,token_switched=True,
             generation=[int(x[10]),int(x[11])],read=x[-1],file_sha256=sha(path)))
    require(probe(t/"indexed.so",path).reserve(key(0))==DUP,"oldest after real renewals")
    return results

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo",type=Path,default=THIS.parents[1])
    ap.add_argument("--work",type=Path,required=True)
    ap.add_argument("--output",type=Path,required=True)
    args=ap.parse_args()
    repo,work,out=[x.resolve() for x in (args.repo,args.work,args.output)]
    report=json.loads((work/"build.json").read_text())
    require(sha(THIS/"indexed_replay.inc")==sha(work/"source"/HYBRID/"indexed_replay.inc")
            ==report["indexed_replay.inc"],"store digest")
    require(sha(work/"install/lib/libopen62541.so.1.4.14")==report["libopen62541"],"library digest")
    require(sha(repo/"source"/HYBRID/"ua_securitypolicy_hybrid.c")==report["base_unit"] and
            sha(work/"source"/HYBRID/"ua_securitypolicy_hybrid.c")==report["new_unit"],"source")
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="repair-private-") as temp:
        t=Path(temp)
        compile_probes(repo,work,t)
        report["platform"]=platform.platform()
        report["digest_check"]=discriminate(t,out)
        print(report["digest_check"],flush=True)
        report["network"]=network(repo,work,t,out)
        print(report["network"],flush=True)
        report["storage"]=controls(t,out)
        print(report["storage"],flush=True)
    report["scripts"]={f:sha(THIS/f) for f in ("build.py","checks.py","probe.c")}
    report["outputs"]={p.name:sha(p) for p in sorted(out.glob("*"))}
    (out/"checks.json").write_text(json.dumps(report,indent=2)+"\n")
