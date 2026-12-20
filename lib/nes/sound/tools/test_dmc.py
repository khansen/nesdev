#!/usr/bin/env python3
"""Exercise DMC bounds with real XORcyst labels, fixups and linked bytes."""

import subprocess
import tempfile
import unittest
from pathlib import Path

import validate_dmc as dmc


def fixture(payload, table):
    return (".public dmc_sample_table\n.public dmc_sample_table_end\n"
            f"{payload}\ndmc_sample_table:\n{table}\ndmc_sample_table_end:\n")


def sample(size):
    return f"kick:\n.rept {size}\n.db $AA\n.endm"


KICK = ".db $0F,$48,(kick-$C000)/64,$10"


class DmcTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def build(self, source, base=0xC000):
        (self.root / "dmcdata.asm").write_text(source)
        subprocess.run(["xasm", "--no-warn", "dmcdata.asm", "-o", "dmcdata.o"],
                       cwd=self.root, check=True)
        data, records = dmc.check_object(self.root, base, ["xasm"])
        (self.root / "link.s").write_text(
            f"output{{file=prg.bin}}\nbank{{size=$2000,origin=${base:04X}}}\n"
            "link{file=dmcdata.o}\n")
        subprocess.run(["xlnk", "link.s"], cwd=self.root, check=True)
        linked = (self.root / "prg.bin").read_bytes()
        self.assertEqual(linked[:len(data)], data)
        return records

    def test_relocation_and_deliberate_sharing(self):
        source = fixture(sample(321), KICK + "\n.db $0A,$00,(kick+64-$C000)/64,$10")
        old = self.build(source)
        new = self.build(source, 0xE000)
        self.assertEqual([r.start for r in new], [0xE000, 0xE040])
        self.assertEqual([len(r.payload) for r in new], [257, 257])
        self.assertNotEqual(old[0].regs, new[0].regs)
        dmc.compare(old, new)

    def test_unaligned_and_literal(self):
        with self.assertRaisesRegex(ValueError, "unaligned"):
            self.build(fixture(".db 0\n" + sample(257), KICK))
        with self.assertRaisesRegex(ValueError, "expected"):
            self.build(fixture(sample(257), ".db $0F,$48,0,$10"))

    def test_next_sample_and_table(self):
        for extra in ("", "\nsnare:\n.db $FF", "\nmetadata:\n.db 1,2,3,4"):
            with self.subTest(extra=extra), self.assertRaisesRegex(ValueError, "overlaps"):
                self.build(fixture(sample(256) + extra, KICK))
        with self.assertRaisesRegex(ValueError, "overlaps"):
            self.build(fixture(sample(64) + "\nsnare:\n.db $FF", KICK.replace("kick", "kick+64")))

    def test_table_span(self):
        for table in ("", KICK + "\n.db 1,2,3", "\n".join([KICK] * 65)):
            with self.subTest(size=len(table)), self.assertRaisesRegex(ValueError, "invalid DMC table"):
                self.build(fixture(sample(257), table))
        self.assertEqual(len(self.build(fixture(sample(257), "\n".join([KICK] * 64)))), 64)

    def test_embedded_registers_and_vectors(self):
        with self.assertRaisesRegex(ValueError, "embedded"):
            self.build(fixture(sample(257) + "\n" + KICK, KICK))
        with self.assertRaisesRegex(ValueError, "vectors"):
            self.build(fixture(sample(257), KICK), 0xFEC0 + 64)

    def test_last_byte_and_registers(self):
        old = self.build(fixture(sample(257), KICK))
        changed = self.build(fixture(sample(256) + "\n.db $AB", KICK))
        self.assertNotEqual(old[0].describe()["sha256"], changed[0].describe()["sha256"])
        with self.assertRaisesRegex(ValueError, "stream changed"):
            dmc.compare(old, changed)
        for value in ("$0F", "$48", "$10"):
            new = self.build(fixture(sample(257), KICK.replace(value, "$01")))
            with self.assertRaisesRegex(ValueError, "rate, DAC or length"):
                dmc.compare(old, new)


if __name__ == "__main__":
    unittest.main()
