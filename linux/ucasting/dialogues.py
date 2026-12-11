"""Import the dialogue formats accepted by the upstream Mac application."""
import csv
import io
from pathlib import Path
from .catalog import LANGUAGES

def convert(text,extension,lang='fr',name='Projet importé'):
    grouped={};extension=extension.lower().lstrip('.')
    if extension in ('csv','tsv'):
        first=text.splitlines()[0] if text.strip() else ''
        delimiter='\t' if extension=='tsv' else ';' if ';' in first else ','
        rows=list(csv.reader(io.StringIO(text.lstrip('\ufeff')),delimiter=delimiter))
        if rows and rows[0] and rows[0][0].strip().lower() in ('personnage','character','name','nom','personaje','personaggio'):rows=rows[1:]
        items=[(r[0],r[1],r[2].strip().lower() if len(r)>2 and r[2].strip() else lang) for r in rows if len(r)>=2]
    else:items=[(*row.split(':',1),lang) for row in text.splitlines() if ':' in row]
    for character,line,code in items:
        character=character.strip();line=line.strip()
        if not character or not line:continue
        if code not in LANGUAGES:raise ValueError('Langue de dialogue non prise en charge : '+code)
        if character.isupper():character=character.title()
        grouped.setdefault(character,{}).setdefault(code,[]).append(line)
    if not grouped:raise ValueError('Aucun dialogue reconnu. Utilisez NOM : réplique, ou personnage;réplique;langue.')
    languages=list(dict.fromkeys(code for lines in grouped.values() for code in lines))
    if len(languages)>2:raise ValueError('Un projet accepte une ou deux langues ; séparez les autres langues.')
    return dict(format='mcasting-project/1',name=name,languages=languages,characters=[dict(id=n.casefold(),name=n,lines=ls) for n,ls in grouped.items()])
