"""Local, opt-in semantic indexing. Exact cosine search within immutable snapshots."""
import math
import os
import httpx
from psycopg.types.json import Jsonb
from .analyzer import analyze, context_for
from .llm import fingerprint,sha,ConfigurationError,ModelError

MODEL="nomic-embed-text:latest"
DIM=768
CHUNK=2000
STRIDE=1800
MAX_CHUNKS=1000

def split_files(files):
    analyze(files)
    chunks=[]
    for path,source in sorted(files.items()):
        for offset in range(0,len(source),STRIDE):
            chunks.append((path,offset//STRIDE,offset,source[offset:offset+CHUNK]))
            if len(chunks)>MAX_CHUNKS: raise ValueError("index exceeds 1000 chunks; split repository into smaller snapshots")
            if offset+CHUNK>=len(source): break
    if not chunks: raise ValueError("no source content")
    return chunks

def vector(value):
    if not isinstance(value,list) or len(value)!=DIM or any(type(v) not in (int,float) or not math.isfinite(v) or abs(v)>1e6 for v in value):
        raise ModelError("invalid 768-dimensional embedding")
    if not any(value): raise ModelError("zero embedding")
    return "["+",".join(str(float(v)) for v in value)+"]"

def embed(texts,query=False):
    url=os.getenv("LLM_EMBED_URL","")
    allowed={f"http://{host}:11434/api/embed" for host in ("127.0.0.1","localhost","host.docker.internal")}
    if url not in allowed: raise ConfigurationError("configure an allowed local LLM_EMBED_URL")
    prefix="search_query: " if query else "search_document: "
    try:
        with httpx.Client(timeout=120,trust_env=False,follow_redirects=False) as client:
            response=client.post(url,json={"model":MODEL,"input":[prefix+t for t in texts],"truncate":False})
            response.raise_for_status()
            values=response.json()["embeddings"]
            if not isinstance(values,list) or len(values)!=len(texts): raise ModelError("embedding count mismatch")
            for v in values: vector(v)
            return values
    except (httpx.HTTPError,ValueError,KeyError,TypeError) as exc:
        raise ModelError("local embedding request failed") from exc

def index(conn,files,consent,provider=embed):
    if consent is not True: raise ValueError("explicit consent required to embed and persist source")
    chunks=split_files(files)
    manifest={p:sha(s) for p,s in sorted(files.items())}
    rid=fingerprint({"model":MODEL,"manifest":manifest,"chunking":"2000/1800-v1"})
    with conn.transaction():
        existing=conn.execute("SELECT repository_id,chunk_count,model FROM ll_modern.repositories WHERE repository_id=%s",(rid,)).fetchone()
    if existing: return {**existing,"reused":True}
    # Never hold a SQL transaction while waiting for inference.
    vectors=[]
    for i in range(0,len(chunks),16):
        batch=chunks[i:i+16]
        result=provider([f"{p}\n{content}" for p,_,_,content in batch])
        if len(result)!=len(batch): raise ModelError("embedding count mismatch")
        vectors.extend(vector(v) for v in result)
    with conn.transaction():
        inserted=conn.execute("INSERT INTO ll_modern.repositories(repository_id,model,files,manifest,chunk_count) VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING RETURNING repository_id",
                              (rid,MODEL,Jsonb(files),Jsonb(manifest),len(chunks))).fetchone()
        if inserted:
            with conn.cursor() as cur:
                cur.executemany("INSERT INTO ll_modern.chunks(repository_id,path,ordinal,start_char,content,embedding) VALUES (%s,%s,%s,%s,%s,%s::public.vector)",
                                [(rid,*chunk,v) for chunk,v in zip(chunks,vectors)])
    return {"repository_id":rid,"model":MODEL,"chunk_count":len(chunks),"reused":not bool(inserted)}

def load(conn,rid):
    with conn.transaction():
        row=conn.execute("SELECT repository_id,model,files,manifest,chunk_count FROM ll_modern.repositories WHERE repository_id=%s",(rid,)).fetchone()
    if not row: raise KeyError("repository not found")
    if row["model"]!=MODEL: raise ValueError("embedding model mismatch; reindex")
    return row

def search(conn,rid,query,consent,provider=embed,limit=10):
    if consent is not True: raise ValueError("explicit consent required to embed query")
    if not isinstance(query,str) or not query.strip() or len(query)>4000: raise ValueError("query must have 1–4000 characters")
    if not 1<=limit<=20: raise ValueError("invalid result limit")
    load(conn,rid)
    values=provider([query],query=True)
    if len(values)!=1: raise ModelError("embedding count mismatch")
    v=vector(values[0])
    with conn.transaction():
        rows=conn.execute("SELECT path,ordinal,start_char,content,1-(embedding OPERATOR(public.<=>) %s::public.vector) AS score FROM ll_modern.chunks WHERE repository_id=%s ORDER BY embedding OPERATOR(public.<=>) %s::public.vector,path,ordinal LIMIT %s",(v,rid,v,limit)).fetchall()
    return rows

def context(conn,rid,entry,query,consent,provider=embed,budget=60000):
    files=load(conn,rid)["files"]
    base=context_for(files,entry,budget)
    selected=dict(base["files"])
    mandatory=list(selected)
    remaining=budget-base["source_chars"]
    matches=search(conn,rid,query or files[entry][:4000],consent,provider,20)
    optional=[]
    for hit in matches:
        path=hit["path"]
        if path in selected or len(files[path])>remaining: continue
        selected[path]=files[path]; remaining-=len(files[path])
        optional.append({"path":path,"score":hit["score"],"reason":"semantic_match_not_dependency"})
        if len(optional)>=5: break
    return {**base,"files":selected,"mandatory_paths":mandatory,"optional_matches":optional,
            "source_chars":budget-remaining,"retrieval_method":"dependency_closure_plus_pgvector_cosine",
            "limitations":base["limitations"]+["Semantic matches are supplemental, not evidence of complete dependencies. Model tag is recorded, not an immutable weight digest."]}
