import pytest
from app.calculator import calculate
from app.schemas import Calculation
from app.index import rrf
from app.workflow import norm

def calc(op,values,units=None):
    return Calculation(operation=op,operands=[dict(value=v,unit=(units or ['INR']*len(values))[i],page_number=1,quote=str(v)) for i,v in enumerate(values)])
@pytest.mark.parametrize('op,values,expected',[('add',[2,3],5),('subtract',[5,2],3),('percent_change',[100,125],25),('ratio',[8,2],4),('average',[2,4],3),('min',[2,4],2),('max',[2,4],4)])
def test_calculation(op,values,expected): assert calculate(calc(op,values))['result']==expected
def test_zero():
    with pytest.raises(ValueError):calculate(calc('ratio',[1,0]))
def test_units():
    with pytest.raises(ValueError):calculate(calc('add',[1,2],['INR','USD']))
def test_rrf(): assert rrf([['a','b'],['b','c']])[0]=='b'
def test_norm(): assert norm('Hello\n WORLD')=='hello world'
