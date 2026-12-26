"""Exhaustive finite atomicity model, explicitly separate from SQLite source execution."""
from collections import deque


def check(variant='atomic'):
    if variant not in ('atomic','identity-first','effects-first'):
        raise ValueError('unknown commit model')
    # durable paid count, durable request identity, volatile phase, crash budget.
    start=(0,False,'idle',2)
    frontier=deque([start]);seen={start};parent={};bad=[];edges=0
    while frontier:
        paid,identity,phase,crashes=state=frontier.popleft()
        if paid>1 or identity and paid==0:
            path=[];cursor=state
            while cursor!=start:
                prior,event=parent[cursor];path.append(event);cursor=prior
            bad.append({'state':list(state),'witness':list(reversed(path))})
            continue
        successors=[]
        if phase=='idle' and not identity:
            successors.append(('begin',(paid,identity,'pending',crashes)))
        elif phase=='idle' and identity:
            successors.append(('duplicate',(paid,identity,'terminal',crashes)))
        elif phase=='pending':
            if variant=='atomic':successors.append(('commit-both',(paid+1,True,'idle',crashes)))
            elif variant=='identity-first':successors.append(('commit-identity',(paid,True,'partial',crashes)))
            else:successors.append(('commit-effects',(paid+1,False,'partial',crashes)))
        elif phase=='partial':
            successors.append(('finish',(paid+1,True,'idle',crashes) if variant=='identity-first' else (paid,True,'idle',crashes)))
        if phase in ('pending','partial') and crashes:
            successors.append(('crash-restart',(paid,identity,'idle',crashes-1)))
        for event,next_state in successors:
            edges+=1
            if next_state not in seen:
                seen.add(next_state);parent[next_state]=(state,event);frontier.append(next_state)
    return {'schema':1,'variant':variant,'status':'verified_model' if not bad else 'counterexample',
        'states':len(seen),'transitions':edges,'exhaustive':True,'finite_bound':'One request, at most two crash/restart events, payment count bounded by violation.',
        'counterexamples':bad,'evidence_kind':'bounded_exhaustive_model',
        'assumptions':['Commit-both is atomic; aborted transactions have no durable writes.',
                       'No storage power loss, concurrent writers or distributed consensus modeled.'],
        'source_equivalence':False,'limits':['The SQLite implementation is measured separately; this model does not prove its transaction mapping.']}
