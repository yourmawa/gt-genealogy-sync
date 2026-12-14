#!/usr/bin/env python3
import argparse,csv,json,re,hashlib,io,urllib.request,urllib.parse,datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parent
EPOCH='https://epoch.ai/data/all_ai_models.csv'
DOC='https://epoch.ai/data/ai-models-documentation'
MARK='/* COLLECTOR IMPORT */'
def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'GT-Genealogy-Collector/0.1'}),timeout=40) as r: return r.read().decode('utf-8-sig')
def ident(name,org): return 'imp_'+hashlib.sha256((name.casefold()+'|'+org.casefold()).encode()).hexdigest()[:24]
def arr(v): return v if isinstance(v,list) else [v] if isinstance(v,str) else []
def safeurl(v): return v if isinstance(v,str) and urllib.parse.urlparse(v).scheme in ('https','http') else ''
def collect(raw,include_all=False):
    reader=csv.DictReader(io.StringIO(raw)); required={'Model','Organization','Publication date'}
    if not required.issubset(reader.fieldnames or []): raise ValueError('Unexpected Epoch CSV columns')
    models=[]; seen=set()
    for row in reader:
        name=(row.get('Model') or '').strip(); org=(row.get('Organization') or '').strip() or 'Unknown developer'; domain=row.get('Domain') or ''
        if not name or (not include_all and not re.search('language|multimodal|text',domain,re.I)): continue
        key=ident(name,org)
        if key in seen: continue
        seen.add(key); date=(row.get('Publication date') or '').strip(); year=int(date[:4]) if re.match(r'^\d{4}',date) else None
        models.append(dict(id=key,name=name,org=org,country=(row.get('Country (of organization)') or '').strip(),year=year,date=date,source=safeurl(row.get('Link')) or DOC,base_model=row.get('Base model') or '',domain=domain,provenance='Epoch AI',date_note='Publication date may be estimated by Epoch AI'))
    return models
def hf(repo):
    if not re.fullmatch(r'[\w.-]+/[\w.-]+',repo): raise ValueError('Expected owner/model repository ID')
    data=json.loads(fetch('https://huggingface.co/api/models/'+urllib.parse.quote(repo,safe='/'))); card=data.get('cardData') or {}
    if data.get('id','').casefold()!=repo.casefold() or not isinstance(data.get('sha'),str) or not isinstance(card,dict): raise ValueError('Unexpected Hugging Face model response')
    return dict(revision=data['sha'],repo=repo,source='https://huggingface.co/'+repo,base_models=arr(card.get('base_model')),relation=card.get('base_model_relation'),datasets=arr(card.get('datasets')),license=card.get('license'),provenance='Hugging Face model-card metadata; requires review')
