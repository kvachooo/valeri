"""Persistent local job runtime for Autonomous Agent v0.4."""
from __future__ import annotations
import argparse, json, sqlite3, time, uuid, ast, math, operator, re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB = ROOT / "jobs.sqlite3"
WORKSPACE = ROOT / "workspace"
POLL_SECONDS = 2
MAX_ATTEMPTS = 3

def now():
    return datetime.now(timezone.utc).isoformat()

def connect():
    con = sqlite3.connect(DB, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("""CREATE TABLE IF NOT EXISTS jobs (
        id TEXT PRIMARY KEY, task TEXT NOT NULL, status TEXT NOT NULL,
        attempts INTEGER NOT NULL DEFAULT 0, result TEXT, error TEXT,
        created_at TEXT NOT NULL, updated_at TEXT NOT NULL
    )""")
    con.commit()
    return con

def enqueue(task: str) -> str:
    if not task.strip() or len(task) > 4000:
        raise ValueError("Task must contain 1-4000 characters")
    job_id = uuid.uuid4().hex[:10]
    with connect() as con:
        con.execute("INSERT INTO jobs(id,task,status,created_at,updated_at) VALUES(?,?,?,?,?)",
                    (job_id, task, "queued", now(), now()))
    return job_id

def list_jobs(limit=20):
    with connect() as con:
        return [dict(r) for r in con.execute(
            "SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()]

def claim():
    with connect() as con:
        con.execute("BEGIN IMMEDIATE")
        row = con.execute("SELECT * FROM jobs WHERE status='queued' ORDER BY created_at LIMIT 1").fetchone()
        if row is None:
            con.commit()
            return None
        con.execute("UPDATE jobs SET status='running', attempts=attempts+1, updated_at=? WHERE id=?",
                    (now(), row["id"]))
        con.commit()
        return dict(row)

def safe_calculate(expr):
    ops = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
           ast.Div: operator.truediv, ast.Pow: operator.pow, ast.USub: operator.neg}
    def walk(n, depth=0):
        if depth > 20: raise ValueError("Expression too complex")
        if isinstance(n, ast.Expression): v = walk(n.body, depth+1)
        elif isinstance(n, ast.Constant) and type(n.value) in (int,float): v=n.value
        elif isinstance(n, ast.BinOp) and type(n.op) in ops:
            a,b=walk(n.left,depth+1),walk(n.right,depth+1)
            if isinstance(n.op,ast.Pow) and abs(b)>10: raise ValueError("Exponent too large")
            v=ops[type(n.op)](a,b)
        elif isinstance(n, ast.UnaryOp) and type(n.op) in ops: v=ops[type(n.op)](walk(n.operand,depth+1))
        else: raise ValueError("Unsupported arithmetic syntax")
        if not math.isfinite(float(v)) or abs(v)>1e100: raise ValueError("Result out of range")
        return v
    return str(walk(ast.parse(expr, mode="eval")))

def execute(task):
    m = re.fullmatch(r"(?:calculate|გამოთვალე)\s*:\s*(.{1,120})", task.strip(), re.I)
    if m: return {"tool":"calculate","output":safe_calculate(m.group(1))}
    m = re.fullmatch(r"(?:note|ჩანაწერი)\s*:\s*(.{1,12000})", task.strip(), re.I|re.S)
    if m:
        WORKSPACE.mkdir(exist_ok=True)
        path=WORKSPACE/"task_note.txt"
        path.write_text(m.group(1),encoding="utf-8")
        verified=path.is_file() and path.read_text(encoding="utf-8")==m.group(1)
        if not verified: raise RuntimeError("Note verification failed")
        return {"tool":"write_note","output":f"Saved {path.name}","verified":verified}
    if task.strip().lower() in ("list notes","ჩანაწერების სია"):
        WORKSPACE.mkdir(exist_ok=True)
        return {"tool":"list_notes","output":sorted(p.name for p in WORKSPACE.glob("*.txt"))}
    raise ValueError("No safe local action matches this task")

def finish(job, result=None, error=None):
    status = "failed" if error else "completed"
    with connect() as con:
        con.execute("UPDATE jobs SET status=?,result=?,error=?,updated_at=? WHERE id=?",
                    (status, json.dumps(result,ensure_ascii=False) if result is not None else None,
                     error, now(), job["id"]))

def worker(once=False):
    print(f"Worker active. DB={DB}. Poll interval={POLL_SECONDS}s")
    while True:
        job=claim()
        if job is None:
            if once: return
            time.sleep(POLL_SECONDS)
            continue
        try:
            result=execute(job["task"])
            finish(job,result=result)
            print(f"[completed] {job['id']}: {result}")
        except Exception as exc:
            finish(job,error=f"{type(exc).__name__}: {exc}")
            print(f"[failed] {job['id']}: {exc}")
        if once: return

def main():
    parser=argparse.ArgumentParser(description="Autonomous Agent persistent job runtime")
    sub=parser.add_subparsers(dest="cmd",required=True)
    add=sub.add_parser("add"); add.add_argument("task")
    sub.add_parser("list")
    run=sub.add_parser("worker"); run.add_argument("--once",action="store_true")
    args=parser.parse_args()
    if args.cmd=="add": print(enqueue(args.task))
    elif args.cmd=="list": print(json.dumps(list_jobs(),ensure_ascii=False,indent=2))
    elif args.cmd=="worker": worker(args.once)

if __name__=="__main__": main()
