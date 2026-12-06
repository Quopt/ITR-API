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

# helper module to manage settings
import os, sqlalchemy
import ITSRestAPIDB
import ITSRestAPIORMExtensions
from sqlalchemy.orm import sessionmaker
import json
import ITSHelpers
from ITSCache import ITRMemCache

settings_loaded = False
settings_cache = {}

def get_setting(setting_name, defaultval = ""):
    global settings_loaded
    import application

    if not settings_loaded:
        application.app.config.from_pyfile('application.cfg')
        settings_loaded = True

    try:
        # support setting of ANY parameter as command line parameter override on docker
        if os.environ[setting_name]:
            return os.environ[setting_name]
        else:
            return defaultval
    except:
        try:
            return application.app.config[setting_name]
        except:
            return ""

def write_setting(customer_id, setting_name, setting_value, par_protected):
    with ITSRestAPIDB.session_scope(customer_id) as session:
        param=None
        try:
            param = session.query(ITSRestAPIORMExtensions.SystemParam).filter(
                ITSRestAPIORMExtensions.SystemParam.ParameterName == setting_name).first()
        except sqlalchemy.exc.OperationalError:
            pass
        if param is None:
            param = ITSRestAPIORMExtensions.SystemParam()
            param.ParameterName = setting_name
            param.ParValue = setting_value
            param.ParProtected = par_protected
            session.add(param)
        else:
            param.ParValue = setting_value
    # a cached value of get_setting_for_customer may be outdated now
    ITRMemCache.reset_cache()

def get_setting_for_customer(customer_id, setting_name, check_master_db_too, consultant_id):
    # Settings are read on many calls (for example three limits on every saved screen of a candidate),
    # so the result is kept in the memory cache for 1 minute (ITRMemCache default). Changing a setting
    # through /systemsettings or write_setting resets the cache of this process; another API process
    # (internal or public API) sees the change within a minute.
    # Empty results are not cached: code such as ITSEncrypt reads a setting, finds it empty and then creates
    # it, and must see a value written meanwhile by another process.
    cache_key = 'get_setting_for_customer.' + str(customer_id) + '.' + str(setting_name) + '.' + \
                str(check_master_db_too) + '.' + str(consultant_id)
    cached = ITRMemCache.check_in_cache(cache_key)
    if cached is not None:
        return cached
    value = get_setting_for_customer_from_db(customer_id, setting_name, check_master_db_too, consultant_id)
    if value is not None and str(value) != "":
        ITRMemCache.add_to_cache(cache_key, value)
    return value

def get_setting_for_customer_from_db(customer_id, setting_name, check_master_db_too, consultant_id):
    global settings_cache

    setting_value = get_setting(setting_name)

    if customer_id == "":
        customer_id = "Master"

    with ITSRestAPIDB.session_scope(customer_id) as session:
        with ITSRestAPIDB.session_scope("") as masterSession:
            param = None
            if consultant_id != "" and customer_id != "Master":
                try:
                    # check cache
                    if settings_cache[consultant_id] :
                        plugin_data = settings_cache[consultant_id]
                    else:
                        #retrieve settings and place in cache
                        consultant = session.query(ITSRestAPIORMExtensions.SecurityUser).filter(
                            ITSRestAPIORMExtensions.SecurityUser.ID == consultant_id).first
                        if consultant.PluginData.strip() != "":
                            plugin_data = json.loads(consultant.PluginData)
                            settings_cache[consultant_id] = plugin_data
                        else:
                            settings_cache[consultant_id] = ""
                            #check if setting found and then use that

                    if plugin_data['settings'][setting_name].strip() != "":
                        param = ITSHelpers.Empty()
                        param.ParValue = plugin_data['settings'][setting_name]
                except:
                    pass

            if param is None or param.ParValue == "":
                param = session.query(ITSRestAPIORMExtensions.SystemParam).filter(
                    ITSRestAPIORMExtensions.SystemParam.ParameterName == setting_name).first()

            if param is None or param.ParValue == "":
                if check_master_db_too and customer_id != "Master":
                    param = masterSession.query(ITSRestAPIORMExtensions.SystemParam).filter(
                           ITSRestAPIORMExtensions.SystemParam.ParameterName == setting_name).first()

            if param is None or param.ParValue == "":
                return setting_value
            else:
                return param.ParValue

