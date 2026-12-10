"""Exercise real Tk widgets and callbacks against temporary data; no real user projects."""
import json
import tempfile
import tkinter as tk
from pathlib import Path
from unittest.mock import patch
from mcasting.core import Store
from mcasting.ui import App

def run():
    with tempfile.TemporaryDirectory() as tmp:
        root=tk.Tk(); store=Store(Path(tmp)/'data'); app=App(root,store); root.geometry('1100x820'); root.update()
        assert root.winfo_viewable()
        assert app.text.winfo_viewable(), 'Generation text hidden below window'
        assert app.text.winfo_rooty()+app.text.winfo_height()<root.winfo_rooty()+root.winfo_height(), 'Generation controls clipped'
        assert app.lines.winfo_viewable(), 'Character lines hidden below window'
        with patch('mcasting.ui.simpledialog.askstring',return_value='Test interface Jupiter'),patch('mcasting.ui.filedialog.askdirectory',return_value=tmp):app.new_project()
        with patch('mcasting.ui.simpledialog.askstring',return_value='Narratrice'):app.add_character()
        cid=app.characters.get_children()[0]; app.characters.selection_set(cid); root.update(); app.select_character()
        app.role.set('Guide'); app.lines.insert('1.0','Bonjour depuis Jupiter.'); app.save_character()
        vid=app.voices.get_children()[0]; app.voices.selection_set(vid); app.assign(); root.update()
        assert store.project(app.project_id)['characters'][0]['voiceID']==vid
        with patch('mcasting.ui.filedialog.askdirectory',return_value=tmp):app.export_casting()
        data=json.loads((Path(tmp)/'casting.json').read_text()); assert data['format']=='mcasting/1'; assert data['characters'][cid]['role']=='Guide'
        spec=store.export_project(app.project_id); path=Path(tmp)/'import.json'; path.write_text(json.dumps(spec))
        with patch('mcasting.ui.filedialog.askopenfilename',return_value=str(path)):app.import_file()
        assert len(store.projects())==1; assert len(store.projects()[0]['characters'])==1
        app.search.set('Lucien'); root.update(); assert 0<len(app.voices.get_children())<600
        result=dict(display=root.winfo_screenwidth(),mapped=bool(root.winfo_viewable()),project=True,character=True,assignment=True,export=True,reimport=True,filter=True)
        # Optional screenshot of the real mapped desktop window, if ImageMagick is available.
        root.destroy(); return result
if __name__=='__main__':print(json.dumps(run(),indent=2))
