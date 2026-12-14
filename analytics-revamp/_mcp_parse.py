import json, re, sys
from pathlib import Path
def load(path):
    r = json.loads(Path(path).read_text(encoding='utf-8'))
    txt = r['result']['content'][0]['text']
    m = re.search(r'<data[^>]*>(.*)</data', txt, re.S)
    return json.loads(m.group(1)) if m else txt
if __name__ == '__main__':
    print(json.dumps(load(sys.argv[1]), indent=1)[:3000])
