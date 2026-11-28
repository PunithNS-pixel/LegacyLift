"""Restricted, line-oriented COBOL rule parser. Never a full compiler.
Unsupported input remains visible and blocks readiness for formal modeling.
"""
import re
import hashlib

IDENT = r"[A-Z][A-Z0-9-]*"
ATOM = rf"(?:{IDENT}|\d+)"
COND = re.compile(rf"IF\s+({IDENT})\s*(>=|<=|<>|=|>|<)\s*({ATOM})")
COMPUTE = re.compile(rf"COMPUTE\s+({IDENT})\s*=\s*({ATOM}(?:\s*[+\-*/]\s*{ATOM})*)")
FIELD = re.compile(rf"(?:01|05|10|15|20|77)\s+({IDENT})\s+PIC(?:TURE)?\s+(9(?:\(\d+\))?)\.")
IO = re.compile(rf"(ACCEPT|DISPLAY)\s+({IDENT})")

def parse(source: str, path: str = "source.cbl") -> dict:
    if len(source) > 200000:
        raise ValueError("structured parser limit is 200000 characters per file")
    root, fields, diagnostics, rules = [], [], [], []
    stack = []
    body = root
    procedure = False
    program = None
    stopped = False
    for line_no, raw in enumerate(source.splitlines(), 1):
        line = raw.strip().upper()
        if not line or line.startswith("*>"):
            continue
        if line == ">>SOURCE FORMAT FREE":
            continue
        if line.startswith(">>"):
            diagnostics.append({"line":line_no,"reason":"unsupported directive","source":raw})
            continue
        if not procedure:
            if line == "PROCEDURE DIVISION.":
                procedure = True
                continue
            m = re.fullmatch(rf"PROGRAM-ID\.\s*({IDENT})\.", line)
            if m:
                if program is not None:
                    diagnostics.append({"line":line_no,"reason":"multiple programs","source":raw})
                program = m[1]
                continue
            m = FIELD.fullmatch(line)
            if m:
                digits = int(m[2][2:-1]) if "(" in m[2] else 1
                if digits < 1 or digits > 18 or any(f["name"] == m[1] for f in fields):
                    diagnostics.append({"line":line_no,"reason":"unsupported or duplicate numeric field","source":raw})
                else:
                    fields.append({"name":m[1],"digits":digits,"line":line_no})
                continue
            if line in {"IDENTIFICATION DIVISION.","DATA DIVISION.","WORKING-STORAGE SECTION."}:
                continue
            diagnostics.append({"line":line_no,"reason":"unsupported declaration","source":raw})
            continue
        if stopped:
            diagnostics.append({"line":line_no,"reason":"source after STOP RUN","source":raw})
            continue
        cond = COND.fullmatch(line)
        if cond:
            if len(stack) >= 100:
                raise ValueError("nested IF limit exceeded")
            node = {"type":"if","line":line_no,"condition":{"left":cond[1],"operator":cond[2],"right":cond[3]},"then":[],"else":[]}
            body.append(node)
            stack.append((node,body,False))
            body = node["then"]
            continue
        if line == "ELSE" and stack and not stack[-1][2]:
            node,parent,_ = stack[-1]
            stack[-1] = (node,parent,True)
            body = node["else"]
            continue
        if line == "END-IF" and stack:
            node,body,_ = stack.pop()
            node["end_line"] = line_no
            rules.append({"rule_id":f"{path}:{node['line']}","source_path":path,"start_line":node["line"],"end_line":line_no,
                          "condition":node["condition"],"then":node["then"],"else":node["else"],"status":"extracted_not_verified"})
            continue
        m = COMPUTE.fullmatch(line)
        if m:
            body.append({"type":"compute","line":line_no,"target":m[1],"expression":m[2]})
            continue
        m = IO.fullmatch(line)
        if m:
            body.append({"type":m[1].lower(),"line":line_no,"field":m[2]})
            continue
        if line == "STOP RUN." and not stack:
            body.append({"type":"stop","line":line_no})
            stopped = True
            continue
        diagnostics.append({"line":line_no,"reason":"unsupported statement or malformed block","source":raw})
    if stack:
        diagnostics.append({"line":stack[-1][0]["line"],"reason":"unclosed IF"})
    if not program or not procedure or not stopped:
        diagnostics.append({"line":0,"reason":"missing PROGRAM-ID, PROCEDURE DIVISION or STOP RUN"})
    # Check all identifiers against declarations, including expression operands.
    declared = {f["name"] for f in fields}
    todo = list(root)
    while todo:
        node = todo.pop()
        names = []
        if node["type"] == "if":
            names = [node["condition"]["left"],node["condition"]["right"]]
            todo.extend(node["then"]); todo.extend(node["else"])
        elif node["type"] == "compute":
            names = [node["target"]] + re.findall(IDENT,node["expression"])
        elif node["type"] in {"accept","display"}:
            names = [node["field"]]
        for name in names:
            if not name.isdigit() and name not in declared:
                diagnostics.append({"line":node["line"],"reason":"undeclared identifier","identifier":name})
    return {"path":path,"program_id":program,"sha256":hashlib.sha256(source.encode()).hexdigest(),
            "fields":fields,"ast":root,"rules":sorted(rules,key=lambda r:r["start_line"]),
            "diagnostics":diagnostics,"status":"review_required" if diagnostics else "parsed_subset",
            "verification_status":"unverified",
            "scope":"Free-format, one statement per line, unsigned numeric fields, simple IF/ELSE and COMPUTE. No preprocessing, arithmetic semantics, execution or proof."}
