from pathlib import Path
import re
import zipfile
import xml.etree.ElementTree as ET
from typing import TypedDict

class Passage(TypedDict):
    id: str
    source: str
    location: str
    topic: str
    text: str
    claims: list[str]
    facts: dict[str,str]

def parse_block(source: str, location: str, text: str) -> Passage | None:
    """Read structured demo documents; unstructured prose becomes exact sentences."""
    topic = re.search(r"(?m)^Topic:\s*(.+)$", text)
    facts = dict(re.findall(r"(?m)^Fact:\s*([\w_]+)\s*=\s*(.+)$", text))
    claims=[]
    active=False
    for line in text.splitlines():
        line=line.strip()
        if line.startswith("Claim:"):
            claims.append(line.removeprefix("Claim:").strip())
            active=True
        elif line.startswith(("Topic:","Fact:","AuraBrew X2 |","Page ","#")):
            active=False
        elif line and active:
            claims[-1]+=" "+line
    if not claims:
        prose=" ".join(text.split())
        claims=[x.strip() for x in re.split(r"(?<=[.!?])\s+",prose) if x.strip()]
    if not claims: return None
    return {"id":source+"::"+location,"source":source,"location":location,"topic":topic[1].strip() if topic else location,
            "text":" ".join(claims),"claims":claims,"facts":facts}

def docx_blocks(path):
    """Extract text and heading-based metadata without an Office dependency."""
    ns={"w":"http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    with zipfile.ZipFile(path) as z:
        root=ET.fromstring(z.read("word/document.xml"))
    title="Section 1"; bodies=[];n=1
    for p in root.findall(".//w:p",ns):
        text="".join(t.text or "" for t in p.findall(".//w:t",ns)).strip()
        if not text: continue
        style=p.find("w:pPr/w:pStyle",ns)
        style_name=style.get("{"+ns["w"]+"}val","") if style is not None else ""
        if style_name.lower().startswith("heading"):
            if bodies:
                yield title,"\n".join(bodies);bodies=[];n+=1
            title=f"Section {n}: {text}"
        else: bodies.append(text)
    if bodies: yield title,"\n".join(bodies)

def load_documents(directory: Path) -> list[Passage]:
    records=[]
    for path in sorted(directory.iterdir()):
        if path.suffix.lower()==".pdf":
            import pymupdf
            with pymupdf.open(path) as doc:
                for n,page in enumerate(doc,1):
                    p=parse_block(path.name,f"p.{n}",page.get_text())
                    if p: records.append(p)
        elif path.suffix.lower()==".md":
            content=path.read_text(encoding="utf-8-sig")
            blocks=re.split(r"(?m)^##\s+",content)
            if len(blocks)==1:
                p=parse_block(path.name,"Section 1",content)
                if p: records.append(p)
            else:
                for block in blocks[1:]:
                    title,_,body=block.partition("\n")
                    location=title.split(" - ",1)[0].strip()
                    p=parse_block(path.name,location,body)
                    if p: records.append(p)
        elif path.suffix.lower()==".docx":
            for location,text in docx_blocks(path):
                p=parse_block(path.name,location,text)
                if p: records.append(p)
    if not records: raise ValueError("No indexed document sections")
    return records
