"""Generate a PNG representation of the same graph as docs/workflow.mmd."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from pathlib import Path
root=Path(__file__).resolve().parents[1]
fig,ax=plt.subplots(figsize=(15,7.3));fig.patch.set_facecolor("#f5f8f5");ax.set_facecolor("#f5f8f5")
ax.set_xlim(0,15);ax.set_ylim(0,7.3);ax.axis("off")
ax.text(.45,6.9,"AuraBrew Care | agent workflow",fontsize=22,weight="bold",color="#153b35")
ax.text(.47,6.52,"Source-grounded support with a bounded correction loop",fontsize=12,color="#527469")
def box(x,y,w,h,title,subtitle="",color="#ffffff",edge="#b9d5c7",ink="#153b35"):
    ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle="round,pad=0.03,rounding_size=0.14",facecolor=color,edgecolor=edge,lw=1.6))
    ax.text(x+w/2,y+h*(.63 if subtitle else .5),title,ha="center",va="center",fontsize=12.5,weight="bold",color=ink)
    if subtitle: ax.text(x+w/2,y+h*.27,subtitle,ha="center",va="center",fontsize=10,color=ink)
def arrow(a,b,label="",rad=0,color="#568678",offset=(0,0)):
    ax.add_patch(FancyArrowPatch(a,b,arrowstyle="-|>",mutation_scale=16,connectionstyle=f"arc3,rad={rad}",lw=1.8,color=color))
    if label:
        ax.text((a[0]+b[0])/2+offset[0],(a[1]+b[1])/2+offset[1],label,ha="center",va="center",fontsize=10,weight="normal",color=color,bbox=dict(facecolor="#f5f8f5",edgecolor="none",pad=3))
box(.4,3.6,2,1.0,"Question","Customer request")
box(2.8,3.6,2.1,1.0,"Triage Agent","Classification")
box(5.3,3.6,2.5,1.0,"FAISS RAG","Retrieve top-k")
box(5.3,5.1,2.5,.9,"Documents","PDF + Markdown")
box(8.2,3.6,2.6,1.0,"Troubleshooting","Source-backed draft")
box(11.2,3.6,2.9,1.0,"Policy Reviewer","Claim-by-claim check",color="#dcece3",edge="#6ca88e")
box(8.4,1.7,2.2,.95,"Revision","Maximum 2")
box(11.2,5.1,2.9,.9,"Cited answer",color="#d9efe2",edge="#6ca88e")
box(11.2,.5,2.9,.95,"Human review","Handoff summary",color="#fbe7d9",edge="#c99370",ink="#793f28")
for a,b in [((2.4,4.1),(2.8,4.1)),((4.9,4.1),(5.3,4.1)),((7.8,4.1),(8.2,4.1)),((10.8,4.1),(11.2,4.1)),((6.55,5.1),(6.55,4.6))]:arrow(a,b)
arrow((12.65,4.6),(12.65,5.1),"Approved",offset=(1.05,0))
arrow((11.2,3.75),(10.6,2.3),"Unsupported",rad=.12,offset=(.15,.20))
arrow((9.5,2.65),(9.5,3.6),"Retry",offset=(-.55,0))
arrow((12.65,3.6),(12.65,1.45),"Missing / conflict\nor max retries",offset=(1.25,0),color="#ab6347")
fig.savefig(root/"docs/workflow.png",dpi=180,bbox_inches="tight",pad_inches=.25)
plt.close(fig)

