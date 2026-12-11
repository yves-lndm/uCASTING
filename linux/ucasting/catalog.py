"""Faithful translation of upstream Catalog.recipes (MIT, Starbudweiser)."""
import json
from pathlib import Path
DATA = json.loads(Path(__file__).with_name('catalog_data.json').read_text())
LANGUAGES = {k: v for k, v in DATA['languages'].items() if k in ('fr','en','de','es','it','pt','ru','zh','ja','ko')}

def recipes():
    result = []
    def add(id, name, gender, age, pitch, tone, recipe, species=None):
        v = dict(id=id, name=name, gender=gender, age=age, pitch=pitch, tone=tone,
                 recipe=recipe, engine='qwen3-voicedesign', samples={}, custom=False)
        if species: v['species'] = species
        result.append(v)
    def pitch_word(p, g):
        return {'man': {'low':'deep, low-pitched male voice','medium':'medium-pitched male voice','high':'light, higher-pitched male voice'},
                'woman': {'low':'low, husky female voice','medium':'medium-pitched female voice','high':'bright, high-pitched female voice'}}[g][p]
    n = 0
    for g in ('man','woman'):
        names = DATA[g+'Names']
        for age, desc in DATA['ages']:
            for pitch in DATA['pitches']:
                for ti, tone in enumerate(DATA['tones']):
                    n += 1
                    add(f'{g}-{age}-{pitch}-{ti}', f'{names[n % len(names)]} {n}', g, age, pitch, tone,
                        f'A French-speaking person, {desc}, {pitch_word(pitch,g)}, {tone} delivery, natural conversational pace, clear diction.')
        for i in range(30):
            age, desc = DATA['ages'][i % 4]; pitch = DATA['pitches'][(i//4)%3]; tone = DATA['tones'][i%len(DATA['tones'])]
            pace = 'slow, deliberate pace with long pauses' if i%2==0 else 'quick, energetic pace'
            n += 1
            add(f'{g}-x{i}', f'{names[n%len(names)]} {n}', g, age, pitch, tone,
                f'A person, {desc}, {pitch_word(pitch,g)}, {tone} delivery, {pace}, expressive.')
    for k in range(60):
        tone = DATA['tones'][k%len(DATA['tones'])]; who = 'boy' if k%2==0 else 'girl'
        add(f'child-{k}', f'{DATA["childNames"][k%8]} {k+1}', 'child','kid',['medium','high'][k%2],tone,
            f'A {who} aged {5+k%8}, {tone} delivery, playful, natural child voice.')
    for gender, table, pitches in [('animal','animals',['medium','high','low']),('creature','creatures',['low','medium','high'])]:
        for animal in DATA[table]:
            for j, tone in enumerate(DATA['critterTones']):
                recipe = (f'A talking {animal} character voice, {tone}, cartoon-like but believable, expressive, clear speech.' if gender=='animal' else
                          f'The voice of a {animal}: {tone}, otherworldly character voice with distinctive texture, clear speech.')
                add(f'{gender}-{animal}-{j}',f'{animal.capitalize()} {j+1}',gender,'n/a',pitches[j%3],tone,recipe,animal)
    return result

def sample_text(voice, lang):
    i = int(any(s in voice['tone'] for s in ('nervous','mischievous','melancholic')))
    return LANGUAGES[lang]['samples'][i].replace('%@',voice['name'].split()[0])
