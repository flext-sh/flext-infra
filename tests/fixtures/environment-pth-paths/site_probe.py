"""Observe native .pth handling through Python's public site API.

Reference: CPython v3.13.18 Lib/site.py, makepath and addpackage.
https://github.com/python/cpython/blob/v3.13.18/Lib/site.py
Author: Marlon Costa <marlon.costa@datacosmos.com.br>.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

import site
import sys

site.addsitedir(sys.argv[1])
sys.stdout.write("\n".join(sys.path) + "\n")
