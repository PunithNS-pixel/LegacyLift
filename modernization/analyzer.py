"""Conservative COBOL source inventory and literal dependency discovery.
Not a full COBOL parser: dynamic calls, dialects and preprocessing require review.
"""
import hashlib
import re
from pathlib import PurePosixPath

PROGRAM = re.compile(r'\bPROGRAM-ID\s*\.\s*([\w-]+)', re.I)
CALL = re.compile(r'''\bCALL\s+(?:"([^"\n]+)"|'([^'\n]+)'|([\w-]+))''', re.I)
COPY = re.compile(r'''\bCOPY\s+(?:"([^"\n]+)"|'([^'\n]+)'|([\w-]+))''', re.I)


def analyze(files: dict[str, str]) -> dict:
    if not files or len(files) > 5000:
        raise ValueError('provide 1–5000 source files')
    if sum(len(v.encode('utf-8')) for v in files.values()) > 20_000_000:
        raise ValueError('source exceeds 20 MB request limit')
    nodes, programs, copybooks, raw_edges = [], {}, {}, []
    for path, source in sorted(files.items()):
        p = PurePosixPath(path)
        if p.is_absolute() or '..' in p.parts or '\\' in path or p.suffix.lower() not in {'.cob', '.cbl', '.cpy'}:
            raise ValueError(f'invalid COBOL path: {path}')
        # Free-format comments and conventional fixed-format comment records.
        lines = [line.split('*>', 1)[0] for line in source.splitlines()
                 if not (len(line)>6 and (not line[:6].strip() or line[:6].strip().isdigit()) and line[6] in '*/')]
        clean = '\n'.join(lines)
        ids = [m.group(1).upper() for m in PROGRAM.finditer(clean)]
        nodes.append({'path':path,'program_ids':ids,'lines':len(source.splitlines()),
                      'sha256':hashlib.sha256(source.encode()).hexdigest()})
        for pid in ids:
            programs.setdefault(pid, []).append(path)
        if p.suffix.lower()=='.cpy':
            copybooks.setdefault(p.stem.upper(), []).append(path)
        for kind, pattern in [('CALL', CALL), ('COPY', COPY)]:
            for m in pattern.finditer(clean):
                name = next(g for g in m.groups() if g is not None)
                dynamic = kind=='CALL' and m.group(3) is not None
                raw_edges.append((path,kind,name,dynamic))
    edges, unresolved = [], []
    for path,kind,name,dynamic in raw_edges:
        index = programs if kind=='CALL' else copybooks
        key = name.upper() if kind=='CALL' else PurePosixPath(name).stem.upper()
        candidates = [] if dynamic else sorted(set(index.get(key, [])))
        record = {'source':path,'kind':kind,'symbol':name}
        if len(candidates)==1:
            edges.append({**record,'target':candidates[0]})
        else:
            unresolved.append({**record,'reason':'dynamic_call' if dynamic else 'ambiguous' if candidates else 'missing','candidates':candidates})
    return {'nodes':nodes,'edges':edges,'unresolved':unresolved,'total_lines':sum(n['lines'] for n in nodes),
            'limitations':['Heuristic source inventory; not a compiler AST.','Comments, nested programs, fixed-format continuation, conditional compilation and dialects may require a real parser.','Unresolved dependencies require review.']}


def context_for(files: dict[str,str], entry: str, max_chars: int = 60000) -> dict:
    graph=analyze(files)
    if entry not in files:
        raise ValueError('entry not in repository')
    adjacency={path:[] for path in files}
    for edge in graph['edges']:
        adjacency[edge['source']].append(edge['target'])
    seen=set(); stack=[entry]; ordered=[]
    while stack:
        path=stack.pop()
        if path in seen: continue
        seen.add(path); ordered.append(path)
        stack.extend(reversed(sorted(adjacency[path])))
    size=sum(len(files[path]) for path in ordered)
    if size>max_chars:
        raise ValueError('dependency closure exceeds context budget; decompose or review; no silent truncation')
    return {'entry':entry,'files':{p:files[p] for p in ordered},'source_chars':size,
            'unresolved':[e for e in graph['unresolved'] if e['source'] in seen],
            'limitations':graph['limitations']}
