"""Generate localized, script-free journal pages from the recorded successful runs."""
from datetime import datetime
from html import escape
from pathlib import Path
from urllib.parse import quote

LABELS = {
    'ru': ('Журнал обновлений','В атлас','Моделей в каталоге','Добавлено','Обновлено','Источники','Сохранены из предыдущей версии','Недоступные карточки','Исходный JSON'),
    'en': ('Update journal','Back to atlas','Models in catalog','Added','Updated','Sources','Retained from previous version','Unavailable model cards','Raw JSON'),
    'pl': ('Dziennik aktualizacji','Wróć do atlasu','Modele w katalogu','Dodane','Zaktualizowane','Źródła','Zachowane z poprzedniej wersji','Niedostępne karty modeli','Dane JSON'),
    'nl': ('Updatelogboek','Terug naar de atlas','Modellen in de catalogus','Toegevoegd','Bijgewerkt','Bronnen','Bewaard uit de vorige versie','Niet-beschikbare modelkaarten','JSON-gegevens'),
}
MONTHS = {
    'ru':'января февраля марта апреля мая июня июля августа сентября октября ноября декабря',
    'en':'January February March April May June July August September October November December',
    'pl':'stycznia lutego marca kwietnia maja czerwca lipca sierpnia września października listopada grudnia',
    'nl':'januari februari maart april mei juni juli augustus september oktober november december',
}

REASONS = {
    'ru': ('Время ожидания истекло', 'Ошибка соединения', 'Некорректный JSON', 'Имя модели не совпало с адресом карточки', 'Некорректные метаданные карточки'),
    'en': ('Request timed out', 'Connection failed', 'Invalid JSON', 'Model identity differs from the card URL', 'Invalid model-card metadata'),
    'pl': ('Upłynął czas oczekiwania', 'Błąd połączenia', 'Niepoprawny JSON', 'Identyfikator modelu nie odpowiada adresowi karty', 'Niepoprawne metadane karty'),
    'nl': ('Time-out', 'Verbinding mislukt', 'Ongeldige JSON', 'Modelidentiteit komt niet overeen met de kaart-URL', 'Ongeldige kaartmetadata'),
}
REASON_KEYS = ('timeout','connection','invalid_json','identity_mismatch','invalid_metadata')

def pages(history, models):
    by_id = {model['id']:model for model in models}
    for lang, labels in LABELS.items():
        title, back, total, added, updated, sources, retained, unavailable, raw = labels
        atlas = ('/' if lang=='en' else '/'+lang+'/')+'genealogy/'
        sections = []
        for entry in reversed(history):
            stamp = datetime.fromisoformat(entry['utc'])
            month = MONTHS[lang].split()[stamp.month-1]
            date = f'{stamp.day} {month} {stamp.year}'
            rows = []
            for key, label in [('added',added),('updated',updated),('retained_missing',retained)]:
                ids = entry[key]
                if not ids: continue
                links = []
                for key_id in sorted(ids,key=lambda i:by_id.get(i,{}).get('name',i).casefold()):
                    model = by_id.get(key_id)
                    if model:
                        links.append(f'<li><a href="{atlas}?model={quote(key_id)}">{escape(model["name"])}</a><small>{escape(model["org"])}</small></li>')
                    else:
                        links.append(f'<li>{escape(key_id)}</li>')
                rows.append(f'<details><summary>{label} <b>{len(ids)}</b></summary><ul>{"".join(links)}</ul></details>')
            hf = [f'<li><a href="https://huggingface.co/{quote(repo)}">{escape(repo)}</a></li>' for repo in entry['hugging_face']]
            rows.append(f'<details><summary>{sources}</summary><p><a href="https://epoch.ai/data/ai-models-documentation">Epoch AI</a> · <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a></p><p>Hugging Face</p><ul>{"".join(hf)}</ul></details>')
            if entry.get('hf_skipped'):
                reasons = dict(zip(REASON_KEYS, REASONS[lang]))
                issues = []
                for item in entry['hf_skipped']:
                    reason = escape(reasons.get(item['reason'], item['reason']))
                    link = 'https://huggingface.co/' + quote(item['repo'])
                    issues.append(f'<li><a href="{link}">{escape(item["name"])}</a><small>{reason}</small></li>')
                rows.append(f'<details><summary>{unavailable} <b>{len(issues)}</b></summary><ul>{"".join(issues)}</ul></details>')
            elif entry.get('hf_unavailable'):
                items=''.join(f'<li>{escape(repo)} · HTTP {int(code)}</li>' for repo,code in entry['hf_unavailable'].items())
                rows.append(f'<details><summary>{unavailable}</summary><ul>{items}</ul></details>')
            sections.append(f'<article><header><div><h2>{date}</h2><time datetime="{escape(entry["utc"])}">{stamp:%H:%M} UTC</time></div><div class="count"><strong>{entry["total"]:,}</strong><small>{total}</small></div></header>{"".join(rows)}</article>'.replace(f'{entry["total"]:,}',f'{entry["total"]:,}'.replace(',',' ') if lang!='en' else f'{entry["total"]:,}'))
        yield Path(atlas.strip('/'))/'updates/index.html',f'''<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} · GT Genealogy</title><link rel="stylesheet" href="/assets/genealogy-journal.css"></head><body><main><nav><a href="{atlas}">{back}</a><a href="/genealogy/sync-log.json">{raw}</a></nav><div class="identity"><span class="mark"></span>GT Genealogy</div><h1>{title}</h1>{''.join(sections)}</main></body></html>'''
