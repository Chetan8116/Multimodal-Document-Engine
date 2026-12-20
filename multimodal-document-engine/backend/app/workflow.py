import json,time,re
from .config import STORE,TOP_K,MAX_CONTEXT_PAGES
from .index import retrieve
from .llm import ask,cost
from .schemas import Draft,Verdict
from .calculator import calculate
from typing import TypedDict,Any
class State(TypedDict,total=False):
    document_id:str; question:str; query_type:str; retrieved_chunks:list; relevant_pages:list; page_images:list; generated_answer:Any; supporting_evidence:list; evidence_status:str; retry_count:int; token_usage:dict; latency:float; chunks:list; context:str; calculation:Any; response:dict

def analyze_query(s):
    q=s['question'].lower(); kinds=[k for k,terms in {'visual':['chart','graph','diagram','figure','image','trend'],'table':['table','row','column'],'numerical':['percent','ratio','average','difference','total','sum'],'cross-page':['compare','across','both']}.items() if any(t in q for t in terms)]
    return {'query_type':', '.join(kinds) or 'text','chunks':json.loads((STORE/s['document_id']/'chunks.json').read_text(encoding='utf-8'))}
def retrieve_context(s):
    t=time.perf_counter(); r=retrieve(s['document_id'],s['chunks'],s['question'],TOP_K*(s['retry_count']+1)); usage=s['token_usage']; usage['retrieval_ms']=usage.get('retrieval_ms',0)+(time.perf_counter()-t)*1000
    return {'retrieved_chunks':r,'token_usage':usage}
def prepare_multimodal_context(s):
    pages=[]; folder=STORE/s['document_id']; all_pages=sorted({int(p.stem) for p in folder.glob('*.png')}); limit=MAX_CONTEXT_PAGES
    def add(p):
        if p in all_pages and p not in pages and len(pages)<limit: pages.append(p)
    if s['retry_count'] and len(all_pages)<=limit:
        for p in all_pages: add(p)
    else:
        for c in s['retrieved_chunks']:
            add(c['page_number'])
            for p in c['related_page_numbers']: add(p)
        for p in list(pages): add(p-1); add(p+1)
    context='\n'.join(f"Page {c['page_number']} [{c['content_type']}] {c['content']}" for c in s['chunks'] if c['page_number'] in pages and c['content_type'] in ('text','table','OCR text'))[:65000]
    return {'relevant_pages':pages,'page_images':[(p,folder/f'{p}.png') for p in pages],'context':context}
def generate_answer(s):
    prompt=f'''Question: {s['question']}\nQuery type: {s['query_type']}\nUse only supplied pages. Cite exact quotes for text/table/OCR; for visuals describe visible evidence and mark estimated values approximate. Return ambiguous for unresolved conflicts, insufficient for missing evidence. Do not invent references or boxes; leave both null. For arithmetic supply calculation operation and operands with exact source quotes and units; answer should describe the calculation without asserting an arithmetic result.\nExtracted document data:\n{s['context']}'''
    draft=ask(prompt,s['page_images'],Draft,s['token_usage'])
    return {'generated_answer':draft,'evidence_status':draft.evidence_status,'calculation':None}
def norm(x): return ' '.join(x.casefold().split())
def verify_evidence(s):
    d=s['generated_answer']; evidence=[]; valid=d.evidence_status=='sufficient' and bool(d.evidence); calc=None
    for e in d.evidence:
        if e.page_number not in s['relevant_pages']: valid=False; break
        e.bounding_box=None; e.reference=None
        if e.content_type in ('text','table','OCR text'):
            matches=[c for c in s['chunks'] if c['page_number']==e.page_number and c['content_type'] in ('text','table','OCR text') and norm(e.content) in norm(c['content'])]
            if not matches: valid=False; break
            e.bounding_box=matches[0]['bounding_box']
        evidence.append(e.model_dump())
    if valid and d.calculation:
        try:
            for o in d.calculation.operands:
                if o.page_number not in s['relevant_pages'] or not any(c['page_number']==o.page_number and c['content_type'] in ('text','table','OCR text') and norm(o.quote) in norm(c['content']) for c in s['chunks']): raise ValueError('Unverified operand')
                nums=re.findall(r'[-+]?\d[\d,]*(?:\.\d+)?',o.quote)
                if not any(float(n.replace(',',''))==o.value for n in nums): raise ValueError('Operand absent')
            calc=calculate(d.calculation)
        except ValueError: valid=False
    if valid:
        verdict=ask(f'Independently verify every claim, number, page and operand in this draft against the original pages and extracted data. Reject unsupported or conflicting claims. Draft: {d.model_dump_json()}\nQuestion: {s["question"]}\nData: {s["context"]}',s['page_images'],Verdict,s['token_usage']); valid=verdict.supported
    return {'evidence_status':'sufficient' if valid else 'ambiguous' if d.evidence_status=='ambiguous' else 'insufficient','supporting_evidence':evidence if valid else [],'calculation':calc if valid else None}
def expand_retrieval(s): return {'retry_count':s['retry_count']+1}
def finalize_response(s):
    status=s['evidence_status']; ev=s['supporting_evidence']; calc=s.get('calculation'); usage=s['token_usage']; answer=s['generated_answer'].answer if status=='sufficient' else 'The uploaded document does not contain sufficient information to answer this question reliably.' if status=='insufficient' else 'The document or question is ambiguous; a unique answer could not be verified.'
    if calc: answer+=f"\nCalculated result: {calc['result']:.10g} {calc['unit']}".rstrip()
    return {'response':dict(document_id=s['document_id'],question=s['question'],answer=answer,source_pages=sorted({e['page_number'] for e in ev}),evidence=ev,evidence_status=status,calculation=calc,latency_ms=round((time.perf_counter()-s['latency'])*1000),token_usage={k:usage.get(k) for k in ('input_tokens','output_tokens')},estimated_cost_usd=cost(usage),retry_count=s['retry_count'],retrieval_ms=usage.get('retrieval_ms'),llm_ms=usage.get('llm_ms'))}
def run(doc,question):
    from langgraph.graph import StateGraph,START,END
    g=StateGraph(State)
    for fn in [analyze_query,retrieve_context,prepare_multimodal_context,generate_answer,verify_evidence,expand_retrieval,finalize_response]: g.add_node(fn.__name__,fn)
    chain=[START,'analyze_query','retrieve_context','prepare_multimodal_context','generate_answer','verify_evidence']
    for a,b in zip(chain,chain[1:]): g.add_edge(a,b)
    g.add_conditional_edges('verify_evidence',lambda s:'finalize_response' if s['evidence_status']=='sufficient' or s['retry_count']>=2 else 'expand_retrieval', ['finalize_response','expand_retrieval'])
    g.add_edge('expand_retrieval','retrieve_context'); g.add_edge('finalize_response',END)
    return g.compile().invoke(dict(document_id=doc,question=question,retry_count=0,token_usage={},latency=time.perf_counter()),config={'recursion_limit':30})['response']
