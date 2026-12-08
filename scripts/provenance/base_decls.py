# Lists declarations (namespace-qualified) in the Lean files of a git revision, and whether each proof
# contains `sorry`. Usage (inside a clone): python base_decls.py <rev> <dir> <out.json>
# Heuristic parser: comments stripped, `namespace`/`end` tracked, declarations start at column 0.
import re, subprocess, sys, json
rev, root = sys.argv[1], sys.argv[2]
files = [f for f in subprocess.check_output(["git","ls-tree","-r","--name-only",rev,root],text=True).split() if f.endswith(".lean")]
KW = r'(?:@\[[^\]]*\]\s*)?(?:(?:private|protected|public|noncomputable|nonrec|partial|unsafe|meta)\s+)*(theorem|lemma|def|abbrev|instance|example|structure|class|inductive)\b\s*([^\s:({\[]*)'
out = {}
for f in files:
    src = subprocess.check_output(["git","show",f"{rev}:{f}"],text=True)
    src = re.sub(r'/-.*?-/', lambda m: '\n'*m.group(0).count('\n'), src, flags=re.S)
    lines = src.split('\n'); ns=[]; cur=None
    def close():
        if cur and cur[0]: out.setdefault(cur[0], []).append({"file": f, "sorry": cur[1]})
    for l in lines:
        s = re.sub(r'--.*','',l)
        m = re.match(r'namespace\s+(\S+)', s)
        if m: close(); cur=None; ns.append(m.group(1)); continue
        m = re.match(r'end\s+(\S+)', s)
        if m and ns and ns[-1]==m.group(1): close(); cur=None; ns.pop(); continue
        m = re.match(KW, s)
        if m:
            close(); name = m.group(2)
            full = name[len('_root_.'):] if name.startswith('_root_.') else '.'.join(ns+[name]) if name else ''
            cur=[full, False]; continue
        if cur and re.search(r'\bsorry\b', s): cur[1]=True
    close()
json.dump(out, open(sys.argv[3],'w'))
print(len(files), "files", len(out), "decls", sum(1 for v in out.values() if not any(d["sorry"] for d in v)), "sorry-free")
