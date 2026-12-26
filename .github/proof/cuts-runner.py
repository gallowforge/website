#!/usr/bin/env python3
"""Every prefix of an installer, byte by byte, piped into the runner's own sh. For a throwaway CI runner only.
usage: cuts-runner.py <script> <out.json>
A stand-in curl is first on PATH, so nothing is downloaded; uname, mktemp and the rest are the runner's own."""
import sys,os,subprocess,shutil,json,collections,glob,re,tempfile
assert os.environ.get("GITHUB_ACTIONS")=="true"
src=open(sys.argv[1],"rb").read(); outp=sys.argv[2]
ver=re.search(rb"VERSION:-([^}]+)\}",src).group(1).decode()
work=tempfile.mkdtemp(); mock=work+"/mock"; os.mkdir(mock)
open(mock+"/curl","w").write('#!/bin/sh\nurl=\nfor a in "$@"; do case "$a" in http*) url=$a;; esac; done\nname=${url##*/}\nprintf \'#!/bin/sh\\necho "fake %s"\\n\' "$name" > "$name"\n'); os.chmod(mock+"/curl",0o755)
NEW="linkerd-"+ver
def one(n):
    h=work+"/h"; shutil.rmtree(h,ignore_errors=True); os.makedirs(h); b=h+"/.linkerd2/bin"
    env={"HOME":h,"PATH":mock+":/usr/bin:/bin","TERM":"dumb"}
    try:
        r=subprocess.run(["sh"],input=src[:n],capture_output=True,timeout=30,env=env,cwd=work); rc=r.returncode; out=(r.stdout+r.stderr)[-300:].decode("utf-8","replace")
    except subprocess.TimeoutExpired: rc=-999; out="TIMEOUT"
    link=b+"/linkerd"; tgt=os.readlink(link) if os.path.islink(link) else None
    ok=tgt==b+"/"+NEW and os.access(tgt,os.X_OK)
    st="installed" if ok else ("binary present but not linked" if os.path.exists(b+"/"+NEW) else "not installed")
    left=glob.glob("/tmp/linkerd2.*"); files=[f for d in left for f in os.listdir(d)]
    if left: st+=", folder left in /tmp"+(" with the download" if files else "")
    for d in left: shutil.rmtree(d)
    return n,rc,st,out
R=[one(n) for n in range(1,len(src)+1)]
json.dump(R,open(outp,"w"))
c=collections.Counter((("exit 0" if r[1]==0 else "error"),r[2]) for r in R[:-1])
four=collections.Counter(("exit 0" if r[1]==0 else "error")+(", installed" if r[2].startswith("installed") else ", not installed") for r in R[:-1])
print(sys.argv[1],"| version",ver,"|",len(src),"bytes;",len(R)-1,"cuts")
for k,v in sorted(c.items()): print(f"  {v:5} {k[0]:7} {k[1]}")
print("  four classes:",dict(sorted(four.items())))
print("  folder left in /tmp:",sum("folder left" in r[2] for r in R[:-1]),"; with the download:",sum("with the download" in r[2] for r in R[:-1]))
print("  whole script: exit",R[-1][1],R[-1][2])
print("  cuts that are not 'error, not installed':",[(r[0],r[1],r[2]) for r in R[:-1] if r[1]==0 or r[2]!="not installed"][:40] if len(R)>0 and four["exit 0, not installed"]<30 else "(many)")
print("  error text at the middle cut:",repr(R[len(R)//2][3][-150:]))
