import json,pathlib,sys
root=pathlib.Path(__file__).resolve().parents[1]; doc=json.loads((root/'docs/tasks/tasks.json').read_text());tasks=doc['tasks'];by={t['id']:t for t in tasks};errors=[]
if len(by)!=len(tasks):errors.append('duplicate IDs')
urls=[t.get('github_issue') for t in tasks if t.get('github_issue')]
if len(urls)!=len(set(urls)):errors.append('duplicate GitHub issue mappings')
required=['id','title','phase','area','status','priority','effort','objective','current_implementation','relevant_files','required_context','dependencies','implementation_requirements','out_of_scope','acceptance_criteria','required_tests','expected_deliverables','assignment_requirements','human_review_required','known_limitations','validation_evidence_required']
for t in tasks:
 for k in required:
  if k not in t or (isinstance(t.get(k),list) and k!='dependencies' and k!='assignment_requirements' and not t[k]):errors.append(f"{t.get('id')} missing {k}")
 for dep in t.get('dependencies',[]):
  if dep not in by:errors.append(f"{t['id']} missing dependency {dep}")
 for p in t.get('relevant_files',[]):
  if not (root/p).exists():errors.append(f"{t['id']} missing file {p}")
 if t.get('status')=='ready' and any(by.get(x,{}).get('status')!='done' for x in t['dependencies']):errors.append(f"{t['id']} is ready with unfinished dependency")
visiting=set();done=set()
def visit(id):
 if id in visiting:errors.append('dependency cycle at '+id);return
 if id in done or id not in by:return
 visiting.add(id)
 for dep in by[id]['dependencies']:visit(dep)
 visiting.remove(id);done.add(id)
for id in by:visit(id)
for i in range(9):
 if f'VAL-PHASE-{i:02}' not in by:errors.append('missing phase validation')
if 'VAL-FINAL' not in by:errors.append('missing final validation')
reqs=json.loads((root/'docs/tasks/requirements.json').read_text())
for r in reqs:
 if not any(r['id'] in t['assignment_requirements'] and t['area']!='validation' for t in tasks):errors.append('missing implementation mapping '+r['id'])
 if not any(r['id'] in t['assignment_requirements'] and t['area']=='validation' for t in tasks):errors.append('missing validation mapping '+r['id'])
print('Tasks:',len(tasks),'Requirements:',len(reqs),'Errors:',len(errors))
for e in errors:print(e)
sys.exit(bool(errors))
