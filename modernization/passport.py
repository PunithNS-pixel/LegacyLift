"""Read-only evidence passport. A hash is a fingerprint, not a signature."""
import ast
from . import reviews,artifacts
from .llm import fingerprint

def interfaces(code):
    tree=ast.parse(code)
    functions=[]
    imports=[]
    for node in tree.body:
        if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)):
            functions.append({"name":node.name,"arguments": [a.arg for a in node.args.posonlyargs+node.args.args],
                              "keyword_only":[a.arg for a in node.args.kwonlyargs],
                              "variadic":bool(node.args.vararg or node.args.kwarg)})
    for node in ast.walk(tree):
        if isinstance(node,ast.Import): imports.extend(a.name for a in node.names)
        elif isinstance(node,ast.ImportFrom): imports.append("."*node.level+(node.module or ""))
    return {"functions":functions,"imports":sorted(set(imports)),
            "top_level_non_definition":any(not isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef,ast.Import,ast.ImportFrom)) for n in tree.body)}

def build(conn,run_id):
    view=reviews.overview(conn,run_id)
    generated=[u for u in view["units"] if u["state"]=="generated"]
    units=[]
    for u in view["units"]:
        item={k:u[k] for k in ("unit_id","files","wave","dependencies","state","revision","review_status","review_history")}
        if u["state"]=="generated":
            a=artifacts.read(conn,u["proposal_id"])
            item.update(proposal_id=u["proposal_id"],python_sha256=u["python_sha256"],
                        source_hashes=u["source_hashes"],model=a["evidence"].get("model"),
                        interfaces=interfaces(a["python_code"]))
        units.append(item)
    pass_count=sum(u["review_status"]=="assurance_pass_reported" for u in generated)
    all_reported=bool(generated) and view["status"]=="proposals_ready" and pass_count==len(generated)
    result={"format":"legacylift-migration-passport-v1","run_id":run_id,"repository_id":view["repository_id"],
        "generation_status":view["status"],"unit_count":len(units),"generated_units":len(generated),
        "assurance_pass_reports":pass_count,"all_generated_units_have_pass_reports":all_reported,
        "generation_counts":view["counts"],"review_counts":view["review_counts"],"units":units,
        "release_status":"blocked_pending_independent_release_review","deployment_allowed":False,
        "limitations":["Static interface inventory is not dependency linking or runtime validation.",
            "External report hashes are not proof of authenticity or independent verification.",
            "Data migration, security, operational readiness and integration evidence are not evaluated here."]}
    return {**result,"passport_sha256":fingerprint(result)}
