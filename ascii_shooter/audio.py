import threading

try:
    import winsound
except ImportError:
    winsound = None


class Audio:
    def __init__(self, muted=False):
        self.muted = muted

    def toggle_mute(self):
        self.muted = not self.muted

    def _beep(self, freq, dur):
        if self.muted or winsound is None:
            return
        threading.Thread(
            target=winsound.Beep, args=(int(freq), int(dur)), daemon=True
        ).start()

    def sfx(self, name):
        table = {
            "shoot": (880, 50),
            "enemy_hit": (220, 80),
            "explosion": (110, 200),
            "powerup": (523, 150),
            "player_hit": (55, 300),
            "boss_hit": (165, 100),
        }
        if name in table:
            f, d = table[name]
            self._beep(f, d)

    def jingle(self, name):
        """Short multi-note cutscene stingers."""
        tunes = {
            "boss_intro": [
                (110, 90),
                (98, 90),
                (87, 90),
                (73, 120),
                (55, 180),
                (73, 100),
                (55, 260),
            ],
            "level_warp": [
                (262, 70),
                (330, 70),
                (392, 70),
                (523, 90),
                (659, 110),
                (784, 140),
                (988, 220),
            ],
        }
        notes = tunes.get(name)
        if not notes or self.muted or winsound is None:
            return

        def play():
            for freq, dur in notes:
                winsound.Beep(int(freq), int(dur))

        threading.Thread(target=play, daemon=True).start()
