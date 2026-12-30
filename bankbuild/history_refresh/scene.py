"""The scene readers of the history bank: `bankbuild.mending.scene`, with the bank's name filled in."""
import sys

from bankbuild.mending.scene import main

if __name__ == '__main__':
    main(['history', *sys.argv[1:]])
