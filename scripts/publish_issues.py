"""Create missing task issues using authenticated GitHub CLI; no silent updates."""
import argparse,json,pathlib,subprocess,tempfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--repo',required=True,help='OWNER/REPOSITORY');p.add_argument('--execute',action='store_true');args=p.parse_args()
tasks=json.loads((ROOT/'docs/tasks/tasks.json').read_text())['tasks']
if not args.execute:
 print(f'DRY RUN: would create/check {len(tasks)} issues on {args.repo}; pass --execute after authenticating gh.');raise SystemExit(0)
existing=json.loads(subprocess.check_output(['gh','issue','list','--repo',args.repo,'--state','all','--limit','1000','--json','title,url'],text=True))
for t in tasks:
 prefix=f"[{t['id']}] ";matches=[x for x in existing if x['title'].startswith(prefix)]
 if len(matches)>1:raise SystemExit(f"Duplicate issue ID: {t['id']}")
 if matches:print(t['id'],'existing',matches[0]['url']);continue
 lines=[f"## Objective\n{t['objective']}",f"## Current implementation\n{t['current_implementation']}"]
 for key in ('required_context','dependencies','relevant_files','implementation_requirements','out_of_scope','acceptance_criteria','required_tests','expected_deliverables','assignment_requirements','known_limitations','validation_evidence_required'):
  lines.append('## '+key.replace('_',' ').title()+'\n'+'\n'.join('- '+x for x in t[key]))
 lines.append(f"## Priority / effort / human review\n{t['priority']} / {t['effort']} / {t['human_review_required']}")
 with tempfile.NamedTemporaryFile(mode='w',encoding='utf8',suffix='.md') as f:
  f.write('\n\n'.join(lines));f.flush();url=subprocess.check_output(['gh','issue','create','--repo',args.repo,'--title',prefix+t['title'],'--body-file',f.name],text=True).strip()
 print(t['id'],url,flush=True)
