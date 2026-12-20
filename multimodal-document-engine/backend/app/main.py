import hashlib,uuid,shutil,os,json,logging,threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path
import fitz
from fastapi import FastAPI,UploadFile,File,HTTPException
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from .config import STORE,MAX_MB,MAX_PAGES
from .database import db,init,get,metric
from .ingestion import ingest
from .schemas import Question
from .workflow import run
logging.basicConfig(level=logging.INFO)
executor=ThreadPoolExecutor(max_workers=2); slots=threading.BoundedSemaphore(6); guard=threading.RLock(); active={}
@asynccontextmanager
async def lifespan(app):
    init()
    with db() as c: c.execute("UPDATE documents SET status='failed',error='Interrupted by restart' WHERE status IN ('pending','processing')")
    yield
app=FastAPI(title='Multimodal Document Intelligence',lifespan=lifespan)
app.add_middleware(CORSMiddleware,allow_origins=['http://localhost:5173','http://127.0.0.1:5173'],allow_methods=['*'],allow_headers=['*'])
def require(doc):
    row=get(doc)
    if not row: raise HTTPException(404,'Document not found')
    return row
@app.get('/health')
def health(): return {'status':'ok','gemini_configured':bool(os.getenv('GEMINI_API_KEY'))}
@app.post('/api/documents',status_code=202)
def upload(file:UploadFile=File(...)):
    name=Path((file.filename or '').replace('\\','/')).name
    if not name.lower().endswith('.pdf'): raise HTTPException(415,'PDF required')
    data=file.file.read(MAX_MB*1024*1024+1)
    if len(data)>MAX_MB*1024*1024: raise HTTPException(413,'File too large')
    try:
        with fitz.open(stream=data,filetype='pdf') as pdf:
            if not pdf.is_pdf or pdf.needs_pass or not 0<len(pdf)<=MAX_PAGES: raise ValueError()
            pages=len(pdf)
    except Exception: raise HTTPException(400,'Invalid, encrypted, empty or oversized PDF')
    digest=hashlib.sha256(data).hexdigest()
    with guard:
        with db() as c:
            existing=c.execute('SELECT * FROM documents WHERE hash=?',(digest,)).fetchone()
            if existing: return dict(existing)
        if not slots.acquire(blocking=False): raise HTTPException(503,'Processing queue full')
        doc=uuid.uuid4().hex; folder=STORE/doc
        try:
            folder.mkdir(); (folder/'original.pdf').write_bytes(data)
            with db() as c: c.execute('INSERT INTO documents VALUES (?,?,?,?,?,?)',(doc,name,digest,'pending',pages,None))
            future=executor.submit(ingest,doc); future.add_done_callback(lambda _:slots.release())
        except Exception:
            slots.release(); shutil.rmtree(folder,ignore_errors=True); raise
    return require(doc)
@app.get('/api/documents')
def documents():
    with db() as c: return [dict(r) for r in c.execute('SELECT * FROM documents')]
@app.get('/api/documents/{doc}/status')
def status(doc:str): return require(doc)
@app.get('/api/documents/{doc}/file')
def original(doc:str): require(doc); return FileResponse(STORE/doc/'original.pdf',media_type='application/pdf')
@app.get('/api/documents/{doc}/pages/{page}')
def page_image(doc:str,page:int):
    row=require(doc); path=STORE/doc/f'{page}.png'
    if not 1<=page<=row['pages'] or not path.is_file(): raise HTTPException(404,'Page unavailable')
    return FileResponse(path,media_type='image/png')
@app.post('/api/documents/{doc}/ask')
def question(doc:str,body:Question):
    with guard:
        if require(doc)['status']!='completed': raise HTTPException(409,'Document not ready')
        if not os.getenv('GEMINI_API_KEY'): raise HTTPException(503,'Gemini API key missing')
        active[doc]=active.get(doc,0)+1
    try:
        result=run(doc,body.question); metric('question',doc,**{k:v for k,v in result.items() if k not in ('document_id','question','answer','evidence','calculation')}); return result
    except Exception:
        logging.exception('Question failed'); metric('failure',doc,stage='question'); raise HTTPException(502,'Inference failed; try again later')
    finally:
        with guard: active[doc]-=1
@app.delete('/api/documents/{doc}',status_code=204)
def delete(doc:str):
    with guard:
        if require(doc)['status'] in ('pending','processing') or active.get(doc,0): raise HTTPException(409,'Document in use')
        from .index import chroma
        try: chroma().delete_collection('doc_'+doc)
        except Exception as e:
            if type(e).__name__ not in ('NotFoundError','InvalidCollectionException'): raise HTTPException(503,'Vector deletion failed')
        shutil.rmtree(STORE/doc)
        with db() as c:
            c.execute('DELETE FROM documents WHERE id=?',(doc,)); c.execute('DELETE FROM metrics WHERE document_id=?',(doc,))
@app.get('/api/metrics')
def metrics():
    with db() as c: return [{**dict(r),'data':json.loads(r['data'])} for r in c.execute('SELECT * FROM metrics ORDER BY timestamp DESC LIMIT 1000')]
