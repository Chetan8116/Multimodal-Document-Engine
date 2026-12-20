import math
from .schemas import Calculation
def calculate(c: Calculation):
    values=[o.value for o in c.operands]
    if not all(map(math.isfinite,values)) or len({o.unit.strip().lower() for o in c.operands}) != 1:
        raise ValueError('Invalid values or incompatible units')
    op=c.operation
    if op in ('subtract','ratio','percent_change') and len(values)!=2:
        raise ValueError('Two operands required')
    if op in ('ratio','percent_change') and values[1 if op=='ratio' else 0]==0:
        raise ValueError('Division by zero')
    result={'add':lambda:sum(values),'subtract':lambda:values[0]-values[1], 'ratio':lambda:values[0]/values[1], 'percent_change':lambda:(values[1]-values[0])/abs(values[0])*100,'average':lambda:sum(values)/len(values),'min':lambda:min(values),'max':lambda:max(values)}[op]()
    if not math.isfinite(result): raise ValueError('Nonfinite result')
    return {**c.model_dump(),'result':result,'unit':'%' if op=='percent_change' else '' if op=='ratio' else c.operands[0].unit}
