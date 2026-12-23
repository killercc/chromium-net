"""Use Chromium Net as GN's root, including when called by Chromium's license tool."""

import os
import sys

gn = "buildtools/linux64/gn"
os.execv(gn, [gn, *sys.argv[1:], "--root-target=//net/tools/net_sdk",
              "--root-pattern=//net/tools/net_sdk:*", "--threads=2"])
