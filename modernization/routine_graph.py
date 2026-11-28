"""Conservative COBOL paragraph/PERFORM relationships for visualization only."""
import re
from pathlib import PurePosixPath

def discover(path,source):
    nodes=[];edges=[]
    if PurePosixPath(path).suffix.lower() not in {".cbl",".cob"}:
        return {"nodes":[],"edges":[],"scope":"COBOL paragraph analysis only"}
    current=None; proc=False; refs=[]
    for n,line in enumerate(source.splitlines(),1):
        if len(line)>6 and (not line[:6].strip() or line[:6].strip().isdigit()) and line[6] in "*/": continue
        clean=line.split("*>",1)[0]
        if len(clean)>6 and clean[:6].isdigit(): clean=clean[7:]
        text=clean.strip().upper()
        if re.match(r"PROCEDURE\s+DIVISION\b",text):
            proc=True;current="PROCEDURE DIVISION";nodes.append({"id":current,"line":n});continue
        if not proc: continue
        m=re.fullmatch(r"([A-Z0-9][A-Z0-9-]*)\s*(?:SECTION)?\.",text)
        if m and m[1] not in {"EXIT","GOBACK","CONTINUE","STOP","END-IF","END-PERFORM","END-EVALUATE","END-READ","END-WRITE","END-STRING","END-CALL"}:
            current=m[1]
            if not any(x["id"]==current for x in nodes): nodes.append({"id":current,"line":n})
        # Strip literals before detecting direct PERFORM names.
        text=re.sub(r"'[^']*'|\"[^\"]*\""," ",text)
        for m in re.finditer(r"\bPERFORM\s+([A-Z0-9][A-Z0-9-]*)",text):
            refs.append((current,m[1],n))
    known={x["id"] for x in nodes};seen=set()
    for a,b,n in refs:
        if a in known and b in known and (a,b) not in seen:
            edges.append({"source":a,"target":b,"kind":"PERFORM","line":n});seen.add((a,b))
    return {"nodes":nodes[:500],"edges":[e for e in edges if e["source"] in {n["id"] for n in nodes[:500]} and e["target"] in {n["id"] for n in nodes[:500]}][:2000],
            "scope":"Heuristic direct PERFORM references to discovered paragraphs; not a complete control-flow graph."}
