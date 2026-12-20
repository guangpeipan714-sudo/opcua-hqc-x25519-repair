"""Reproduce the composition proof with z3-solver and ProVerif 2.05.

The only exported premise is about a fresh marker at a table insertion.
Its truth is checked first, independently of any client, origin or Q08 event.
The baseline process with its original query is also run unmodified.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time
import z3 as z

HERE = Path(__file__).resolve().parent
RAW = HERE.parent / "replicated"
PREFIX = "set preciseActions = trueWithoutArgsInNames."
DECL = "event Stored(bitstring,bitstring)."
EXPORT = ("axiom x:bitstring,y:bitstring,z:bitstring; "
          "event(Stored(x,y)) && event(Stored(x,z)) ==> y=z.")
MARK = " new uid:bitstring; event Stored(replaykey,uid);"
INSERT = " insert durableReplaySeen(replaykey);"
Q = "query c:rsapk,s:rsapk,q:bitstring; inj-event(ServerRequest(c,s,q)) ==> inj-event(ClientStart(c,s,q))."
BLOCK = """ let replaykey=replayHash(pkC,rpk(skS),ec) in
 in(replayLock,=lockToken);
 get durableReplaySeen(=replaykey) in (out(replayLock,lockToken); 0) else
 insert durableReplaySeen(replaykey);
 (out(replayLock,lockToken) |
 event ServerRequest(pkC,rpk(skS),q);"""
START = "(out(replayLock,lockToken) | !Client(skC,rpk(skS)) | !Server(skS,rpk(skC)))"

def require(value, why):
    if not value:
        raise ValueError(why)

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def marker_invariant():
    """Unbounded interleavings at the sole private token, on arbitrary keys.

    A process which acquires the token is the unique lock holder. While held,
    the source allows only that process to consult or modify the table.
    All steps outside the fragment stutter, including the continuation in
    parallel with unlocking. Every idle-to-held transition chooses a key
    afresh, with no bound or distinctness requirement on those choices.
    """
    Key = z.DeclareSort("Key")
    # These are control locations of the single private token, not threads.
    FREE, LOOKUP, HIT, MISS, INSERTED, NAMED, RECORDED = range(7)
    phase = z.Int("pc")
    owner, incoming, k = z.Consts("current incoming arbitrary", Key)
    seen = z.Array("member", Key, z.BoolSort())
    count = z.Array("emissions", Key, z.IntSort())
    state = (phase, owner, seen, count)

    def inv(st, i):
        pc, cur, mem, num = st
        # Between insert and the marker, exactly one emission is pending.
        owed = z.And(i == cur, z.Or(pc == INSERTED, pc == NAMED))
        return z.And(pc >= FREE, pc <= RECORDED, num[i] >= 0,
                     num[i] + z.If(owed, 1, 0) == z.If(mem[i], 1, 0),
                     z.Implies(pc == MISS, z.Not(mem[cur])),
                     z.Implies(z.Or(pc == HIT, pc == INSERTED, pc == NAMED,
                                    pc == RECORDED), mem[cur]))

    init = (FREE, owner, z.K(Key, z.BoolVal(False)), z.K(Key, z.IntVal(0)))
    unchanged = lambda pc: (pc, owner, seen, count)
    emit = (RECORDED, owner, seen, z.Store(count, owner, count[owner]+1))
    steps = [
        ("acquire", phase == FREE, (LOOKUP, incoming, seen, count)),
        ("present", z.And(phase == LOOKUP, seen[owner]), unchanged(HIT)),
        ("absent", z.And(phase == LOOKUP, z.Not(seen[owner])), unchanged(MISS)),
        ("release_hit", phase == HIT, unchanged(FREE)),
        ("insert", phase == MISS, (INSERTED, owner, z.Store(seen, owner, True), count)),
        ("fresh_marker", phase == INSERTED, unchanged(NAMED)),
        ("emit_marker", phase == NAMED, emit),
        ("release_success", phase == RECORDED, unchanged(FREE)),
        ("other", z.BoolVal(True), state)]
    results = {}
    def check(name, condition, expected=z.unsat):
        solver = z.Solver()
        solver.set(timeout=15000)
        solver.add(condition)
        answer = solver.check()
        require(answer == expected, (name, answer))
        results[name] = str(answer)

    check("base", z.Not(inv(init, k)))
    # For a universal invariant it suffices to instantiate the precondition
    # at k and the current key. No finite domain or trace horizon is used.
    pre = z.And(inv(state, k), inv(state, owner))
    for name, guard, post in steps:
        check("step_" + name, z.And(pre, guard, z.Not(inv(post, k))))
        check("enabled_" + name, z.And(pre, guard), z.sat)
    check("two_markers_for_one_key", z.And(inv(state, k), count[k] >= 2))
    # A real path from the initial state to a marker (not just a satisfiable guard).
    path = init
    guards = []
    for i in [0, 2, 4, 5, 6, 7]:
        _, guard, post = steps[i]
        replacement = tuple(zip(state, (z.IntVal(path[0]) if isinstance(path[0], int)
                                        else path[0], *path[1:])))
        guards.append(z.substitute(guard, *replacement))
        path = tuple(z.substitute(v, *replacement) if z.is_expr(v) else v for v in post)
    check("one_completed_reservation", z.And(*guards, path[3][incoming] == 1), z.sat)
    # Sensitivity control. A synthetic second marker violates the invariant.
    check("double_marker_control", z.And(*guards, path[3][incoming]+1 > 1), z.sat)
    check("double_emit_breaks_induction", z.And(pre, phase == RECORDED,
                                                 z.Not(inv(emit, owner))), z.sat)
    return results

def instrument(base):
    require(base.count(BLOCK) == 1 and base.count(START) == 1, "reservation shape")
    require(base.count("replayLock") == 5 and base.count("durableReplaySeen") == 3,
            "additional state access")
    require("free replayLock:channel [private]." in base and
            "table durableReplaySeen(bitstring)." in base, "state declarations")
    require(not re.search(r"(?m)^\s*(axiom|restriction|lemma)\s|Stored\(|\buid\b",base),
            "unexpected premise or marker name")
    out = base.replace("event ServerRequest(rsapk", DECL+"\nevent ServerRequest(rsapk", 1)
    out = out.replace("\nquery ", "\n"+EXPORT+"\nquery ", 1)
    out = out.replace(INSERT, INSERT+"\n"+MARK, 1)
    erased = out
    for item in (DECL+"\n", EXPORT+"\n", "\n"+MARK):
        require(out.count(item) == 1, "annotation not unique")
        erased = erased.replace(item, "")
    require(erased == base, "erasure changed original process or query")
    return out

def run():
    ap = argparse.ArgumentParser()
    ap.add_argument("--proverif", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    params = ap.parse_args()
    dest = params.out.resolve()
    dest.mkdir(parents=True, exist_ok=False)
    tool = params.proverif.resolve()
    manifest = json.loads((RAW/"manifest.json").read_text(encoding="utf-8"))
    report = {"z3": z.get_version_string(), "proverif_sha256":sha(tool),
              "proverif_version":subprocess.check_output([str(tool),"-help"],
                stderr=subprocess.STDOUT).decode(errors="replace").splitlines()[0],
              "script_sha256":sha(Path(__file__)), "invariant": marker_invariant(),
              "process_check":"erase 3 marker annotations to recover each original model",
              "assumption_exported_to_proverif": EXPORT, "runs": {}}
    require("2.05" in report["proverif_version"],"use ProVerif 2.05")
    for mode, num in (("baseline",8),("composed",8),("client",16),("server",17)):
        name = "Q%02d" % num
        p = RAW / (name + ".pv")
        ref = next(q for q in manifest["queries"] if q["id"] == name)
        require(sha(p) == ref["model_sha256"], "model hash mismatch")
        original = p.read_text(encoding="utf-8")
        require(original.count(PREFIX) == 1, "settings")
        require(num != 8 or original.count(Q)==1, "query changed")
        pv = dest / (mode+".pv")
        pv.write_bytes(p.read_bytes() if mode=="baseline" else instrument(original).encode())
        log = dest / (mode+".log")
        start = time.perf_counter()
        with log.open("wb") as f:
            subprocess.run([str(tool),pv.name],cwd=dest,stdout=f,
                           stderr=subprocess.STDOUT,timeout=125,check=True)
        elapsed = time.perf_counter()-start
        text = log.read_text(encoding="utf-8",errors="replace")
        results = [l for l in text.splitlines() if l.startswith("RESULT ")]
        if mode=="baseline":
            require("inj-event(ServerRequest" in results[0] and "cannot be proved" in results[0],
                    "baseline changed")
        elif num==8:
            require(len(results)==1 and "inj-event(ServerRequest" in results[0] and
                    "inj-event(ClientStart" in results[0] and results[0].endswith(" is true.")
                    and "Associated axiom" in text, "no conditional proof")
        else:
            require(any(" is false." in l and "Renewed" in l for l in results)
                    and "A trace has been found" in text, "no concrete renewal trace")
        report["runs"][mode] = {"input":name,"source_sha256":sha(p),
             "model_sha256":sha(pv),"log_sha256":sha(log),"seconds":round(elapsed,3),
             "results":results}
        print(mode, round(elapsed,3), results, flush=True)
    (dest/"verification.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")

if __name__=="__main__":
    run()
