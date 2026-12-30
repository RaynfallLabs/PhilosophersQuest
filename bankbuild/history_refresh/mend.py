"""The mending of the history bank: `bankbuild.mending.mend`, with the bank's name filled in."""
import sys

from bankbuild.mending.mend import main

if __name__ == '__main__':
    main(['history', *sys.argv[1:]])
