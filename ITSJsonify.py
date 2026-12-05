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


#!/usr/bin/env python
# -*- coding: utf-8 -*-
from flask import Flask, jsonify
#from flask.json import JSONEncoder
from flask.json.provider import DefaultJSONProvider
import calendar
from datetime import datetime, date

class CustomJSONEncoder(DefaultJSONProvider):
    def __init__(self, app):
        super().__init__(app)

    def default(self, obj):
        if isinstance(obj, datetime):
            return obj.isoformat()
        if isinstance(obj, date):
            return obj.isoformat()
        return super().default(self, obj)

    # def default(self, obj):
    #     try:
    #         if isinstance(obj, datetime):
    #             return obj.isoformat()
    #         if isinstance(obj, date):
    #             return obj.isoformat()
    #         iterable = iter(obj)
    #     except TypeError:
    #         pass
    #     else:
    #         return list(iterable)
    #     return JSONEncoder.default(self, obj)


