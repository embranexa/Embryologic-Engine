from windows.base import Window_Base

from utils.file_utils import get_dirs

from utils.paths import AUDIO_DECOMPOSITOR_DIR
SONGS_CONTAINER = AUDIO_DECOMPOSITOR_DIR / 'assets_cache'

class Window_Load_Song(Window_Base):
    def __init__(self,router):
        super().__init__(router,title='Load Song')

    def hydrate(self):

        self.song_list_container = Window_Base.generate_panel(self.horizontal).layout()

        self.generate_feedback_panel(self.horizontal)
        self.generate_exit_button()

    def refresh_song_list(self):

        # Remove all widgets from the song_list_container
        while self.song_list_container.count():
            item = self.song_list_container.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        Window_Base.generate_label(
            stack=self.song_list_container,
            text='Song List'
        )

        # Rebuild the button stack
        songs = [s.name for s in get_dirs(SONGS_CONTAINER)]
        for song in songs:
            Window_Base.generate_button(
                stack=self.song_list_container,
                text=song,
                callback=lambda checked=False, s=song: self.load_song(s)
            )

        self.song_list_container.addStretch()

    def on_activated(self):
        self.refresh_song_list()
    
    def load_song(self,song):
        self.run_py_operator('load_song',args=[song])