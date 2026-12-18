"""Publish the Collector payload into the site's integrated Studio Builder output."""
import datetime
import hashlib
import json
import re
import subprocess
import tempfile
from http.client import HTTPException
from urllib.error import HTTPError
from pathlib import Path

from journal import pages
from collector import EPOCH, DOC, collect, fetch, hf

ROOT = Path(__file__).resolve().parents[2] / 'dist'
APP = Path('gt-genealogy.js')
LOG = Path('genealogy/sync-log.json')
# Explicit repository-to-record identities. Never guess a model-card repository from a label.
REPOS = {
    ('Qwen3-4B', 'Alibaba'): 'Qwen/Qwen3-4B',
    ('DeepSeek-R1-Distill-Qwen-7B', 'DeepSeek'): 'deepseek-ai/DeepSeek-R1-Distill-Qwen-7B',
}

def parts(script):
    start = script.index('\nimportCatalog({') + len('\nimportCatalog(')
    payload, size = json.JSONDecoder().raw_decode(script[start:])
    if not script[start+size:].startswith(');'):
        raise ValueError('Unexpected Builder output')
    return script[:start], payload, script[start+size:]

def indexed(models):
    result = {}
    for model in models:
        key = model['id']
        if not re.fullmatch(r'imp_[a-f0-9]{24}', key) or key in result:
            raise ValueError('Invalid or duplicate catalog ID: '+key)
        result[key] = model
    return result

def build(script, raw, get_metadata, stamp):
    prefix, old, suffix = parts(script)
    previous = indexed(old['models'])
    incoming = indexed(collect(raw))
    if len(previous.keys() & incoming.keys()) < .9 * len(previous):
        raise ValueError('Incomplete Epoch snapshot or large identity change')
    pinned = set(REPOS.values())
    fetched = {}
    optional = []
    for key, model in incoming.items():
        old_model = previous.get(key, {})
        for field in ('hugging_face','hf_checked','hf_status'):
            if field in old_model:
                model[field] = old_model[field]
        repo = REPOS.get((model['name'],model['org']))
        match = re.fullmatch(r'https://huggingface\.co/([\w.-]+/[\w.-]+)/?', model['source'].strip())
        if repo:
            fetched[repo] = model
        elif match:
            optional.append((model.get('hf_checked',''),key,match[1],model))
    if set(fetched) != pinned:
        raise ValueError('Missing configured model')
    # Rotate through explicitly linked repositories, oldest checks first.
    for _, _, repo, model in sorted(optional)[:8]:
        if repo not in fetched:
            fetched[repo] = model
    available = []
    unavailable = {}
    skipped = []
    for repo, model in fetched.items():
        try:
            metadata = get_metadata(repo)
            if (not isinstance(metadata, dict) or metadata.get('repo') != repo
                    or not isinstance(metadata.get('base_models'), list)
                    or not all(isinstance(x, str) for x in metadata['base_models'])):
                raise ValueError('Invalid base-model metadata')
        except (ValueError, AttributeError, OSError, HTTPException) as exc:
            if isinstance(exc, HTTPError):
                reason = f'HTTP {exc.code}'
                unavailable[repo] = exc.code
            elif isinstance(exc, TimeoutError) or isinstance(getattr(exc, 'reason', None), TimeoutError):
                reason = 'timeout'
            elif isinstance(exc, (OSError, HTTPException)):
                reason = 'connection'
            elif isinstance(exc, json.JSONDecodeError):
                reason = 'invalid_json'
            elif 'identity mismatch' in str(exc):
                reason = 'identity_mismatch'
            else:
                reason = 'invalid_metadata'
            skipped.append(dict(id=model['id'], name=model['name'], repo=repo, reason=reason))
            model['hf_checked'] = stamp
            model['hf_status'] = exc.code if isinstance(exc, HTTPError) else reason
            if len(skipped) == len(fetched):
                raise
            continue
        model['hugging_face'] = metadata
        model['hf_checked'] = stamp
        model['hf_status'] = 200
        available.append(repo)
    merged = previous | incoming
    payload = dict(old, models=list(merged.values()), synchronized=stamp, retrieved=stamp[:10])
    encoded = json.dumps(payload, ensure_ascii=True, separators=(',',':')).replace('<',r'\u003c').replace('>',r'\u003e').replace('&',r'\u0026')
    entry = dict(utc=stamp, epoch=EPOCH, attribution=old['attribution'], hugging_face=sorted(available), hf_unavailable=unavailable, hf_skipped=skipped,
                 total=len(merged), added=sorted(incoming.keys()-previous.keys()),
                 updated=sorted(k for k in incoming.keys() & previous.keys() if {f:v for f,v in previous[k].items() if f!='hf_checked'}!={f:v for f,v in incoming[k].items() if f!='hf_checked'}),
                 retained_missing=sorted(previous.keys()-incoming.keys()),
                 epoch_sha256=hashlib.sha256(raw.encode()).hexdigest())
    return prefix+encoded+suffix, entry

def main():
    old = (ROOT/APP).read_text()
    raw = fetch(EPOCH)
    stamp = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    script, entry = build(old, raw, hf, stamp)
    history = json.loads((ROOT/LOG).read_text()) if (ROOT/LOG).exists() else []
    history.append(entry)
    with tempfile.TemporaryDirectory() as tmp:
        staged = Path(tmp)/APP
        staged.write_text(script)
        subprocess.run(['node',str(Path(__file__).with_name('validate.cjs')),str(ROOT/APP),str(staged)],check=True)
    journal = dict(pages(history, parts(script)[1]['models']))
    for base in (ROOT,ROOT/'client'):
        for rel, data in {APP:script, LOG:json.dumps(history,ensure_ascii=False,indent=2)+'\n', **journal}.items():
            target = base/rel
            target.parent.mkdir(parents=True,exist_ok=True)
            tmp = target.with_suffix('.tmp')
            tmp.write_text(data)
            tmp.replace(target)
    print(entry['utc'],entry['total'],'records;',len(entry['added']),'added;',len(entry['updated']),'updated')

if __name__ == '__main__':
    main()
