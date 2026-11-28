"""Produce an evidence report without treating absent results as passing."""
import argparse, hashlib, json, datetime
from pathlib import Path
from xml.sax.saxutils import escape

def build(reconciliation, attachments, output):
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet
    r=json.loads(reconciliation.read_text())
    records=[]
    for label,path in attachments:
        p=Path(path)
        records.append({"kind":label,"filename":p.name,"sha256":hashlib.sha256(p.read_bytes()).hexdigest()})
    evidence={"created_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"reconciliation":r,"attachments":records,"human_approval":"PENDING","migration_approval":"NOT APPROVED","limitations":["Synthetic fixture adapter only","External evidence hashes establish file identity, not correctness","Independent verification and human review required"]}
    output.mkdir(parents=True,exist_ok=True)
    (output/"passport.json").write_text(json.dumps(evidence,indent=2))
    styles=getSampleStyleSheet()
    story=[Paragraph("LegacyLift | Migration Passport",styles["Title"]),Paragraph("Engineering evidence report - not accredited certification",styles["Normal"])]
    for title,value in evidence.items():
        story.extend([Spacer(1,12),Paragraph(escape(title),styles["Heading2"])])
        for line in json.dumps(value,indent=2).splitlines():
            story.append(Paragraph(escape(line),styles["Code"]))
    SimpleDocTemplate(str(output/"passport.pdf")).build(story)
    return evidence

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("reconciliation",type=Path)
    p.add_argument("--attach",action="append",default=[],help="kind=path; source/target code, logs, Z3, mutation, repair history")
    p.add_argument("--output",type=Path,default=Path("output/passport"))
    a=p.parse_args()
    build(a.reconciliation,[x.split("=",1) for x in a.attach],a.output)
