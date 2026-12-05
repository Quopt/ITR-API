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

from cryptography.fernet import Fernet
import ITSRestAPISettings


def encrypt_string(toencrypt):
    key = ITSRestAPISettings.get_setting_for_customer("Master","EncryptionKey", False, "")

    if key == "":
        key = Fernet.generate_key()
        ITSRestAPISettings.write_setting("", "EncryptionKey", key.decode(), True)

    cipher_suite = Fernet(str.encode(key))
    return cipher_suite.encrypt(str.encode(toencrypt)).decode()


def decrypt_string(todecrypt):
    key = ITSRestAPISettings.get_setting_for_customer("Master", "EncryptionKey", False, "")

    if key == "":
        key = Fernet.generate_key()
        ITSRestAPISettings.write_setting("", "EncryptionKey", key.decode(), True)

    cipher_suite = Fernet(str.encode(key))
    return cipher_suite.decrypt(str.encode(todecrypt)).decode()
