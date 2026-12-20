import csv,json,os,time,statistics,re
from pathlib import Path
import httpx
ROOT=Path(__file__).parent
cases=json.loads((ROOT/'test_cases.json').read_text())
def main():
    api=os.getenv('EVAL_API','http://localhost:8000'); results=[]; ids={}
    with httpx.Client(timeout=240) as c:
        try: configured=c.get(api+'/health').json()['gemini_configured']
        except Exception: configured=False
        for case in cases:
            row={**case,'actual_answer':None,'actual_source_pages':None,'supporting_evidence':None,'actual_evidence_status':None,'answer_correctness':None,'source_correctness':None,'evidence_correctness':None,'pass':None,'latency_ms':None,'estimated_cost_usd':None,'execution':'not executed'}
            if configured:
                try:
                    name=case['document_name']
                    if name not in ids:
                        with open(ROOT/'documents'/name,'rb') as f:
                            r=c.post(api+'/api/documents',files={'file':(name,f,'application/pdf')});r.raise_for_status();doc=r.json()['id']
                        for _ in range(300):
                            status=c.get(f'{api}/api/documents/{doc}/status').json()['status']
                            if status=='completed':break
                            if status=='failed':raise RuntimeError('Ingestion failed')
                            time.sleep(2)
                        else: raise TimeoutError('Ingestion timeout')
                        ids[name]=doc
                    r=c.post(f'{api}/api/documents/{ids[name]}/ask',json={'question':case['question']});r.raise_for_status();a=r.json(); status=a['evidence_status']==case['expected_evidence_status']; answer=status and all(t.casefold() in a['answer'].casefold() for t in case['expected_terms']); source=set(a['source_pages'])==set(case['expected_source_pages']); evidence=source and (all(any(t.casefold() in e['content'].casefold() for e in a['evidence']) for t in case['evidence_terms']) if status and a['evidence_status']=='sufficient' else not a['evidence']); row.update(actual_answer=a['answer'],actual_source_pages=a['source_pages'],supporting_evidence=a['evidence'],actual_evidence_status=a['evidence_status'],answer_correctness=answer,source_correctness=source,evidence_correctness=evidence,latency_ms=a['latency_ms'],estimated_cost_usd=a['estimated_cost_usd'],execution='executed');row['pass']=answer and source and evidence
                except Exception as e: row.update(execution='error',error=str(e),**{'pass':False})
            results.append(row)
    (ROOT/'evaluation_results.json').write_text(json.dumps(results,indent=2)); keys=sorted(set().union(*(r.keys() for r in results)))
    with open(ROOT/'evaluation_results.csv','w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(results)
    done=[r for r in results if r['execution']=='executed']; lat=sorted(r['latency_ms'] for r in done); costs=[r['estimated_cost_usd'] for r in done]; report=['# Evaluation report',f'Executed: {len(done)}/{len(results)}; errors: {sum(r["execution"]=="error" for r in results)}.','Automatic term checks are proxies; manually inspect visual evidence and semantic correctness.']
    if done:
        for k in ['answer_correctness','source_correctness','evidence_correctness','pass']: report.append(f'{k}: {sum(bool(r[k]) for r in done)/len(done):.1%}')
        abst=[r for r in done if r['expected_evidence_status']!='sufficient'];report.append(f'Abstention accuracy: {sum(r["answer_correctness"] for r in abst)/len(abst):.1%}' if abst else 'Abstention accuracy: unavailable');report.extend([f'Average latency: {statistics.mean(lat):.0f} ms',f'P95 latency: {lat[max(0,__import__("math").ceil(.95*len(lat))-1)]} ms',f'Total estimated cost: {sum(costs) if all(x is not None for x in costs) else "unavailable"}'])
        for cat in sorted({r['category'] for r in done}):
            group=[r for r in done if r['category']==cat];report.append(f'{cat}: {sum(r["pass"] for r in group)/len(group):.1%}')
    else: report.append('Live evaluation not executed: running backend with Gemini credentials unavailable. No accuracy or latency claimed.')
    (ROOT/'evaluation_report.md').write_text('\n\n'.join(report))
if __name__=='__main__':main()
