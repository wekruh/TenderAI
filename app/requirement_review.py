"""Review stored requirements against their exact source pages."""
import json

from app.flow_page import _requirements
from database.requirement_reviews import record_requirement_review


def render_source_review(st, conn):
    with st.expander('Review source-backed requirements'):
        procedures = [r[0] for r in conn.execute(
            'select distinct procedure_id from requirements order by procedure_id')]
        if not procedures:
            st.info('No source-backed requirements are available.')
            return
        procedure = st.selectbox('Procedure to review', procedures)
        requirements = _requirements(conn, procedure)
        by_id = {r['id']: r for r in requirements}
        if not by_id:
            return
        ident = st.selectbox('Requirement to review', list(by_id), format_func=lambda key:
                             f"p. {by_id[key]['page']} · {by_id[key]['original_text'][:85]}")
        requirement = by_id[ident]
        st.text(requirement['original_text'])
        st.caption(f"Source: {requirement.get('source_url') or requirement['document_id']} · "
                   f"p. {requirement['page']} · {requirement['verification_status']}")
        page = conn.execute('select text from pages where document_id=? and page=?',
                            (requirement['document_id'], requirement['page'])).fetchone()
        if page:
            with st.expander('Original page context'):
                st.text(page[0])
        proposal = requirement.get('source_proposal')
        expression = (requirement.get('expression') if requirement.get('human_review')
                      else proposal['expression'] if proposal else requirement.get('expression'))
        if proposal:
            st.caption('Technical proposal: ' + proposal['note'])
        st.caption('Verify the full expression and scope against the page. Missing evidence stays Unknown.')
        st.caption('For a summary-only review, enter the exact reviewed summary in the notes. The rule remains pending.')
        expression_text = st.text_area('Expression for human review', json.dumps(expression or {}, indent=2),
                                       key='source_review_expression_' + ident)
        reviewer = st.text_input('Reviewing person', key='source_review_person')
        notes = st.text_input('Review notes and scope', key='source_review_notes_' + ident)
        for column, label, status in zip(st.columns(4), ('Approve rule', 'Reject', 'Uncertain', 'Review summary only'),
                                          ('approved', 'rejected', 'uncertain', 'summary_reviewed')):
            if column.button(label, key='source_review_' + status):
                try:
                    parsed = json.loads(expression_text) if status == 'approved' else None
                    record_requirement_review(conn, ident, reviewer, status, parsed, notes)
                    st.success('Review saved.')
                    st.rerun()
                except (ValueError, TypeError) as exc:
                    st.error(str(exc))
