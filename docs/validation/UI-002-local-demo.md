# Local integrated workflow smoke test

On 2026-12-16, a headless Chrome/Playwright session exercised the real
Streamlit app with a temporary SQLite backup and a copy of the Chroma index.
The original database was left unchanged. The test used the existing local
dataset (6 documents, 20 requirement rows), a synthetic company and the
EuroHPC/2026/OP/0004 procedure. Some requirements are drafts or partially
reviewed and results remain provisional.

1. Saved a synthetic company with average turnover EUR 500,000 and latest-year
   turnover EUR 600,000.
2. Selected the EuroHPC procedure and viewed its requirements and sources.
   The baseline showed 0 satisfied, 1 not satisfied and 11 unknown.
3. Saved a hypothetical average turnover of EUR 800,000 and compared the
   scenario. One examined requirement became satisfied and 11 remained unknown.
4. Searched “What is the minimum annual turnover required?” within the procedure.
   Five source pages were returned. With the advanced prompt, the real local
   model returned “EUR 650,000” and matching citations to EuroHPC_admin pages
   17 and 20. Page 17 contains the threshold and the alternative turnover
   periods. The answer omitted that distinction, so citation matching alone
   did not establish a complete answer.
5. No browser page errors were observed.

This is a single automated browser walkthrough, with actual retrieval and
generation. It does not establish complete eligibility, semantic correctness
or independent human approval. No review statuses were changed.

The session used Python Playwright with the installed Chrome executable and a
local Streamlit server on port 8765. The server was started through the
webapp-testing `with_server.py` helper with a temporary wrapper redirecting
the database and retrieval index to the copies. The browser exercised the
company, notice, requirements, scenario and question tabs. Run the same
walkthrough using [the demo guide](../DEMO.md) for a manual check.

Related checks: `python -m unittest discover -s tests -v` passed 123 tests
and `python scripts/validate_tasks.py` reported 0 errors on this checkout
before the browser walkthrough.
