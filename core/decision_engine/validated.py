"""Conservative evidence-based comparison. Unknown data is never success."""
from datetime import date
from decimal import Decimal, InvalidOperation

CEFR_LEVELS = ('A1', 'A2', 'B1', 'B2', 'C1', 'C2')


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
    if expr.get('requires_reviewed_evidence') and (
            fact.get('evidence_reviewed') is not True or not isinstance(fact.get('evidence'), str)
            or not fact['evidence'].strip()):
        return 'unknown'
    for key in ('unit','currency','target','role','language','domain','window_years',
                'priority','insurance_type','criterion','leading_role'):
        if expr.get(key) is not None and fact.get(key)!=expr[key]:return 'unknown'
    if expr.get('valid_at'):
        try:
            when=date.fromisoformat(as_of or expr['valid_at']); start=date.fromisoformat(fact['valid_from']); end=date.fromisoformat(fact['valid_until'])
        except (ValueError,TypeError,KeyError):return 'unknown'
        if not start<=when<=end:return 'not_satisfied'
    val=fact['value']; target=expr.get('value')
    if op=='eq':
        if isinstance(val,bool) != isinstance(target,bool):return 'unknown'
        result=val==target
    elif op=='contains':
        if not isinstance(val,(list,tuple,set)):return 'unknown'
        result=target in val
        if not result and expr.get('equivalent_accepted'):return 'unknown'
    elif op == 'cefr_ge':
        if val not in CEFR_LEVELS or target not in CEFR_LEVELS:
            return 'unknown'
        result = CEFR_LEVELS.index(val) >= CEFR_LEVELS.index(target)
    elif op in ('ge','gt','le','lt'):
        if isinstance(val,bool):return 'unknown'
        try:
            a,b=Decimal(str(val)),Decimal(str(target))
            if not a.is_finite() or not b.is_finite():return 'unknown'
            result={'ge':a>=b,'gt':a>b,'le':a<=b,'lt':a<b}[op]
        except (InvalidOperation,TypeError,ValueError):return 'unknown'
    else: return 'unknown'
    return 'satisfied' if result else 'not_satisfied'

def assess_requirement(requirement, facts, as_of=None, scope=None):
    """Assess reviewed evidence. Draft expressions can only provide a preview."""
    if requirement.get('verification_status') == 'summary_reviewed':
        return {'status':'unknown','provisional':True,'reason':'reviewed summary; structured rule pending'}
    if requirement.get('source_conflict'):
        response = {'status':'unknown','provisional':True,'reason':'conflicting source expressions'}
        proposal = requirement.get('source_proposal')
        if proposal:
            try:
                response['preview_status'] = evaluate(proposal['expression'], facts, as_of, scope)
            except (KeyError, TypeError, ValueError, AttributeError):
                pass
        return response
    if not requirement.get('document_id') or not requirement.get('page') or not requirement.get('original_text'):
        return {'status':'unknown','provisional':True,'reason':'missing source evidence'}
    if 'document_procedure_id' in requirement and (
        not requirement.get('document_procedure_id') or
        requirement.get('document_procedure_id') != requirement.get('procedure_id')
    ):
        return {'status':'unknown','provisional':True,'reason':'unconfirmed document procedure'}
    if 'document_lot_id' in requirement and (
        (requirement.get('lot_id') or requirement.get('document_lot_id')) and
        requirement.get('document_lot_id') != requirement.get('lot_id')
    ):
        return {'status':'unknown','provisional':True,'reason':'unconfirmed document lot'}
    proposal = requirement.get('source_proposal')
    expr = (proposal['expression'] if proposal and requirement.get('verification_status') != 'human_verified'
            else requirement.get('expression'))
    if not expr:return {'status':'unknown','provisional':True,'reason':'expression missing'}
    try:
        result=evaluate(expr,facts,as_of,scope)
    except (KeyError, TypeError, ValueError, AttributeError):
        return {'status':'unknown','provisional':True,'reason':'invalid source expression'}
    if requirement.get('verification_status') != 'human_verified':
        response={'status':'unknown','provisional':True,'reason':'source meaning not verified'}
        if requirement.get('verification_status') != 'rejected':
            response['preview_status']=result
        return response
    return {'status':result,'provisional':False,'reason':'reviewed source expression'}
