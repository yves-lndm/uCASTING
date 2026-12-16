"""Explicit delivery modes, shared by desktop, MCP and generation receipts."""
import re

EMOTIONS = {
    'neutral': ('Neutre', 'Speak naturally in a neutral, conversational tone.'),
    'happy': ('Joyeux', 'Speak with a joyful, delighted and lively tone, with a bright smile in the voice.'),
    'sad': ('Triste', 'Speak sadly and slowly, with a subdued, sorrowful tone.'),
    'angry': ('En colère', 'Speak with controlled anger, tension and a firm, forceful delivery.'),
    'tired': ('Fatigué', 'Speak with a tired, low-energy, weary tone and a slower pace.'),
    'whisper': ('Murmuré', 'Whisper softly and intimately, with a quiet, breathy delivery.'),
    'excited': ('Enthousiaste', 'Speak with enthusiasm, excitement and lively expressive intonation.'),
}

def instruction(emotion='neutral', style=''):
    if emotion not in EMOTIONS:
        raise ValueError('Émotion inconnue : '+str(emotion))
    extra=' '.join(str(style).replace('(',' ').replace(')',' ').split())
    if len(extra)>600: raise ValueError('Consigne trop longue (600 caractères maximum).')
    return EMOTIONS[emotion][1]+(' Additional direction: '+extra if extra else '')

# Adapted from mCASTING v2.9.1, LibraryGenerator.Delivery (MIT).
def cues(text):
    hints = []
    if '!' in text:
        hints.append('lively and emphatic on the exclamations')
    if '?' in text:
        hints.append('rising, curious intonation on the questions')
    if '…' in text or '...' in text:
        hints.append('hesitant, trailing off at the ellipses')
    return ', '.join(hints)


def tagged(text, style):
    mood = ', '.join(part.strip() for part in style.split(',')[:3] if part.strip())
    if '[' in text:
        return (f'[{mood}] ' if mood else '') + text
    parts = []
    for sentence in re.split(r'(?<=[.!?…])\s+', text.strip()):
        auto = ''
        if sentence.endswith(('...', '…')):
            auto = 'hesitant, trailing off'
        elif sentence.endswith('!'):
            auto = 'excited, emphatic'
        elif sentence.endswith('?'):
            auto = 'curious, rising intonation'
        tag = ', '.join(filter(None, (mood, auto)))
        parts.append((f'[{tag}] ' if tag else '') + sentence)
        mood = ''
    return ' '.join(parts)


def controls(backend, text, style, emotion):
    if backend == 'expressive':
        return dict(instruction=' '.join(filter(None, (instruction(emotion, style), cues(text)))), emotion=emotion)
    if backend == 'fish':
        return dict(text=tagged(text, style))
    if backend == 'chatterbox':
        return dict(exaggeration=0.85 if style.strip() else 0.7 if '!' in text else 0.5)
    return {}
