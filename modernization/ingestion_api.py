from fastapi import APIRouter,Depends,Request,HTTPException
from starlette.concurrency import run_in_threadpool
from modern_bank.api import auth
from . import ingestion,semantic
from .semantic_api import call

router=APIRouter(prefix="/api",dependencies=[Depends(auth)])

async def archive(request,suffixes=ingestion.SUFFIXES):
    data=bytearray()
    async for chunk in request.stream():
        if len(data)+len(chunk)>ingestion.MAX_ARCHIVE:
            raise HTTPException(413,"ZIP exceeds 24 MB")
        data.extend(chunk)
    try: return await run_in_threadpool(ingestion.read_archive,bytes(data),suffixes)
    except ValueError as exc: raise HTTPException(400,str(exc)) from exc

@router.post("/repositories/assess-zip")
async def assess_zip(request:Request):
    files,inventory=await archive(request)
    try: report=await run_in_threadpool(ingestion.assess,files)
    except ValueError as exc: raise HTTPException(400,str(exc)) from exc
    return {**report,"archive_inventory":inventory}

@router.post("/repositories/index-zip")
async def index_zip(request:Request,partition_id:str,consent:bool=False):
    if not consent: raise HTTPException(400,"explicit source consent required")
    files,inventory=await archive(request)
    try: report=await run_in_threadpool(ingestion.assess,files)
    except ValueError as exc: raise HTTPException(400,str(exc)) from exc
    part=next((p for p in report["partitions"] if p["partition_id"]==partition_id),None)
    if not part: raise HTTPException(400,"partition unavailable or archive changed")
    selected={p:files[p] for p in part["paths"]}
    result=await run_in_threadpool(call,semantic.index,selected,True)
    return {**result,"partition_id":partition_id,"archive_inventory":inventory}
