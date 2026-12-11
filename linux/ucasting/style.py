"""Native Qt visual system; no web view or network assets."""
STYLE = '''
* { font-family: "Inter", "Noto Sans", sans-serif; font-size: 14px; }
QMainWindow, QWidget#Root, QStackedWidget { background: #17191e; color: #f0f1f5; }
QWidget { color: #e7e9ef; }
QFrame#Topbar { background: #1b1d23; border-bottom: 1px solid #30333d; }
QFrame#Sidebar { background: #1b1d23; border-right: 1px solid #30333d; }
QFrame#Card { background: #22252d; border: 1px solid #343844; border-radius: 14px; }
QFrame#SoftCard { background: #20232a; border: 1px solid #2c303a; border-radius: 14px; }
QFrame#Character { background: #22252d; border: 1px solid #353945; border-radius: 13px; }
QFrame#Character[selected="true"] { background: #20334e; border: 1px solid #4d94ff; }
QFrame#Voice { background: #22252d; border: 1px solid #343844; border-radius: 14px; }
QFrame#Voice[selected="true"] { background: #202f2b; border: 1px solid #42c98e; }
QFrame#Voice:hover, QFrame#Character:hover { border-color: #68748e; }
QLabel { background: transparent; border: none; }
QLabel#Title { font-size: 26px; font-weight: 700; color: #f7f8fb; }
QLabel#Section { color: #9299ab; font-size: 12px; font-weight: 600; letter-spacing: 1.5px; }
QLabel#Muted { color: #979fb1; }
QLabel#Small { color: #949db0; font-size: 12px; }
QLabel#Name { font-size: 16px; font-weight: 650; color: #f4f6fb; }
QLabel#Avatar { background: #303e59; color: #abcaff; border-radius: 11px; font-size: 19px; font-weight: 700; }
QLabel#Badge { background: #30343e; color: #b7bfce; border-radius: 10px; padding: 4px 10px; font-size: 12px; }
QLabel#Badge[state="green"] { background: #1f3b30; color: #69dfaa; }
QLabel#Badge[state="amber"] { background: #413622; color: #edc46f; }
QLabel#Badge[state="blue"] { background: #233856; color: #9cc4ff; }
QPushButton { background: #30343e; color: #e6eaf2; border: 1px solid transparent; border-radius: 9px; padding: 10px 15px; font-weight: 500; }
QPushButton:hover { background: #3a404d; }
QPushButton:pressed { background: #465064; }
QPushButton:disabled { background: #272b33; color: #6d7585; }
QPushButton[role="primary"] { background: #2183ff; color: white; font-weight: 600; }
QPushButton[role="primary"]:hover { background: #4196ff; }
QPushButton[role="success"] { background: #286d50; color: #bdf4d7; }
QPushButton[role="success"]:hover { background: #34815f; }
QPushButton[role="ghost"] { background: transparent; color: #b1bbcf; border-color: #383e4b; }
QPushButton[role="ghost"]:hover { background: #2a303b; }
QPushButton[role="nav"] { background: transparent; text-align: left; padding: 14px; color: #b4bdce; border-radius: 10px; }
QPushButton[role="nav"]:checked { background: #213b5d; color: #a7ceff; border: 1px solid #2b527c; }
QPushButton[role="nav"]:hover { background: #282e39; }
QPushButton[role="chip"] { background: #2c3039; color: #b8c0ce; border-radius: 15px; padding: 7px 12px; font-size: 12px; }
QPushButton[role="chip"]:checked { background: #244b7e; color: #bddcff; border: 1px solid #3574be; }
QPushButton[role="star"] { background: transparent; padding: 2px; color: #7e899d; font-size: 21px; }
QPushButton[role="star"]:checked { color: #f0c767; }
QPushButton[role="play"] { background: #257ff0; border-radius: 17px; padding: 6px; }
QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QDoubleSpinBox { background: #1b1e25; border: 1px solid #3a404e; border-radius: 9px; padding: 10px; color: #e6ebf5; selection-background-color: #2664a8; }
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QDoubleSpinBox:focus { border-color: #548fe6; }
QLineEdit::placeholder { color: #737d90; }
QComboBox::drop-down { border: none; width: 23px; }
QComboBox QAbstractItemView { background: #242a35; color: #e5e9f2; selection-background-color: #285086; padding: 6px; border: 1px solid #414a5a; }
QScrollArea { border: none; background: transparent; }
QScrollArea > QWidget > QWidget { background: transparent; }
QScrollBar:vertical { background: transparent; width: 8px; margin: 3px 0; }
QScrollBar::handle:vertical { background: #424a5a; border-radius: 4px; min-height: 35px; }
QScrollBar::handle:vertical:hover { background: #64708a; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QScrollBar:horizontal { height: 0px; }
QTabWidget::pane { border: none; background: transparent; }
QTabBar::tab { background: #252a34; color: #a7b0c2; padding: 11px 17px; margin: 0 3px 12px 0; border-radius: 8px; }
QTabBar::tab:selected { background: #234575; color: #b8d7ff; }
QCheckBox { color: #b7c1d3; spacing: 10px; }
QCheckBox::indicator { width: 18px; height: 18px; background: #1a1e26; border: 1px solid #4b566c; border-radius: 5px; }
QCheckBox::indicator:checked { background: #2583f7; border-color: #78b1ff; }
QProgressBar { background: #2c333f; border: none; border-radius: 3px; max-height: 4px; }
QProgressBar::chunk { background: #4a98ff; border-radius: 3px; }
QTableWidget { background: #1b1e25; alternate-background-color: #222630; color: #e7eaf2; border: 1px solid #343b49; border-radius: 12px; gridline-color: #303746; selection-background-color: #234575; selection-color: #edf5ff; }
QTableWidget::item { padding: 9px; }
QHeaderView::section { background: #262c37; color: #aab8cf; border: none; border-bottom: 1px solid #3c4658; padding: 12px; }
QTableCornerButton::section { background: #262c37; border: none; }
QSplitter::handle { background: transparent; width: 14px; }
QToolTip { color: #ecf1fa; background: #303746; border: 1px solid #515e75; padding: 7px; }
QMessageBox, QInputDialog, QFileDialog, QDialog { background: #222630; color: #edf2fb; }
'''
