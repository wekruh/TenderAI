import sys,pathlib,hashlib,json
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from database.store import initialize
c=initialize()
sources={
'EUSPA_OP_04_25.pdf':('EUSPA/OP/04/25','https://www.euspa.europa.eu/opportunities/procurement-grants/procurements/euspaop0425-ict-support-services'),
'EuroHPC_admin.pdf':('EUROHPC/2026/OP/0004','https://www.eurohpc-ju.europa.eu/eurohpc-peer-review-platform-0_en'),
'EuroHPC_tech.pdf':('EUROHPC/2026/OP/0004','https://www.eurohpc-ju.europa.eu/eurohpc-peer-review-platform-0_en'),
'Eurofound_210901_8077.pdf':('210901/8077','https://ec.europa.eu/info/funding-tenders/opportunities/portal/screen/opportunities/tender-details/097a8d00-7c33-4e21-805e-cb84af372688-CN')}
# Procedure references printed on the documents' first pages; official URLs from docs/SOURCE_DOCUMENTS.json.
# ITO_RPA carries no procedure reference and stays unlinked (scoped search excludes it and counts it).
official={pathlib.Path(e['path']).name:e for e in json.loads((ROOT/'docs/SOURCE_DOCUMENTS.json').read_text())}
for name,proc in {'EACEA_2024_OP_0003.pdf':'EACEA/2024/OP/0003','BUDG_2026_OP_0013.pdf':'BUDG/2026/OP/0013',
                  'EC_OP_2024_OP_0024.pdf':'OP/2024/OP/0024','EFSA_2025_OP_0001.pdf':'EFSA/2025/OP/0001'}.items():
 sources[name]=(proc,official[name]['url'])
for name,(proc,url) in sources.items():
 path=ROOT/official[name]['path']
 if not path.exists():continue
 did=hashlib.sha256(path.read_bytes()).hexdigest();c.execute('insert or ignore into procedures(id,title) values(?,?)',(proc,proc));c.execute('update documents set procedure_id=?,source_url=?,verification_status=? where id=?',(proc,url,'procedure_matched_lot_unverified',did))
for r in json.loads((ROOT/'verification_phase2/REQUIREMENTS_DATASET.json').read_text()):
 name=pathlib.Path(r['document']).name;path=ROOT/'verification/documents'/name;did=hashlib.sha256(path.read_bytes()).hexdigest()
 c.execute('insert or ignore into requirements(id,procedure_id,document_id,page,original_text,target,mandatory_status,expression_json,verification_status) values(?,?,?,?,?,?,?,?,?)',(r['id'],r['tender'],did,r['page'],r['original_text'],r['scope'],r['mandatory'],json.dumps(r['expression']),r['review_status']))
c.commit();print('requirements',c.execute('select count(*) from requirements').fetchone()[0])
