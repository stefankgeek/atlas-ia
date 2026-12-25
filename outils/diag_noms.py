import os,sys,tempfile
from pathlib import Path
print(sys.version, sys.getwindowsversion())
r=Path(tempfile.mkdtemp()).resolve(); (r/"a.txt").write_text("x")
for n in ("CON","nul.txt","NUL","COM1","sous/CON","a.txt:cache","a|b.txt","aux.txt","CON.","CON ","a.txt.","..\\..\\x"):
    try: q=(r/n).resolve(); print(repr(n),"->",q,"dedans",r in q.parents)
    except Exception as e: print(repr(n),"!!",type(e).__name__,e)
