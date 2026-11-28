import sys
import argparse

from interface.terminal import TerminalApp


def main():
    parser = argparse.ArgumentParser(description="MIA natural-language terminal assistant")
    parser.add_argument("--prompt", help="Run one prompt and exit")
    options = parser.parse_args()
    terminal = TerminalApp()
    return terminal.run_once(options.prompt) if options.prompt else terminal.run()


if __name__ == "__main__":
    sys.exit(main())
