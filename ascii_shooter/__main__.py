import argparse

import sys

import time



from . import grid





def main():

    parser = argparse.ArgumentParser(description="ASCII Text Shooter")

    parser.add_argument("--mute", action="store_true", help="Start muted")

    parser.add_argument(

        "--fps",

        type=int,

        default=120,

        metavar="N",

        help="Target refresh rate (default: 120, try 60 on slower terminals)",

    )

    args = parser.parse_args()

    grid.TICK_RATE = max(30, min(240, args.fps))



    from .game import Game

    from .terminal import Renderer, poll_input, restore_terminal, setup_terminal, tick_sleep



    setup_terminal()

    renderer = Renderer()

    game = Game(mute=args.mute)



    try:

        while True:

            start = time.perf_counter()

            inp_mode = "initials" if game.state == "high_score" else "play"
            inp = poll_input(inp_mode)

            if inp["quit"] and game.state == "title":

                break

            buf = game.tick(inp)

            renderer.render(buf)

            tick_sleep(start)

    except KeyboardInterrupt:

        pass

    finally:

        restore_terminal()



    return 0





if __name__ == "__main__":

    sys.exit(main())

