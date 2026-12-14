import json, re, sys
sys.path.insert(0,'.')
from pathlib import Path
from _mcp_lib import session, call
D = Path(__file__).parent

sid = session()
dash_ids = [2,3,5,7,9,10,12,13,18,19,20,21,22,23,26,27,28,29,33,36,37,40,41,42,43]
inv, qcache = {}, {}
for did in dash_ids:
    d = call('get_content', {"items":[{"type":"dashboard","id":did}]}, sid)
    if not isinstance(d, dict) or 'results' not in d:
        inv[did] = {'error': str(d)[:200]}; print('ERR', did, str(d)[:120]); continue
    res = d['results'][0]
    cards = [dc['card'] for dc in res.get('dashcards',[]) if dc.get('kind')=='card' and dc.get('card')]
    inv[did] = {'name': res.get('name'), 'tabs':[t['name'] for t in res.get('tabs',[])],
                'params':[p['name'] for p in res.get('parameters',[])], 'cards':[]}
    for c in cards:
        cid = c['id']
        if cid not in qcache:
            q = call('get_content', {"items":[{"type":"question","id":cid}]}, sid)
            qcache[cid] = q['results'][0] if isinstance(q,dict) and 'results' in q else {'id':cid,'error':str(q)[:120]}
        qq = qcache[cid]
        summ = qq.get('query_summary') or ''
        tables = sorted(set(re.findall(r'(?:from|join)\s+([a-zA-Z_][a-zA-Z0-9_]*)', summ)))
        inv[did]['cards'].append({'card_id':cid,'name':c['name'],'db':qq.get('database_name'),
                                  'tables':tables,'native':summ.startswith('SQL:')})
    print('dash',did,res.get('name'),len(cards),'cards')
(D/'_inventory.json').write_text(json.dumps({'dashboards':inv,'questions':qcache},indent=1),encoding='utf-8')
print('done', len(qcache),'cards')
