from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"


def load_levels():
    levels = []
    for i in range(1, 11):
        path = CONTENT / "levels" / f"level{i:02d}.yaml"
        if path.exists():
            with open(path, encoding="utf-8") as f:
                levels.append(yaml.safe_load(f))
    return sorted(levels, key=lambda l: l["id"])


def load_bosses():
    bosses = {}
    for path in (CONTENT / "bosses").glob("*.yaml"):
        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
            bosses[data["id"]] = data
    return bosses


class ContentDb:
    def __init__(self):
        self.levels = load_levels()
        self.bosses = load_bosses()

    def level(self, n):
        for l in self.levels:
            if l["id"] == n:
                return l
        return None

    def boss(self, boss_id):
        return self.bosses.get(boss_id)
