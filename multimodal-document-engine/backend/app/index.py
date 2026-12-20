from functools import lru_cache
import re, threading
from .config import STORE
lock=threading.RLock()
@lru_cache
def model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer('all-MiniLM-L6-v2')
@lru_cache
def chroma():
    import chromadb
    return chromadb.PersistentClient(path=str(STORE/'chroma'))
def collection(doc): return chroma().get_or_create_collection('doc_'+doc,metadata={'hnsw:space':'cosine'})
def embed(texts):
    with lock: return model().encode(texts,normalize_embeddings=True).tolist()
def index(doc,chunks):
    col=collection(doc)
    for i in range(0,len(chunks),64):
        batch=chunks[i:i+64]; texts=[c['content'] for c in batch]
        col.upsert(ids=[c['chunk_id'] for c in batch],documents=texts,embeddings=embed(texts))
def tokens(s): return re.findall(r'\w+(?:[.,]\d+)?',s.lower())
def rrf(rankings):
    scores={}
    for ranking in rankings:
        for i,key in enumerate(ranking): scores[key]=scores.get(key,0)+1/(60+i+1)
    return sorted(scores,key=scores.get,reverse=True)
def retrieve(doc,chunks,question,k):
    from rank_bm25 import BM25Okapi
    if not chunks: return []
    ids=collection(doc).query(query_embeddings=embed([question]),n_results=min(k,len(chunks)))['ids'][0]
    bm=BM25Okapi([tokens(c['content']) or ['empty'] for c in chunks]); scores=bm.get_scores(tokens(question))
    kw=[chunks[i]['chunk_id'] for i in sorted(range(len(chunks)),key=lambda i:scores[i],reverse=True)[:k] if scores[i]>0]
    lookup={c['chunk_id']:c for c in chunks}
    return [lookup[i] for i in rrf([ids,kw])[:k] if i in lookup]
