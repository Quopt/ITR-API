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

import logging
from logging.handlers import RotatingFileHandler
import sys
import os
import ITSRestAPISettings

# define all properties otherwise we will have cyclic dependencies on imports
log_formatter = logging.Formatter('ITR %(asctime)s %(levelname)s %(funcName)s(%(lineno)d) %(message)s')
app_log = logging.getLogger('root')
log_file = 'instance/log/ITR_API.log'
log_handler_backup_count = 10
filemode = 'a' if os.path.exists(log_file) else 'w'
# create log folder
if not os.path.isdir('instance/log'):
    os.makedirs ('instance/log')

ttylog = logging.StreamHandler(sys.stdout)
its_logging_initialised = False

# always init the logger, not all python versions allow for configuration and then we will lose logging
log_handler = RotatingFileHandler(log_file, mode=filemode, maxBytes=5 * 1024 * 1024,
 backupCount=log_handler_backup_count, encoding=None, delay=0)
log_handler.setFormatter(log_formatter)
log_handler.setLevel(logging.INFO)
ttylog.setLevel(logging.INFO)
ttylog.setFormatter(log_formatter)
app_log.setLevel(logging.INFO)
app_log.addHandler(log_handler)
app_log.addHandler(ttylog)

def init():
    global log_handler_backup_count, ttylog, app_log, its_logging_initialised, filemode, log_file, log_handler

    if not os.path.exists(os.path.dirname(log_file)):
        os.makedirs(os.path.dirname(log_file))

    try:
        log_handler_backup_count = ITSRestAPISettings.get_setting_for_customer("","LOG_HANDLER_BACKUP_COUNT",False,"")
    except:
        log_handler_backup_count = ""

    if log_handler_backup_count == "":
        log_handler_backup_count = 10
        ITSRestAPISettings.write_setting("","LOG_HANDLER_BACKUP_COUNT","10",True)
    else:
        log_handler_backup_count = int(log_handler_backup_count)

    # Replace the file handler created at import time instead of adding a second one for the same file:
    # with two handlers every message was written to ITR_API.log twice, and both rotated the same file.
    # (ttylog is the same object both times, so logging.addHandler already ignored the second add.)
    app_log.removeHandler(log_handler)
    try:
        log_handler.close()
    except:
        pass
    log_handler = RotatingFileHandler(log_file, mode=filemode, maxBytes=5 * 1024 * 1024,
                                     backupCount=log_handler_backup_count, encoding=None, delay=0)
    log_handler.setFormatter(log_formatter)

    # Log level from the server setting LOG_LEVEL (CHG-006): DEBUG, INFO, WARNING or ERROR. Read at
    # start only, so a change needs a server restart, like LOG_HANDLER_BACKUP_COUNT. Empty or unknown
    # means INFO, the level used before this setting existed. Both APIs use this module, so the
    # setting applies to the internal and the public API. With WARNING or ERROR the request lines
    # ("Method called ..., Timing ...") are no longer written, because they are logged at INFO.
    log_level = logging.INFO
    try:
        log_level_setting = ITSRestAPISettings.get_setting_for_customer("", "LOG_LEVEL", False, "")
    except:
        log_level_setting = None
    if log_level_setting == "":
        ITSRestAPISettings.write_setting("", "LOG_LEVEL", "INFO", True)
    elif log_level_setting is not None:
        log_level = {'DEBUG': logging.DEBUG, 'INFO': logging.INFO, 'WARNING': logging.WARNING,
                     'ERROR': logging.ERROR}.get(str(log_level_setting).strip().upper(), logging.INFO)
    log_handler.setLevel(log_level)

    ttylog.setLevel(log_level)
    ttylog.setFormatter(log_formatter)

    app_log.setLevel(log_level)

    app_log.addHandler(log_handler)
    app_log.addHandler(ttylog)

    its_logging_initialised = True

def init_app_log():
    global its_logging_initialised
    if not its_logging_initialised:
        init()


