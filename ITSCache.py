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

import datetime
import os
import ITSHelpers
import time

global_cache = {}
global_cache_timekey = ""


class ITRMemCache:

    @staticmethod
    def check_in_cache(key):
        global global_cache, global_cache_timekey
        now = datetime.datetime.now()
        if global_cache_timekey != now.strftime("%H:00") or global_cache_timekey == "":
            # clear the cache every hour completely
            global_cache = {}
            global_cache_timekey = now.strftime("%H:00")

            return None
        else:
            timeout = global_cache.get('timeout.' + key)
            if timeout is not None:
                if timeout < now:
                    return None
            return global_cache.get(key)

    @staticmethod
    def add_to_cache(key, value):
        global global_cache

        global_cache[key] = value
        global_cache['timeout.' + key] = datetime.datetime.now() + datetime.timedelta(
            minutes=1)  # 1 min default timeout

    @staticmethod
    def add_to_cache_with_timeout(key, timeout, value):
        global global_cache

        timeoutcalc = datetime.datetime.now() + datetime.timedelta(minutes=timeout)
        global_cache[key] = value
        global_cache['timeout.' + key] = timeoutcalc

    @staticmethod
    def reset_cache():
        global global_cache
        global_cache = {}


class ITRFileCache:

    @staticmethod
    def check_in_cache(basefolder, companyid, cachefolder, key):
        basepathname = os.path.dirname(os.path.join(os.sep, basefolder, 'cache'))
        pathname = os.path.join(os.sep, basefolder, 'cache', ITSHelpers.string_split_to_filepath(companyid), cachefolder)
        filename = os.path.join(os.sep, pathname, key)
        filename_time = os.path.join(os.sep, pathname, key + '.time')
        if os.path.isfile(filename):
            if os.path.isfile(filename_time):
                keytime = int(open(filename_time, "r").read())
                currenttime = time.time()
                if currenttime > keytime:
                    ITRFileCache.remove_key_from_cache(basefolder, companyid, cachefolder, key)
                    return False, ""
                else:
                    return True, open(filename, "r").read()
            else:
                return True, open(filename, "r").read()
        return False, ""

    @staticmethod
    def add_to_cache(basefolder, companyid, cachefolder, key, value):
        basepathname = os.path.dirname(os.path.join(os.sep, basefolder, 'cache'))
        pathname = os.path.join(os.sep, basefolder, 'cache', ITSHelpers.string_split_to_filepath(companyid), cachefolder)
        filename = os.path.join(os.sep, pathname, key)

        if not os.path.exists(pathname):
            os.makedirs(pathname)

        keyfile = open(filename, "w")
        keyfile.write(value)
        keyfile.close()

        return pathname, filename

    @staticmethod
    def add_to_cache_with_timeout(basefolder, companyid, cachefolder, key, timeout, value):
        # timeout in seconds, after the specified amount of seconds the cache entry will be invalid
        pathname, filename = ITRFileCache.add_to_cache(basefolder, companyid, cachefolder, key, value)

        filename_time = os.path.join(os.sep, pathname, key + '.time')
        timefile = open(filename_time, "w")
        timefile.write(str(time.time() + timeout))
        timefile.close()

        return pathname, filename

    @staticmethod
    def remove_folder_from_cache(basefolder, companyid, cachefolder):
        basepathname = os.path.join(os.sep, basefolder, 'cache')
        pathname = os.path.join(os.sep, basefolder, 'cache', ITSHelpers.string_split_to_filepath(companyid), cachefolder)
        ITSHelpers.remove_folder(pathname, basepathname)

    @staticmethod
    def remove_key_from_cache(basefolder, companyid, cachefolder, key):
        basepathname = os.path.dirname(os.path.join(os.sep, basefolder, 'cache'))
        pathname = os.path.join(os.sep, basefolder, 'cache', ITSHelpers.string_split_to_filepath(companyid), cachefolder)
        filename = os.path.join(os.sep, pathname, key)
        filename_time = os.path.join(os.sep, pathname, key + '.time')

        try:
            os.remove(filename)
            os.remove(filename_time)
        except:
            pass

    @staticmethod
    def reset_cache(basefolder):
        basepathname = os.path.join(os.sep, basefolder, 'cache')
        ITSHelpers.remove_basefolder(basepathname)