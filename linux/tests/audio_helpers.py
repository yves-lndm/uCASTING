"""Wait for the real Qt decoder while keeping its event loop running."""
import time
from PySide6.QtMultimedia import QMediaPlayer
from PySide6.QtWidgets import QApplication

def wait_audio(window,timeout=20):
    deadline=time.monotonic()+timeout
    while window.player.playbackState()!=QMediaPlayer.StoppedState and time.monotonic()<deadline:
        QApplication.processEvents();time.sleep(.02)
    assert window.player.playbackState()==QMediaPlayer.StoppedState, 'Audio playback did not finish'
    assert window.player.error()==QMediaPlayer.NoError, window.player.errorString()
