"""Three-valued evidence evaluation; no finding implies tender eligibility."""
from decimal import Decimal, InvalidOperation

def evaluate(expr, facts):
    op=expr['op']
    if op in ('and','or'):
        children=expr.get('args',[])
        if not children: return None
        vals=[evaluate(x,facts) for x in children]
        if op=='and': return False if False in vals else None if None in vals else True
        return True if True in vals else None if None in vals else False
    if op=='not':
        x=evaluate(expr['arg'],facts); return None if x is None else not x
    field=expr.get('field'); value=facts.get(field)
    if value is None: return None
    if op=='eq': return value==expr['value']
    if op=='contains': return expr['value'] in value if isinstance(value,(list,set,tuple,str)) else None
    if op in ('ge','gt','le','lt'):
        if isinstance(value,bool): return None
        try:
            a,b=Decimal(str(value)),Decimal(str(expr['value']))
            if not a.is_finite() or not b.is_finite(): return None
            return {'ge':a>=b,'gt':a>b,'le':a<=b,'lt':a<b}[op]
        except (InvalidOperation,ValueError,TypeError): return None
    raise ValueError(f'Unsupported operator: {op}')

def assess(reqs,facts):
    out={'met':[],'unmet':[],'unknown':[],'nonmandatory':[]}
    for r in reqs:
        if r.get('mandatory')!='mandatory': out['nonmandatory'].append(r['id']); continue
        v=evaluate(r['expression'],facts) if r.get('expression') else None
        out['unknown' if v is None else 'met' if v else 'unmet'].append(r['id'])
    return out
