"""Run from root: python -m benchmarks.repository_analysis.
Synthetic scale test of inventory and scheduling, not actual modernization.
"""
import json
import time
import tracemalloc
from modernization.planner import plan

def run(n):
    files={f"p{i}.cbl":f"PROGRAM-ID. P{i}.\n"+(f'CALL "P{i+1}".\n' if i<n-1 else "")+"*> synthetic filler\n"*98 for i in range(n)}
    tracemalloc.start()
    start=time.perf_counter()
    result=plan(files)
    seconds=time.perf_counter()-start
    _,peak=tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return {"files":n,"lines":result["total_lines"],"waves":len(result["waves"]),
            "elapsed_seconds":round(seconds,4),"peak_python_bytes":peak,
            "review_required":result["review_required"],"scope":"synthetic dependency analysis only"}

if __name__=="__main__":
    print(json.dumps([run(n) for n in (10,100,1000)],indent=2))
