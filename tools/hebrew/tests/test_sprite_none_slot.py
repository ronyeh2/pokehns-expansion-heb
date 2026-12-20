import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sprite_none_slot  # noqa: E402

SPRITE_H = '''#define MAX_SPRITES 64
#define SPRITE_NONE 0xFF
'''

# gSprites at 0x0203A768, 65 entries of 0x44 bytes: gSprites[255] is 0x0203EB24-0x0203EB67.
NM_FREE = '''0203a2e8 00000100 B gOamMatrices
0203a768 00001144 B gSprites
0203c884 00000180 B gWindows
08000000 T Start
'''


def nm_with(extra):
    return NM_FREE + extra


class ReadSpriteH(unittest.TestCase):
    def test_values(self):
        self.assertEqual(sprite_none_slot.read_sprite_h(SPRITE_H), (64, 255))

    def test_missing(self):
        with self.assertRaises(ValueError):
            sprite_none_slot.read_sprite_h('#define MAX_SPRITES 64\n')


class Check(unittest.TestCase):
    def run_check(self, nm_text):
        return sprite_none_slot.check(sprite_none_slot.parse_nm(nm_text), 64, 255)

    def test_free_slot(self):
        r = self.run_check(NM_FREE)
        self.assertEqual((r['lo'], r['hi'], r['sprite_size']), (0x0203EB24, 0x0203EB68, 0x44))
        self.assertEqual(r['overlaps'], [])
        self.assertTrue(r['in_ewram'])
        self.assertEqual(r['ewram_end'], 0x0203CA04)

    def test_symbol_inside(self):
        r = self.run_check(nm_with('0203eb40 00000004 b sCounter\n'))
        self.assertEqual([s[3] for s in r['overlaps']], ['sCounter'])

    def test_symbol_across_the_start(self):
        r = self.run_check(nm_with('0203eb00 00000030 B gBuffer\n'))
        self.assertEqual([s[3] for s in r['overlaps']], ['gBuffer'])

    def test_symbol_ending_at_the_start_is_free(self):
        r = self.run_check(nm_with('0203eb00 00000024 B gBuffer\n'))
        self.assertEqual(r['overlaps'], [])

    def test_symbol_starting_at_the_end_is_free(self):
        r = self.run_check(nm_with('0203eb68 00000010 B gAfter\n'))
        self.assertEqual(r['overlaps'], [])

    def test_sizeless_label_inside(self):
        r = self.run_check(nm_with('0203eb24 B gLabel\n'))
        self.assertEqual([s[3] for s in r['overlaps']], ['gLabel'])

    def test_outside_ewram(self):
        r = self.run_check('0203f000 00001144 B gSprites\n')
        self.assertFalse(r['in_ewram'])

    def test_no_gsprites(self):
        with self.assertRaises(ValueError):
            self.run_check('0203c884 00000180 B gWindows\n')

    def test_size_not_whole_entries(self):
        with self.assertRaises(ValueError):
            self.run_check('0203a768 00001145 B gSprites\n')


class Main(unittest.TestCase):
    def run_main(self, nm_text):
        with tempfile.TemporaryDirectory() as d:
            header = os.path.join(d, 'sprite.h')
            with open(header, 'w') as f:
                f.write(SPRITE_H)
            listing = os.path.join(d, 'nm.txt')
            with open(listing, 'w') as f:
                f.write(nm_text)
            fake_nm = os.path.join(d, 'nm')
            with open(fake_nm, 'w') as f:
                f.write('#!/bin/sh\ncat "%s"\n' % listing)
            os.chmod(fake_nm, 0o755)
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                status = sprite_none_slot.main(['x.elf', '--nm', fake_nm, '--sprite-h', header])
            return status, out.getvalue() + err.getvalue()

    def test_free(self):
        status, text = self.run_main(NM_FREE)
        self.assertEqual(status, 0)
        self.assertIn('0x0203EB24-0x0203EB67', text)
        self.assertIn('is free', text)

    def test_taken(self):
        status, text = self.run_main(nm_with('0203eb40 00000004 b sCounter\n'))
        self.assertEqual(status, 1)
        self.assertIn('sCounter', text)

    def test_setup_error(self):
        status, text = self.run_main('0203c884 00000180 B gWindows\n')
        self.assertEqual(status, 2)
        self.assertIn('no gSprites', text)


if __name__ == '__main__':
    unittest.main()
