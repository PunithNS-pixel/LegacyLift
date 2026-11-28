"""Deterministic graph context plus lexical retrieval; no semantic claims."""
from collections import Counter
import math
import re
from .analyzer import context_for

def tokens(text):
    return re.findall(r"[A-Z][A-Z0-9-]{1,63}",text.upper())

def retrieve(files,entry,query="",budget=60000,extra_limit=5):
    base=context_for(files,entry,budget)
    selected=dict(base["files"])
    mandatory=list(selected)
    remaining=budget-base["source_chars"]
    q=Counter(tokens(query or files[entry]))
    # Score relevant optional files, never replace required graph closure.
    candidates={}
    frequency=Counter()
    if remaining>0 and q and extra_limit:
        for path,source in files.items():
            if path in selected or len(source)>remaining: continue
            counts=Counter(t for t in tokens(source) if t in q)
            if counts:
                candidates[path]=counts
                frequency.update(counts.keys())
    scores=[]
    for path,counts in candidates.items():
        score=sum((1+math.log(n))*(1+math.log((len(candidates)+1)/(frequency[t]+1)))*min(q[t],3)
                  for t,n in counts.items())/math.sqrt(max(1,len(files[path])))
        scores.append((score,path))
    optional=[]
    for score,path in sorted(scores,key=lambda x:(-x[0],x[1])):
        if len(optional)>=extra_limit: break
        if len(files[path])>remaining: continue
        selected[path]=files[path]; remaining-=len(files[path])
        optional.append({"path":path,"score":round(score,6),"reason":"lexical_match_not_dependency"})
    return {**base,"files":selected,"source_chars":budget-remaining,"mandatory_paths":mandatory,
            "optional_matches":optional,"retrieval_method":"dependency_closure_plus_lexical_rank",
            "limitations":base["limitations"]+["Lexical retrieval is not embedding similarity. Optional matches are background only."]}
