import json,pathlib,subprocess,os,sys
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from core.retrieval.search import Search
s=Search();q='What minimum annual turnover is required?'; before=s.search(q,k=5,hybrid=False,parent=False,rerank=False);after=s.search(q,k=5,hybrid=True,parent=True,rerank=True)
result={'query':q,'dense_before':before,'hybrid_parent_rerank_after':after};(ROOT/'data/processed/retrieval_comparison.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
evidence='\n'.join(f"[document {h['document_id']} page {h['page']}] {h['context'][:1200]}" for h in after[:3])
env=dict(os.environ);env['HF_HOME']=str(ROOT/'verification_phase2/model/cache')
for promptname in ('baseline','advanced'):
 prompt=(ROOT/'prompts'/f'{promptname}.txt').read_text()+'\nQuestion: '+q+'\nEvidence:\n'+evidence
 run=subprocess.run([str(ROOT/'verification_phase2/model/venv/bin/mlx_lm.generate'),'--model','mlx-community/Qwen2.5-1.5B-Instruct-4bit','--max-tokens','160','--prompt',prompt],capture_output=True,text=True,env=env,timeout=120)
 (ROOT/f'data/processed/rag_{promptname}.log').write_text(run.stdout+'\nSTDERR\n'+run.stderr);print(promptname,run.returncode)
