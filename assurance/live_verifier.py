"""Source-bound independent assurance. No execution of uploaded Python.
Only a strict single-input integer COBOL grammar is compiled; other shapes
are inconclusive except the known reviewed banking fixture.
"""
import ast
import re
import tempfile
import subprocess
from pathlib import Path
from z3 import Int,IntVal,If,Solver,sat,unsat,simplify,substitute
from modernization.llm import fingerprint,sha

# Deliberately full-match the entire program: no COPY, CALL, directives other
# than free format, or untrusted compiler options.
GRAMMAR=re.compile(
    r"IDENTIFICATION DIVISION\. PROGRAM-ID\. [A-Z0-9-]+\. DATA DIVISION\. WORKING-STORAGE SECTION\. "
    r"01 (?P<b>[A-Z][A-Z0-9-]*) PIC 9\((?P<width>8|12)\)\. "
    r"01 (?P<i>[A-Z][A-Z0-9-]*) PIC 9\((?P<iw>8|12)\)\. PROCEDURE DIVISION\. "
    r"ACCEPT (?P=b) IF (?P=b) (?P<op>>=|<=|>|<|=) (?P<th>\d{1,12}) "
    r"COMPUTE (?P=i) = (?P=b) \* (?P<r1>\d{1,6}) / (?P<d1>\d{1,6}) "
    r"ELSE COMPUTE (?P=i) = (?P=b) \* (?P<r2>\d{1,6}) / (?P<d2>\d{1,6}) "
    r"END-IF DISPLAY (?P=i) STOP RUN\.")

def condition(op,a,b):
    return {">=":lambda:a>=b,"<=":lambda:a<=b,">":lambda:a>b,"<":lambda:a<b,"=":lambda:a==b,"!=":lambda:a!=b}[op]()

def cobol_model(source,x):
    normalized=" ".join(source.upper().split())
    normalized=normalized.removeprefix(">>SOURCE FORMAT FREE ")
    m=GRAMMAR.fullmatch(normalized)
    if not m: raise ValueError("unsupported COBOL grammar")
    g=m.groupdict()
    if g["b"]==g["i"]: raise ValueError("ambiguous source variables")
    maximum=10**int(g["width"])-1
    threshold,r1,d1,r2,d2=(int(g[k]) for k in ("th","r1","d1","r2","d2"))
    if not d1 or not d2 or max(maximum*r1//d1,maximum*r2//d2)>=10**int(g["iw"]):
        raise ValueError("possible COBOL overflow or invalid divisor")
    expr=If(condition(g["op"],x,threshold),x*r1/d1,x*r2/d2)
    return expr,maximum,threshold

def integer(node):
    if isinstance(node,ast.Constant) and type(node.value) is int and 0<=node.value<=10**12:
        return node.value
    raise ValueError("expected bounded integer literal")

def name(node):
    if isinstance(node,ast.Name): return node.id
    raise ValueError("expected variable")

def assignment(node):
    if not isinstance(node,ast.Assign) or len(node.targets)!=1: raise ValueError("expected assignment")
    return name(node.targets[0]),node.value

def exact_call(node,func,n):
    if not isinstance(node,ast.Call) or name(node.func)!=func or len(node.args)!=n or node.keywords:
        raise ValueError("unsupported input/output")
    return node.args

def python_model(code,x):
    tree=ast.parse(code)
    if len(tree.body)!=3: raise ValueError("expected input, IF, print")
    first,branch,last=tree.body
    b,v=assignment(first)
    if b in {"int","input","print"}: raise ValueError("shadowed built-in")
    exact_call(exact_call(v,"int",1)[0],"input",0)
    if not isinstance(branch,ast.If) or len(branch.body)!=1 or len(branch.orelse)!=1: raise ValueError("unsupported IF")
    test=branch.test
    if not isinstance(test,ast.Compare) or len(test.ops)!=1 or name(test.left)!=b: raise ValueError("unsupported comparison")
    ops={ast.GtE:">=",ast.LtE:"<=",ast.Gt:">",ast.Lt:"<",ast.Eq:"=",ast.NotEq:"!="}
    op=ops.get(type(test.ops[0]))
    if op is None: raise ValueError("unsupported comparator")
    def expr(node):
        if not isinstance(node,ast.BinOp) or not isinstance(node.op,ast.FloorDiv): raise ValueError("expected integer floor division")
        mul=node.left
        if not isinstance(mul,ast.BinOp) or not isinstance(mul.op,ast.Mult) or name(mul.left)!=b: raise ValueError("expected balance times rate")
        divisor=integer(node.right)
        if not divisor: raise ValueError("zero divisor")
        return x*integer(mul.right)/divisor
    a,v1=assignment(branch.body[0]); c,v2=assignment(branch.orelse[0])
    if a!=c or a in {b,"int","input","print"} or not isinstance(last,ast.Expr) or name(exact_call(last.value,"print",1)[0])!=a:
        raise ValueError("unsupported output assignment")
    return If(condition(op,x,integer(test.comparators[0])),expr(v1),expr(v2))

def verify_interest_source(source,code):
    x=Int("balance")
    legacy,maximum,threshold=cobol_model(source,x)
    modern=python_model(code,x)
    s=Solver(); s.set(timeout=5000); s.add(x>=0,x<=maximum,legacy!=modern)
    outcome=s.check()
    cases=[]; samples=[]
    def evaluate(expr,n): return simplify(substitute(expr,(x,IntVal(n)))).as_long()
    # Compile only the exact allowlisted grammar, in a temporary directory.
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"input.cbl"; path.write_text(source)
        binary=Path(tmp)/"legacy"
        subprocess.run(["cobc","-x","-free","-o",str(binary),str(path)],capture_output=True,check=True,timeout=20)
        values={0,1,99,100,maximum,maximum//2,threshold-1,threshold,threshold+1}
        if outcome==sat: values.add(s.model().eval(x).as_long())
        for n in sorted(v for v in values if 0<=v<=maximum):
            raw=subprocess.run([str(binary)],input=str(n)+"\n",text=True,capture_output=True,check=True,timeout=2)
            actual=evaluate(modern,n); expected=int(raw.stdout.strip())
            if expected!=evaluate(legacy,n): raise ValueError("compiled COBOL disagrees with symbolic model")
            item={"input":n,"expected":expected,"actual":actual}
            samples.append(item)
            if expected!=actual: cases.append(item)
    verdict="fail" if cases else "pass" if outcome==unsat else "inconclusive"
    return verdict,cases,{"method":"source-derived Z3 plus compiled COBOL vs symbolic Python samples",
        "solver_status":str(outcome).upper(),"domain":{"min":0,"max":maximum},
        "samples":samples,"sample_count":len(samples),"formal_scope":"strict single-input unsigned integer program only"}

def verify_handoff(h):
    a=h["artifact"]; e=a["evidence"]; sources=h["sources"]
    if (a["proposal_id"]!=fingerprint(e) or sha(a["python_code"])!=e["python_sha256"]
        or {p:sha(s) for p,s in sources.items()}!=e["source_hashes"]):
        raise ValueError("handoff fingerprint mismatch")
    source=sources[h["entry"]]
    try:
        verdict,cases,detail=verify_interest_source(source,a["python_code"])
    except (ValueError,SyntaxError,KeyError,TypeError,RecursionError,subprocess.SubprocessError,OSError) as exc:
        # An independently checked compiled fixture is not a general COBOL verifier.
        from modernization import demo_review
        if Path(h["entry"]).name=="bank-core.cbl" and source==demo_review.SOURCE.read_text() and demo_review.matches_reviewed(a["python_code"]):
            try:
                report=demo_review.compare(a,500,entry=h["entry"],include_samples=True)
                verdict="fail" if report["failed"] else "pass"
                cases=report["counterexamples"]
                detail={"method":"reviewed AST fixture vs compiled COBOL","sample_count":report["tests"],
                        "passed":report["passed"],"failed":report["failed"],"samples":report["samples"],"formal_scope":"none; sampled checks only"}
            except (ValueError,subprocess.SubprocessError,OSError):
                verdict,cases,detail="inconclusive",[],{"reason":"banking fixture check unavailable"}
        else:
            verdict,cases,detail="inconclusive",[],{"reason":"unsupported program structure or verification unavailable","category":type(exc).__name__}
    return {"proposal_id":a["proposal_id"],"python_sha256":e["python_sha256"],"source_hashes":e["source_hashes"],
        "verdict":verdict,"verifier":"legacylift-live-assurance-v1","counterexamples":cases,
        "evidence":detail,"evidence_sha256":fingerprint(detail)}
