#!/usr/bin/env python3
"""Check that no variable sits where gSprites[SPRITE_NONE] lands.

  sprite_none_slot.py [ELF] [--nm NM] [--sprite-h FILE]

GetAnimBattlerSpriteId returns SPRITE_NONE (0xFF) for a battler with no sprite, and some battle
animation tasks still index gSprites with it unchecked. gSprites has MAX_SPRITES + 1 entries, so
such a task reads and writes one struct Sprite far past the end of the array. In the release
layout that slot is EWRAM that no variable uses, so the writes into it change no variable (a task
that goes on to rotate the slot also sets one of the 32 OAM matrices from what it reads there).
This check keeps the slot free: it reads the ELF's symbol table and fails if any symbol overlaps the slot, or if the
slot is not inside EWRAM.

ELF defaults to pokehns.elf. NM defaults to $DEVKITARM/bin/arm-none-eabi-nm, else
arm-none-eabi-nm on PATH. MAX_SPRITES and SPRITE_NONE are read from include/sprite.h.
Exit status 0 when the slot is free, 1 when a symbol is there or the slot is outside EWRAM,
2 for a setup error. Standard library only.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys

EWRAM_START = 0x02000000
EWRAM_END = 0x02040000


def read_sprite_h(text):
    """(MAX_SPRITES, SPRITE_NONE) from the text of include/sprite.h."""
    values = {}
    for name in ('MAX_SPRITES', 'SPRITE_NONE'):
        m = re.search(r'^#define\s+%s\s+(0[xX][0-9A-Fa-f]+|\d+)\b' % name, text, re.M)
        if not m:
            raise ValueError('no #define %s in sprite.h' % name)
        values[name] = int(m.group(1), 0)
    return values['MAX_SPRITES'], values['SPRITE_NONE']


def parse_nm(text):
    """Symbols of `nm -S -n` output as (address, size, type, name); size 0 when nm gives none."""
    symbols = []
    for line in text.splitlines():
        parts = line.split()
        try:
            if len(parts) == 4:
                symbols.append((int(parts[0], 16), int(parts[1], 16), parts[2], parts[3]))
            elif len(parts) == 3:
                symbols.append((int(parts[0], 16), 0, parts[1], parts[2]))
        except ValueError:
            continue
    return symbols


def check(symbols, max_sprites, sprite_none):
    """The slot gSprites[sprite_none] and what overlaps it.

    Returns a dict: lo and hi (the slot, hi exclusive), sprite_size, overlaps (the symbols in the
    slot), in_ewram, and ewram_end (the end of the highest EWRAM symbol). Raises ValueError when
    gSprites is missing or its size is not a whole number of entries."""
    found = [s for s in symbols if s[3] == 'gSprites']
    if not found:
        raise ValueError('no gSprites symbol')
    address, size = found[0][0], found[0][1]
    count = max_sprites + 1
    if size == 0 or size % count:
        raise ValueError('gSprites is %d bytes, not a whole number of %d entries' % (size, count))
    sprite_size = size // count
    lo = address + sprite_none * sprite_size
    hi = lo + sprite_size
    overlaps = [s for s in symbols
                if (s[1] and s[0] < hi and s[0] + s[1] > lo) or (not s[1] and lo <= s[0] < hi)]
    ewram = [s[0] + s[1] for s in symbols if EWRAM_START <= s[0] < EWRAM_END]
    return {'lo': lo, 'hi': hi, 'sprite_size': sprite_size, 'overlaps': overlaps,
            'in_ewram': EWRAM_START <= lo and hi <= EWRAM_END,
            'ewram_end': max(ewram) if ewram else None}


def find_nm(arg):
    if arg:
        return arg
    devkitarm = os.environ.get('DEVKITARM')
    if devkitarm and os.access(os.path.join(devkitarm, 'bin', 'arm-none-eabi-nm'), os.X_OK):
        return os.path.join(devkitarm, 'bin', 'arm-none-eabi-nm')
    return shutil.which('arm-none-eabi-nm')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('elf', nargs='?', default='pokehns.elf')
    ap.add_argument('--nm', help='the nm to run')
    ap.add_argument('--sprite-h', default='include/sprite.h', help='the header with MAX_SPRITES and SPRITE_NONE')
    args = ap.parse_args(argv)

    nm = find_nm(args.nm)
    if not nm:
        print('no arm-none-eabi-nm: set DEVKITARM or pass --nm', file=sys.stderr)
        return 2
    try:
        with open(args.sprite_h, encoding='utf-8') as f:
            max_sprites, sprite_none = read_sprite_h(f.read())
        out = subprocess.run([nm, '-S', '-n', args.elf], capture_output=True, text=True, check=True).stdout
        result = check(parse_nm(out), max_sprites, sprite_none)
    except (OSError, ValueError, subprocess.CalledProcessError) as e:
        print('%s: %s' % (args.elf, e), file=sys.stderr)
        return 2

    slot = 'gSprites[%d] at 0x%08X-0x%08X (%d bytes)' % (sprite_none, result['lo'], result['hi'] - 1, result['sprite_size'])
    if not result['in_ewram']:
        print('%s: %s is outside EWRAM' % (args.elf, slot))
        return 1
    if result['overlaps']:
        print('%s: %s overlaps %s' % (args.elf, slot, ', '.join(
            '%s (0x%08X, %d bytes)' % (s[3], s[0], s[1]) for s in result['overlaps'])))
        return 1
    print('%s: %s is free; the highest EWRAM symbol ends at 0x%08X, %d bytes below it' % (
        args.elf, slot, result['ewram_end'], result['lo'] - result['ewram_end']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
