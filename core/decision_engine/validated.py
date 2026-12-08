"""Conservative evidence-based comparison. Unknown data is never success."""
from datetime import date
from decimal import Decimal, InvalidOperation

def evaluate(expr, facts, as_of=None, scope=None):
    op=expr['op']
    if op in ('and','or'):
        children=expr.get('args',[])
        if not children:return 'unknown'
        states=[evaluate(c,facts,as_of,scope) for c in children]
        if op=='and':
            return 'not_satisfied' if 'not_satisfied' in states else 'unknown' if 'unknown' in states else 'satisfied' if 'satisfied' in states else 'not_applicable'
        return 'satisfied' if 'satisfied' in states else 'unknown' if 'unknown' in states else 'not_satisfied' if 'not_satisfied' in states else 'not_applicable'
    expected_scope=expr.get('scope')
    if expected_scope and (not scope or any(scope.get(k)!=v for k,v in expected_scope.items())): return 'unknown'
    applicability=expr.get('applicable')
    if applicability is False:return 'not_applicable'
    if applicability is None and 'applicable' in expr:return 'unknown'
    fact=facts.get(expr.get('field'))
    if not isinstance(fact,dict) or fact.get('value') is None:return 'unknown'
    for key in ('unit','currency','target'):
        if expr.get(key) is not None and fact.get(key)!=expr[key]:return 'unknown'
    if expr.get('valid_at'):
        try:
            when=date.fromisoformat(as_of or expr['valid_at']); start=date.fromisoformat(fact['valid_from']); end=date.fromisoformat(fact['valid_until'])
        except (ValueError,TypeError,KeyError):return 'unknown'
        if not start<=when<=end:return 'not_satisfied'
    val=fact['value']; target=expr.get('value')
    if op=='eq':result=val==target
    elif op=='contains':
        if not isinstance(val,(list,tuple,set)):return 'unknown'
        result=target in val
    elif op in ('ge','gt','le','lt'):
        if isinstance(val,bool):return 'unknown'
        try:
            a,b=Decimal(str(val)),Decimal(str(target))
            if not a.is_finite() or not b.is_finite():return 'unknown'
            result={'ge':a>=b,'gt':a>b,'le':a<=b,'lt':a<b}[op]
        except (InvalidOperation,TypeError,ValueError):return 'unknown'
    else: raise ValueError(f'Unsupported operator: {op}')
    return 'satisfied' if result else 'not_satisfied'

def assess_requirement(requirement, facts, as_of=None, scope=None):
    """Return provisional result; absent provenance is never treated as proof."""
    if not requirement.get('document_id') or not requirement.get('page') or not requirement.get('original_text'):
        return {'status':'unknown','provisional':True,'reason':'missing source evidence'}
    expr=requirement.get('expression')
    if not expr:return {'status':'unknown','provisional':True,'reason':'expression missing'}
    return {'status':evaluate(expr,facts,as_of,scope),'provisional':requirement.get('verification_status')!='human_verified','reason':'source and meaning require review'}
