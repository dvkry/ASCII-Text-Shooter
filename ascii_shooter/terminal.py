import ctypes
import msvcrt
import sys
import time

from .grid import COLS, ROWS, TICK_RATE, Cell, ScreenBuffer

ENABLE_VIRTUAL_TERMINAL_PROCESSING = 0x0004


def setup_terminal():
    if sys.platform == "win32":
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)
        mode = ctypes.c_ulong()
        kernel32.GetConsoleMode(handle, ctypes.byref(mode))
        kernel32.SetConsoleMode(handle, mode.value | ENABLE_VIRTUAL_TERMINAL_PROCESSING)
    sys.stdout.write("\x1b[?1049h\x1b[?25l\x1b[0m")
    sys.stdout.flush()


def restore_terminal():
    sys.stdout.write("\x1b[0m\x1b[?25h\x1b[?1049l")
    sys.stdout.flush()


# VGA palette index 0-15 → ANSI *foreground* codes (NOT 30+index; that breaks at 10+)
# Index 10 was becoming \x1b[40m (bg black), 12 → \x1b[42m (bg green), etc.
_FG_SGR = (30, 34, 32, 36, 31, 35, 33, 37, 90, 94, 92, 96, 91, 95, 93, 97)


def _sgr(cell: Cell) -> str:
    """Foreground-only SGR; 49m resets background so nothing paints as a color block."""
    if cell.ch == " " and cell.fg == 0:
        return "\x1b[0;49m"
    fg = cell.fg
    if fg < 0 or fg > 15:
        fg = 7
    return f"\x1b[0;{_FG_SGR[fg]};49m"


class Renderer:
    def __init__(self):
        self.previous = ScreenBuffer()
        self.first = True

    def render(self, buf: ScreenBuffer):
        if self.first:
            sys.stdout.write("\x1b[2J\x1b[0m")
            self.first = False
        batch = []
        for y in range(ROWS):
            for x in range(COLS):
                cell = buf.cells[y][x]
                prev = self.previous.cells[y][x]
                if cell == prev:
                    continue
                batch.append(f"\x1b[{y + 1};{x + 1}H")
                batch.append(_sgr(cell))
                batch.append(cell.ch)
                self.previous.cells[y][x] = Cell(cell.ch, cell.fg)
        sys.stdout.write("".join(batch))
        sys.stdout.flush()


_VK_LEFT = 0x25
_VK_RIGHT = 0x27
_VK_A = 0x41
_VK_D = 0x44
_VK_SPACE = 0x20


def _win_key_held(vk):
    return bool(ctypes.windll.user32.GetAsyncKeyState(vk) & 0x8000)


def _movement_held():
    """Held keys via GetAsyncKeyState — avoids console key-repeat delay on Windows."""
    if sys.platform != "win32":
        return False, False, False
    left = _win_key_held(_VK_LEFT) or _win_key_held(_VK_A)
    right = _win_key_held(_VK_RIGHT) or _win_key_held(_VK_D)
    fire = _win_key_held(_VK_SPACE)
    return left, right, fire


def poll_input(mode="play"):
    state = {
        "left": False,
        "right": False,
        "fire": False,
        "bomb": False,
        "pause": False,
        "mute": False,
        "confirm": False,
        "quit": False,
        "char": None,
    }

    if mode == "initials":
        while msvcrt.kbhit():
            ch = msvcrt.getwch()
            if ch in ("\r", "\n"):
                state["confirm"] = True
            elif ch.isalpha():
                state["char"] = ch.upper()
        return state

    held_left, held_right, held_fire = _movement_held()

    while msvcrt.kbhit():
        ch = msvcrt.getwch()
        if ch in ("\x00", "\xe0"):
            ch2 = msvcrt.getwch()
            if ch2 == "K":
                state["left"] = True
            elif ch2 == "M":
                state["right"] = True
            continue
        low = ch.lower()
        if low == "a":
            state["left"] = True
        elif low == "d":
            state["right"] = True
        elif ch == " ":
            state["fire"] = True
        elif low == "b":
            state["bomb"] = True
        elif low in ("p", "\x1b"):
            state["pause"] = True
        elif low == "m":
            state["mute"] = True
        elif ch in ("\r", "\n"):
            state["confirm"] = True
        elif low == "q":
            state["quit"] = True
        elif low == "c":
            state["char"] = "C"
        elif ch.isalpha():
            state["char"] = ch.upper()

    # Async poll wins for held movement/fire (no initial pause before repeat).
    state["left"] = held_left
    state["right"] = held_right
    state["fire"] = held_fire
    return state


def tick_sleep(start, tick_s=None):
    if tick_s is None:
        tick_s = 1.0 / TICK_RATE
    elapsed = time.perf_counter() - start
    remaining = tick_s - elapsed
    if remaining > 0:
        time.sleep(remaining)
