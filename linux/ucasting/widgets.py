import array
import wave
from pathlib import Path
from PySide6.QtCore import Qt, QByteArray, QSize
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor, QPen
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea, QWidget

PATHS={
 'projects':'<rect x="3" y="4" width="7" height="6" rx="1.5"/><rect x="14" y="4" width="7" height="6" rx="1.5"/><rect x="3" y="14" width="7" height="6" rx="1.5"/><rect x="14" y="14" width="7" height="6" rx="1.5"/>',
 'casting':'<circle cx="12" cy="9" r="4"/><path d="M4 21v-2a7 7 0 0 1 14 0v2M19 3v5M16.5 5.5h5"/>',
 'voices':'<path d="M4 9v6M8 5v14M12 2v20M16 6v12M20 9v6"/>',
 'clone':'<rect x="9" y="2" width="6" height="12" rx="3"/><path d="M5 10v2a7 7 0 0 0 14 0v-2M12 19v3M8 22h8"/>',
 'models':'<rect x="6" y="6" width="12" height="12" rx="3"/><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/>',
 'folder':'<path d="M3 6a2 2 0 0 1 2-2h5l2 3h7a2 2 0 0 1 2 2v10H3z"/>',
 'import':'<path d="M12 3v12M7 10l5 5 5-5M4 16v5h16v-5"/>',
 'export':'<path d="M12 16V3M7 8l5-5 5 5M4 16v5h16v-5"/>',
 'plus':'<path d="M12 4v16M4 12h16"/>',
 'play':'<path d="m8 5 11 7-11 7z" fill="currentColor" stroke="none"/>',
 'search':'<circle cx="10" cy="10" r="6"/><path d="m15 15 6 6"/>',
 'check':'<path d="m4 12 5 5L20 6"/>',
 'chevron':'<path d="m9 5 7 7-7 7"/>',
 'copy':'<rect x="8" y="8" width="12" height="13" rx="2"/><path d="M16 8V3H3v13h5"/>',
 'trash':'<path d="M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7M14 10v7"/>',
}
def icon(name,color='#b5c5df',size=18):
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="{color}" color="{color}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{PATHS.get(name,PATHS["voices"])}</svg>'
    pix=QPixmap(size*2,size*2);pix.fill(Qt.transparent);p=QPainter(pix);QSvgRenderer(QByteArray(svg.encode())).render(p);p.end();pix.setDevicePixelRatio(2);return QIcon(pix)
def label(text='',kind='',wrap=False):
    w=QLabel(str(text));w.setTextFormat(Qt.PlainText);w.setObjectName(kind);w.setWordWrap(wrap);return w
def badge(text,state=''):
    w=label(text,'Badge');w.setProperty('state',state);w.setSizePolicy(w.sizePolicy().Policy.Maximum,w.sizePolicy().Policy.Fixed);return w
def button(text,fn=None,role='',ico=None):
    w=QPushButton(text);w.setCursor(Qt.PointingHandCursor);w.setProperty('role',role)
    if ico:w.setIcon(icon(ico,'#ffffff' if role=='primary' else '#b6c8e4'));w.setIconSize(QSize(17,17))
    if fn:w.clicked.connect(lambda _:fn())
    return w
def panel(kind='Card',padding=18,spacing=12):
    w=QFrame();w.setObjectName(kind);layout=QVBoxLayout(w);layout.setContentsMargins(padding,padding,padding,padding);layout.setSpacing(spacing);return w,layout
def row(spacing=8):
    w=QWidget();layout=QHBoxLayout(w);layout.setContentsMargins(0,0,0,0);layout.setSpacing(spacing);return w,layout
def scroll(widget):
    s=QScrollArea();s.setWidgetResizable(True);s.setWidget(widget);s.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff);return s
def clear(layout):
    while layout.count():
        item=layout.takeAt(0)
        if item.widget():
            widget=item.widget();widget.hide();widget.setParent(None);widget.deleteLater()
        elif item.layout():clear(item.layout())
class ClickCard(QFrame):
    def __init__(self,fn,kind='Card',selected=False):
        super().__init__();self.fn=fn;self.setObjectName(kind);self.setProperty('selected',selected);self.setCursor(Qt.PointingHandCursor)
    def mousePressEvent(self,event):
        if event.button()==Qt.LeftButton:self.fn()
        super().mousePressEvent(event)
class Waveform(QWidget):
    """Draw actual PCM peaks. Missing samples get a quiet baseline, never invented audio."""
    def __init__(self,path=None):
        super().__init__();self.setMinimumHeight(36);self.peaks=[]
        try:
            with wave.open(str(path)) as f:
                if f.getsampwidth()==2:
                    a=array.array('h',f.readframes(min(f.getnframes(),f.getframerate()*30)))
                    step=max(1,len(a)//52);self.peaks=[max(abs(v) for v in a[i:i+step])/32768 for i in range(0,len(a),step)][:52]
        except (OSError,ValueError,TypeError,wave.Error):pass
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing);mid=self.height()/2
        if not self.peaks:
            p.setPen(QPen(QColor('#414958'),2,Qt.SolidLine,Qt.RoundCap));p.drawLine(4,int(mid),self.width()-4,int(mid));return
        maxpeak=max(self.peaks) or 1;n=min(len(self.peaks),max(10,self.width()//5));step=self.width()/n
        p.setPen(QPen(QColor('#7e9dc9'),3,Qt.SolidLine,Qt.RoundCap))
        for i in range(n):
            value=self.peaks[int(i*len(self.peaks)/n)]/maxpeak;h=max(2,value*(self.height()-6)/2);x=int(i*step+step/2);p.drawLine(x,int(mid-h),x,int(mid+h))

# Rebuilding a panel deletes focused buttons. Qt otherwise focuses the next
# descendant and QScrollArea scrolls it into view, often at the end of the list.
from contextlib import contextmanager
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
@contextmanager
def preserve_scroll(area):
    bar=area.verticalScrollBar();position=bar.value();revision=getattr(area,'_scroll_revision',0)+1;area._scroll_revision=revision
    focus=QApplication.focusWidget()
    if focus and area.widget().isAncestorOf(focus):area.viewport().setFocus(Qt.OtherFocusReason)
    try:yield
    finally:
        def restore():
            if getattr(area,'_scroll_revision',None)==revision:bar.setValue(min(position,bar.maximum()))
        restore();QTimer.singleShot(0,restore)
