from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import simpleSplit
ROOT=Path(__file__).resolve().parents[1]
pages=[
("No water flow / coffee not dispensing","water flow",None,[
"Switch the machine off and allow it to cool before checking the water tank.",
"Remove the water tank, fill it with fresh water to the MAX line, and reseat it firmly.",
"Turn the machine on and run the rinse cycle using the Rinse button."]),
("Connectivity and Bluetooth pairing","connectivity",None,[
"Enable Bluetooth on your phone and keep it within two metres of the AuraBrew X2.",
"Select Add machine in the AuraBrew app and choose AuraBrew X2."]),
("Factory reset","factory reset","reset_hold_seconds=5",[
"Hold the Reset button for 5 seconds until the display flashes."]),
("Cleaning and descaling","descaling",None,[
"Select Descale from the maintenance menu and follow the on-screen prompts.",
"Use only a descaling solution specified for AuraBrew X2."]),
("Firmware update","firmware update",None,[
"Open the AuraBrew app and select Settings, Machine, Firmware update.",
"Keep the machine connected to power and Wi-Fi until the update finishes."])
]
path=ROOT/"data/sample_docs/AuraBrew_Manual.pdf"
c=canvas.Canvas(str(path),pagesize=A4);w,h=A4
for i,(title,topic,fact,claims) in enumerate(pages,1):
 c.setFillColor(HexColor("#164d43"));c.rect(0,h-112,w,112,fill=1,stroke=0)
 c.setFillColor(HexColor("#ffffff"));c.setFont("Helvetica-Bold",25);c.drawString(42,h-49,"AuraBrew X2")
 c.setFont("Helvetica",12);c.drawString(42,h-76,"Owner manual | Fictional training product")
 c.setFillColor(HexColor("#1f2933"));c.setFont("Helvetica-Bold",18);c.drawString(42,h-156,title)
 y=h-194;c.setFont("Helvetica",12);c.drawString(42,y,"Topic: "+topic);y-=28
 if fact:c.drawString(42,y,"Fact: "+fact);y-=28
 for claim in claims:
  for line in simpleSplit("Claim: "+claim,"Helvetica",12,w-84):
   c.drawString(42,y,line);y-=19
  y-=18
 c.setStrokeColor(HexColor("#d9e2df"));c.line(42,60,w-42,60)
 c.setFont("Helvetica",10);c.drawString(42,42,"AuraBrew X2 | User documentation");c.drawRightString(w-42,42,f"Page {i}")
 c.showPage()
c.save();print(path)
