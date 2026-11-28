"""Plan migration units from conservative dependency discovery.
SCCs are grouped; the condensation DAG is scheduled dependency-first.
"""
import hashlib
from collections import defaultdict
from .analyzer import analyze

def plan(files: dict[str,str]) -> dict:
    graph = analyze(files)
    adj = {p:set() for p in files}
    rev = {p:set() for p in files}
    for e in graph["edges"]:
        a,b = e["source"],e["target"]
        adj[a].add(b); rev[b].add(a)
    # Iterative Kosaraju: avoids Python recursion depth on large chains.
    seen, finish = set(), []
    for start in sorted(adj):
        if start in seen: continue
        seen.add(start)
        stack=[(start,iter(sorted(adj[start])))]
        while stack:
            node,children=stack[-1]
            nxt=next(children,None)
            if nxt is None:
                finish.append(node); stack.pop()
            elif nxt not in seen:
                seen.add(nxt); stack.append((nxt,iter(sorted(adj[nxt]))))
    owner, units = {}, {}
    for start in reversed(finish):
        if start in owner: continue
        members=[]; stack=[start]; owner[start]=None
        while stack:
            node=stack.pop(); members.append(node)
            for nxt in sorted(rev[node]):
                if nxt not in owner:
                    owner[nxt]=None; stack.append(nxt)
        members.sort()
        uid="unit-"+hashlib.sha256("\0".join(members).encode()).hexdigest()
        for node in members: owner[node]=uid
        units[uid]={"unit_id":uid,"files":members,"circular":len(members)>1 or start in adj[start],
                    "dependencies":[],"unresolved":[]}
    deps={uid:set() for uid in units}
    dependents=defaultdict(set)
    for a,targets in adj.items():
        for b in targets:
            x,y=owner[a],owner[b]
            if x!=y:
                deps[x].add(y); dependents[y].add(x)
    for e in graph["unresolved"]:
        units[owner[e["source"]]]["unresolved"].append(e)
    for uid,u in units.items():
        u["dependencies"]=sorted(deps[uid])
    wave=sorted(uid for uid,d in deps.items() if not d)
    waves=[]; blocked=set()
    while wave:
        following=set()
        for uid in wave:
            u=units[uid]
            u["wave"]=len(waves)
            if u["unresolved"] or u["circular"] or any(d in blocked for d in u["dependencies"]):
                blocked.add(uid)
                u["status"]="review_required"
            else:
                u["status"]="planned_not_verified"
            for dependent in dependents[uid]:
                deps[dependent].remove(uid)
                if not deps[dependent]: following.add(dependent)
        waves.append(wave)
        wave=sorted(following)
    return {"units":sorted(units.values(),key=lambda u:(u["wave"],u["unit_id"])),"waves":waves,
            "total_files":len(files),"total_lines":graph["total_lines"],"review_required":len(blocked),
            "limitations":graph["limitations"]+["Waves are suggestions based on discovered edges; they are not deployment approval."]}
