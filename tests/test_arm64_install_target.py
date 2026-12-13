#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Guard the three installer fixes confirmed during the SP12 install."""
from pathlib import Path
import unittest


INSTALLER = Path(__file__).resolve().parents[1] / "iso/arm64-install-target.sh"


class InstallerFixesTest(unittest.TestCase):
    def test_dracut_initramfs_listing_is_checked(self):
        source = INSTALLER.read_text()
        self.assertIn('lsinitrd "/boot/initrd.img-$release"', source)
        self.assertNotIn("lsinitramfs", source)
        self.assertIn("grep -Eq '(^|[[:space:]/])etc/crypttab$'", source)

    def test_cma_dropin_is_verified_and_created_before_grub(self):
        source = INSTALLER.read_text()
        self.assertIn("grub_cma=$grub_defaults/99-psycachy-cma.cfg", source)
        self.assertIn('cma=128M', source)
        self.assertIn('[[ -f $grub_cma && ! -L $grub_cma ]]', source)
        self.assertIn('cmp -s <(printf \'%s\\n\' "$grub_cma_line") "$grub_cma"', source)
        self.assertLess(source.index("99-psycachy-cma.cfg"),
                        source.index('curtin in-target --target="$target" -- update-grub'))


if __name__ == "__main__":
    unittest.main()
