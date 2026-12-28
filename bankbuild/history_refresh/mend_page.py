"""The before-and-after page of the history bank: `bankbuild.mending.page`, with the bank's name filled in."""
import sys

from bankbuild.mending.page import main

if __name__ == '__main__':
    main(['history', *sys.argv[1:]])
