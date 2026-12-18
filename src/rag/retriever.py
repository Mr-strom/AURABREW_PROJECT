"""Local cosine retrieval. FAISS is the submission backend; NumPy is a real diagnostic fallback."""
from pathlib import Path
import hashlib, json, os, re
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import FeatureUnion
from sklearn.preprocessing import normalize
from .ingest import load_documents

ROOT=Path(__file__).resolve().parents[2]
def clean_query(text):
    text=re.sub(r"\baurabrew\b|\bx2\b|\b\d{4}-\d{2}-\d{2}\b"," ",text,flags=re.I)
    return text.strip()

class Retriever:
    def __init__(self, directory=ROOT/"data/sample_docs", cache=ROOT/"data/vector_db", backend=None):
        self.records=load_documents(Path(directory))
        self.threshold=float(os.getenv("SIMILARITY_THRESHOLD","0.20"))
        self.backend=backend or os.getenv("VECTOR_BACKEND","auto")
        self.vectorizer=FeatureUnion([
            ("words",TfidfVectorizer(ngram_range=(1,2),stop_words="english",sublinear_tf=True)),
            ("chars",TfidfVectorizer(analyzer="char_wb",ngram_range=(3,4),min_df=1))
        ],transformer_weights={"words":1.0,"chars":0.35})
        corpus=[(p["topic"]+" ")*3+p["text"] for p in self.records]
        self.matrix=np.ascontiguousarray(normalize(self.vectorizer.fit_transform(corpus)).toarray(),dtype=np.float32)
        cache=Path(cache);cache.mkdir(parents=True,exist_ok=True)
        digest=hashlib.sha256(json.dumps(self.records,sort_keys=True).encode()).hexdigest()
        self.index=None
        if self.backend in ("auto","faiss"):
            try:
                import faiss
                self.index=faiss.IndexFlatIP(self.matrix.shape[1])
                self.index.add(self.matrix)
                faiss.write_index(self.index,str(cache/"index.faiss"))
                self.backend="faiss"
            except ImportError:
                if self.backend=="faiss": raise RuntimeError("Install faiss-cpu to use the required submission index")
                self.backend="numpy-diagnostic"
        else:
            if self.backend!="numpy-diagnostic": raise ValueError("Invalid vector backend")
        if self.backend=="numpy-diagnostic":
            np.save(cache/"vectors.npy",self.matrix)
        (cache/"metadata.json").write_text(json.dumps({"corpus_hash":digest,"backend":self.backend,"records":self.records},indent=2),encoding="utf-8")
    def search(self, query: str, k=5) -> list[dict]:
        q=np.ascontiguousarray(normalize(self.vectorizer.transform([clean_query(query)])).toarray(),dtype=np.float32)
        if not np.any(q): return []
        k=min(k,len(self.records))
        if self.index is not None:
            scores, ids=self.index.search(q,k)
            pairs=zip(scores[0],ids[0])
        else:
            scores=(self.matrix@q[0]);ids=np.argsort(-scores,kind="stable")[:k]
            pairs=((scores[i],i) for i in ids)
        return [{**self.records[int(i)],"score":round(float(s),4)} for s,i in pairs if i>=0 and s>0]
    def policy(self):
        return [p for p in self.records if p["source"]=="Warranty_Policy.md"]
