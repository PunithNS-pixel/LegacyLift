"""Bounded ZIP ingestion and conservative dependency-preserving partitions."""
import io
import stat
import zipfile
from pathlib import PurePosixPath
from .planner import plan
from .semantic import CHUNK,STRIDE,MAX_CHUNKS
from .orchestrator import MAX_UNITS
from .llm import fingerprint,sha

MAX_ARCHIVE=24_000_000
MAX_SOURCE=20_000_000
MAX_ENTRIES=10000
MAX_FILES=5000
SUFFIXES={".cbl",".cob",".cpy"}

def read_archive(data,suffixes=SUFFIXES):
    if not data or len(data)>MAX_ARCHIVE: raise ValueError("ZIP must be 1–24 MB")
    files={}; seen=set(); ignored=0; total=0
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            entries=z.infolist()
            if len(entries)>MAX_ENTRIES: raise ValueError("too many archive entries")
            for info in entries:
                name=info.filename
                p=PurePosixPath(name)
                if (not name or name.startswith("/") or "\\" in name or ":" in name
                    or any(c in name for c in ("\x00","\r","\n")) or ".." in p.parts
                    or len(name)>500):
                    raise ValueError("unsafe archive path")
                normalized=str(p)
                key=normalized.casefold()
                if key in seen: raise ValueError("duplicate or case-colliding archive path")
                seen.add(key)
                mode=info.external_attr>>16
                if stat.S_ISLNK(mode) or stat.S_IFMT(mode) not in (0,stat.S_IFREG,stat.S_IFDIR):
                    raise ValueError("archive contains special file")
                if info.is_dir(): continue
                if p.suffix.lower() not in suffixes:
                    ignored+=1
                    continue
                if info.flag_bits&1: raise ValueError("encrypted source files are unsupported")
                if len(files)>=MAX_FILES or info.file_size>MAX_SOURCE-total:
                    raise ValueError("source exceeds repository limits")
                with z.open(info) as f:
                    raw=f.read(MAX_SOURCE-total+1)
                if len(raw)!=info.file_size or len(raw)>MAX_SOURCE-total:
                    raise ValueError("archive source size mismatch")
                total+=len(raw)
                try: source=raw.decode("utf-8")
                except UnicodeDecodeError as exc: raise ValueError("source must be UTF-8; transcode legacy encodings explicitly") from exc
                if "\x00" in source: raise ValueError("NUL in source")
                files[normalized]=source
    except (zipfile.BadZipFile,NotImplementedError,RuntimeError,EOFError,OSError) as exc:
        raise ValueError("invalid or unsupported ZIP") from exc
    if not files: raise ValueError("no supported source files in ZIP")
    return files,{"source_files":len(files),"source_bytes":total,"ignored_files":ignored}

def chunks(source):
    return 0 if not source else 1+max(0,(len(source)-CHUNK+STRIDE-1)//STRIDE)

def assess(files):
    migration=plan(files)
    units={u["unit_id"]:u for u in migration["units"]}
    neighbors={uid:set(u["dependencies"]) for uid,u in units.items()}
    for uid,u in units.items():
        for d in u["dependencies"]: neighbors[d].add(uid)
    components=[]; seen=set()
    for uid in sorted(units):
        if uid in seen: continue
        todo=[uid]; seen.add(uid); component=[]
        while todo:
            current=todo.pop(); component.append(current)
            for d in sorted(neighbors[current]):
                if d not in seen: seen.add(d); todo.append(d)
        paths=sorted(p for x in component for p in units[x]["files"])
        count=sum(chunks(files[p]) for p in paths)
        reason=None
        if any(units[x]["status"]=="review_required" for x in component):
            reason="unresolved_or_circular_dependencies"
        elif len(component)>MAX_UNITS or count>MAX_CHUNKS:
            reason="connected_component_exceeds_runtime_limits"
        elif count==0: reason="empty_source_component"
        components.append({"unit_ids":sorted(component),"paths":paths,"chunks":count,"reason":reason})
    # Greedy packing of independent connected components. Never split a known edge.
    partitions=[]; blocked=[]
    for c in components:
        if c["reason"]:
            blocked.append(c); continue
        if (not partitions or len(partitions[-1]["unit_ids"])+len(c["unit_ids"])>MAX_UNITS
            or partitions[-1]["chunks"]+c["chunks"]>MAX_CHUNKS):
            partitions.append({"unit_ids":[],"paths":[],"chunks":0})
        target=partitions[-1]
        target["unit_ids"].extend(c["unit_ids"]); target["paths"].extend(c["paths"]); target["chunks"]+=c["chunks"]
    for p in partitions:
        p["paths"].sort(); p["unit_ids"].sort()
        p["partition_id"]=fingerprint({path:sha(files[path]) for path in p["paths"]})
    return {"files":len(files),"lines":migration["total_lines"],"units":len(units),
        "chunks":sum(chunks(s) for s in files.values()),"waves":migration["waves"],
        "partitions":partitions,"blocked_components":blocked,
        "source_manifest":{p:sha(s) for p,s in sorted(files.items())},
        "limits":{"max_units_per_run":MAX_UNITS,"max_chunks_per_snapshot":MAX_CHUNKS},
        "limitations":["Analysis uses heuristic literal dependency discovery.",
            "Independent components can be grouped; oversized connected components need decomposition.",
            "No inference or source execution during assessment. Context limits still apply to each job."],
        "deployment_allowed":False}
