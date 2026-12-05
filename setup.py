# Copyright (C) 2018-2026 Quopt IT Services B.V.
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Quopt-Commercial
#
# This file is part of ITR (ITR-API). It is dual licensed. You may use it
# under the terms of:
#   - the GNU Affero General Public License, version 3, as published by the
#     Free Software Foundation (see the LICENSE file), or
#   - a commercial licence agreement with Quopt IT Services B.V. (see LICENSING.md).
#
# This program is distributed in the hope that it will be useful, but WITHOUT
# ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS
# FOR A PARTICULAR PURPOSE. See the GNU Affero General Public License for details.

from setuptools import setup
from Cython.Build import cythonize

setup(
    ext_modules = cythonize("ITSCache.py")
)
setup (
    ext_modules = cythonize("ITSEncrypt.py")
)
setup (
    ext_modules = cythonize("ITSGit.py")
)
setup (
    ext_modules = cythonize("ITSHelpers.py")
)
setup (    ext_modules = cythonize("ITSJsonify.py")
)
setup (
    ext_modules = cythonize("ITSLogging.py")
)
setup (
    ext_modules = cythonize("ITSMailer.py")
)
setup (
    ext_modules = cythonize("ITSPrefixMiddleware.py")
)
setup (
    ext_modules = cythonize("ITSRestAPIDB.py")
)
setup (
    ext_modules = cythonize("ITSRestAPILogin.py")
)
setup (
    ext_modules = cythonize("ITSRestAPIORM.py")
)
setup (
    ext_modules = cythonize("ITSRestAPIORMExtendedFunctions.py")
)
setup (
    ext_modules = cythonize("ITSRestAPIORMExtensions.py")
)
setup (
    ext_modules = cythonize("ITSRestAPISettings.py")
)
setup (
    ext_modules = cythonize("ITSRestAPITest.py")
)
setup (
    ext_modules = cythonize("ITSTranslate.py")
)
setup (
    ext_modules = cythonize("ITSXMLConversionSupport.py")
)
setup (
    ext_modules = cythonize("application.py")
)
