"""Resolve nested card refs ({{#id-name}}) to leaf source tables per dashboard."""
import json, re, sys
sys.path.insert(0,'.')
from pathlib import Path
from _mcp_lib import session, call
D = Path(__file__).parent
sid = session()
cache = {}

def get_q(cid):
    if cid not in cache:
        q = call('get_content', {"items":[{"type":"question","id":cid}]}, sid)
        cache[cid] = q['results'][0] if isinstance(q,dict) and 'results' in q else {'id':cid,'error':str(q)[:100]}
    return cache[cid]

RE_REF = re.compile(r'\{\{#(\d+)')
RE_TAB = re.compile(r'(?:from|join)\s+([a-zA-Z_][a-zA-Z0-9_]*)', re.I)

def leaves(cid, seen):
    if cid in seen: return set(), set(), set()
    seen = seen | {cid}
    q = get_q(cid)
    summ = q.get('query_summary') or ''
    refs = {int(m) for m in RE_REF.findall(summ)}
    tabs = {t.lower() for t in RE_TAB.findall(summ) if not t.isdigit()}
    dbs = {q.get('database_name')}
    for r in refs:
        t2, d2, s2 = leaves(r, seen)
        tabs |= t2; dbs |= d2
    return tabs, dbs, refs

inv = json.loads((D/'_inventory.json').read_text(encoding='utf-8'))
out = {}
for did, v in inv['dashboards'].items():
    all_t, all_db, nc = set(), set(), 0
    per = []
    for c in v['cards']:
        t, db, _ = leaves(c['card_id'], frozenset())
        all_t |= t; all_db |= {x for x in db if x}
        per.append({'card': c['name'], 'tables': sorted(t), 'dbs': sorted(x for x in db if x)})
        nc += 1
    key = 'warehouse' if any(x.startswith('aisb') for x in all_t) else ('prod' if all_t else 'unknown')
    out[did] = {'name': v['name'], 'tabs': v['tabs'], 'n_cards': nc,
                'source': key, 'dbs': sorted(all_db - {None}),
                'tables': sorted(all_t), 'cards': per}
    print(f"{did:>3} {key:<9} {v['name'][:55]:<57} {sorted(all_t)}")
(D/'_resolved.json').write_text(json.dumps(out, indent=1), encoding='utf-8')
print('\nquestions cached:', len(cache))
