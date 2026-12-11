"""Exercise real Qt decoding, position-preserving pause, resume, stop and EOF."""
import array,json,math,os,tempfile,time,wave
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtMultimedia import QMediaPlayer
from ucasting.core import Store
from ucasting.ui import App

def run():
    os.environ['UCASTING_TEST']='1';app=QApplication.instance() or QApplication([])
    def events(seconds):
        deadline=time.monotonic()+seconds
        while time.monotonic()<deadline:app.processEvents();time.sleep(.01)
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'tone.wav'
        with wave.open(str(path),'wb') as f:
            f.setparams((1,2,24000,0,'NONE',''))
            f.writeframes(array.array('h',(int(1000*math.sin(2*math.pi*220*i/24000)) for i in range(24000*4))).tobytes())
        window=App(Store(Path(tmp)/'data'));window.audio_output.setVolume(0);window.show();app.processEvents()
        assert not window.pause_button.isEnabled() and not window.stop_button.isEnabled()
        window.audio=str(path);window.play();events(.7)
        assert window.player.error()==QMediaPlayer.NoError,window.player.errorString()
        assert window.player.playbackState()==QMediaPlayer.PlayingState and window.player.position()>100
        window.pause_button.click();events(.1);position=window.player.position();events(.4)
        assert window.player.playbackState()==QMediaPlayer.PausedState
        assert abs(window.player.position()-position)<25 and window.pause_button.text()=='Reprendre'
        window.pause_button.click();events(.4)
        assert window.player.position()>position+100 and window.pause_button.text()=='Pause'
        window.pause_button.click();events(.1);window.stop_button.click();events(.1)
        assert window.player.playbackState()==QMediaPlayer.StoppedState and window.player.position()==0
        assert not window.pause_button.isEnabled() and not window.stop_button.isEnabled()
        window.play();events(4.5)
        assert window.player.mediaStatus()==QMediaPlayer.EndOfMedia
        assert not window.pause_button.isEnabled() and not window.stop_button.isEnabled()
        window.play();events(.2);window.pause_button.click();window.close();events(.1)
        assert window.player.playbackState()==QMediaPlayer.StoppedState
    return dict(real_qt_decoder=True,pause_preserves_position=True,resume=True,stop_while_paused=True,end_of_media=True,close_while_paused=True)
if __name__=='__main__':print(json.dumps(run(),indent=2))
