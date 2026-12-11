"""Explicit delivery modes, shared by desktop, MCP and generation receipts."""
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
