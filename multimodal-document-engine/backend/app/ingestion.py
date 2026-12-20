import json,time,logging,os
from pathlib import Path
import fitz
from pydantic import BaseModel
from .config import STORE,DPI
from .database import db,metric
from .index import index
from .llm import ask,cost
log=logging.getLogger(__name__)
class Visual(BaseModel):
    description: str
    content_type: str

def parse(doc):
    folder=STORE/doc; chunks=[]; timings={}; usage={}; start=time.perf_counter(); ocr_ms=0
    def add(page,kind,content,box=None,table_id=None,related=None,section=None):
        if not content.strip(): return
        chunks.append(dict(chunk_id=f'{doc}_{len(chunks)}',document_id=doc,page_number=page,content_type=kind,content=content,section_title=section,bounding_box=list(box) if box is not None else None,image_path=f'{page}.png',table_id=table_id,related_page_numbers=related or []))
    with fitz.open(folder/'original.pdf') as pdf:
        previous=None
        for p in pdf:
            n=p.number+1; p.get_pixmap(dpi=DPI,alpha=False).save(folder/f'{n}.png')
            text=p.get_text(); scanned=len(text.strip())<40
            if scanned:
                t=time.perf_counter()
                try:
                    tp=p.get_textpage_ocr(dpi=DPI,full=True); text=p.get_text(textpage=tp)
                except Exception: log.warning('OCR unavailable on page %s',n)
                ocr_ms+=(time.perf_counter()-t)*1000
                add(n,'OCR text',text)
            else:
                for block in p.get_text('blocks',sort=True):
                    if block[6]==0: add(n,'text',block[4],block[:4])
            try:
                for table in p.find_tables().tables:
                    header=tuple(table.header.names); tid=f'{doc}_table_{n}_{len(chunks)}'; related=[]
                    if previous and previous[0]==n-1 and previous[1]==header:
                        tid=previous[2]; related=[n-1]
                        previous[3]['related_page_numbers'].append(n)
                    add(n,'table',table.to_markdown(),table.bbox,tid,related)
                    previous=(n,header,tid,chunks[-1])
            except Exception: log.exception('Table extraction failed on page %s',n)
            if scanned or p.get_images() or len(p.get_drawings())>3:
                add(n,'image','Visual page; inspect original image')
                if os.getenv('GEMINI_API_KEY'):
                    try:
                        v=ask('Describe searchable chart labels, values, diagrams and visual content. This is a retrieval hint, not verified evidence.',[(n,folder/f'{n}.png')],Visual,usage)
                        add(n,v.content_type if v.content_type in ('chart','diagram','image') else 'image',v.description)
                    except Exception: log.exception('Visual description failed')
    timings['pdf_parsing_ms']=(time.perf_counter()-start)*1000; timings['ocr_ms']=ocr_ms
    # Docling augments layout and table extraction; original PyMuPDF blocks remain the quote source.
    try:
        from docling.document_converter import DocumentConverter
        result=DocumentConverter().convert(folder/'original.pdf').document
        for item,_ in result.iterate_items():
            prov=getattr(item,'prov',[])
            if not prov: continue
            page=prov[0].page_no
            if hasattr(item,'export_to_markdown') and str(item.label).lower().endswith('table'):
                add(page,'table',item.export_to_markdown(doc=result))
            elif getattr(item,'text',None): add(page,'text',item.text)
    except Exception: log.exception('Docling unavailable; using PyMuPDF extraction')
    if not chunks: raise ValueError('No extractable content')
    (folder/'chunks.json').write_text(json.dumps(chunks,ensure_ascii=False),encoding='utf-8')
    t=time.perf_counter(); index(doc,chunks); timings['embedding_ms']=(time.perf_counter()-t)*1000
    return {**timings,**usage,'estimated_cost_usd':cost(usage),'ingestion_ms':(time.perf_counter()-start)*1000}
def ingest(doc):
    with db() as c: c.execute('UPDATE documents SET status=? WHERE id=?',('processing',doc))
    try:
        stats=parse(doc); metric('ingestion',doc,**stats)
        with db() as c: c.execute('UPDATE documents SET status=? WHERE id=?',('completed',doc))
    except Exception as e:
        log.exception('Ingestion failed'); metric('failure',doc,error=type(e).__name__)
        with db() as c: c.execute('UPDATE documents SET status=?,error=? WHERE id=?',('failed',str(e)[:500],doc))
