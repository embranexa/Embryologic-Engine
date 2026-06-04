from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QSizePolicy, QTextEdit
from windows.base import Window_Base

from utils.paths import AUDIO_DECOMPOSITOR_DIR
SONGS_CONTAINER = AUDIO_DECOMPOSITOR_DIR / 'assets/1_songs.txt'

class Window_Decomposite_Audio(Window_Base):
    def __init__(self,router):
        super().__init__(router,title='Decomposite Audio')

    def hydrate(self):

        horizontal = QHBoxLayout()
        self.layout.addLayout(horizontal)

        self.generate_editor_panel(horizontal)
        self.generate_feedback_panel(horizontal)
        self.generate_exit_button()
        
    def generate_editor_panel(self,stack):
        
        editor_panel = Window_Base.generate_panel(stack)

        Window_Base.generate_label(
            stack=editor_panel,
            text='Song Editor'
        )
        editor_panel.addWidget(self.generate_song_editor())
        Window_Base.generate_button(
            stack=editor_panel,
            text='Decomposite',
            callback=self.decomposite
        )

    def generate_song_editor(self):
        
        song_editor = QTextEdit()
        song_editor.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        song_editor.setMinimumWidth(200)  
        song_editor.setObjectName('editor')

        with open(SONGS_CONTAINER, 'r') as songs_container:
            songs = songs_container.read()
            song_editor.setText(songs)

        self.song_editor = song_editor

        return song_editor
    
    def decomposite(self):
        songs = self.song_editor.toPlainText()

        with open(SONGS_CONTAINER, 'w', encoding='utf-8') as f:
            f.write(songs)
            
        self.run_py_script('decomposite_audio.py',
                             args=['1','8'],
                             operator_dir=AUDIO_DECOMPOSITOR_DIR)