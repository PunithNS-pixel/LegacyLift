"""Synthetic assessment benchmark; no model calls or DB writes."""
import argparse
import json
import time
import tracemalloc
from modernization.ingestion import assess

def run(n):
    # Groups of ten: nine callers depend on a shared leaf.
    files={f"p{i}.cbl":f"PROGRAM-ID. P{i}.\n"+(f'CALL "P{i//10*10}".\n' if i%10 else "")+"*> synthetic filler\n"*98 for i in range(n)}
    tracemalloc.start()
    start=time.perf_counter()
    result=assess(files)
    elapsed=time.perf_counter()-start
    _,peak=tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert sum(len(p["paths"]) for p in result["partitions"])==n
    return {"files":n,"lines":result["lines"],"units":result["units"],"partitions":len(result["partitions"]),
        "blocked_components":len(result["blocked_components"]),"elapsed_seconds":round(elapsed,4),
        "peak_python_bytes":peak,"scope":"synthetic inventory, dependency planning and partitioning only"}

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--sizes",nargs="+",type=int,default=[100,1000,5000])
    args=parser.parse_args()
    print(json.dumps([run(n) for n in args.sizes],indent=2))
