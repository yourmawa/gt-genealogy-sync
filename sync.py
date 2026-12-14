"""Build and validate a public data release in a disposable working directory."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import urllib.request

sys.path.insert(0, str(Path(__file__).parent/'scripts/genealogy'))
import build

base = Path('baseline')
out = Path('data')
catalog = Path('catalog.json')
log = Path('genealogy/sync-log.json')

def seed(name, checksum):
    file = base/name
    if not file.exists():
        url = 'https://gentletechnologies.org/'+name
        with urllib.request.urlopen(url,timeout=45) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != checksum:
            raise ValueError('Unexpected baseline: '+name)
        file.parent.mkdir(parents=True,exist_ok=True)
        file.write_bytes(data)
    if hashlib.sha256(file.read_bytes()).hexdigest() != checksum:
        raise ValueError('Baseline checksum mismatch: '+name)
    return file

def run():
    script = seed('gt-genealogy.js','c7a9be4387489b2bccee6c528547eaada0df22b04355801fdfeb0a304db87bf8').read_text()
    original_log = seed(str(log),'3c1a5cc3002bbb8326edcb7e292ccbdcc65dccb131a293b064601926fb7269a5')
    root = build.ROOT
    for target in [root, root/'client']:
        (target/log.parent).mkdir(parents=True,exist_ok=True)
    prefix, _, suffix = build.parts(script)
    if (out/catalog).exists():
        data = json.loads((out/catalog).read_text())
        script = prefix + json.dumps(data,ensure_ascii=True).replace('<',r'\u003c') + suffix
        previous_log = out/log
        if json.loads(previous_log.read_text())[-1]['utc'] != data['synchronized']:
            raise ValueError('Catalog and journal revisions disagree')
    else:
        if out.exists():
            raise ValueError('Incomplete prior release')
        previous_log = original_log
    (root/build.APP).write_text(script)
    shutil.copyfile(previous_log,root/log)
    subprocess.run([sys.executable,'scripts/genealogy/test_sync.py'],check=True)
    build.main()
    payload = build.parts((root/build.APP).read_text())[1]
    history = json.loads((root/log).read_text())
    assert payload['synchronized']==history[-1]['utc'] and len(payload['models'])==history[-1]['total']
    out.mkdir(exist_ok=True)
    (out/catalog).write_text(json.dumps(payload,ensure_ascii=False,separators=(',',':'))+'\n')
    for rel in [log, *(p.relative_to(root) for p in root.glob('**/updates/index.html') if 'client' not in p.relative_to(root).parts)]:
        dest=out/rel
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(root/rel,dest)

if __name__=='__main__':
    run()
