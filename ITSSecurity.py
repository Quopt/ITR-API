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

import os

from ITSRestAPIORM import *
from ITSRestAPIORMExtensions import *

def getline(prevnl, default_htm):
    nextnl = default_htm.find('\n', prevnl + 1)
    if nextnl < 0: return "", nextnl, prevnl, True
    line = default_htm[prevnl + 1:nextnl]
    prevnl = nextnl

    return line, nextnl, prevnl, False

def updateCSP():
    from ITSRestAPISettings import get_setting

    # first get the param
    csp_value = ""
    with ITSRestAPIDB.session_scope("") as master_session:
        param = master_session.query(SystemParam).filter(
            SystemParam.ParameterName == "CONTENT_SECURITY_POLICY").first()
        csp_value = param.ParValue

    # now locate the default.htm file and rewrite the meta tag for content security policy
    webfolder = get_setting("WEBFOLDER")

    # input par check
    if csp_value == "" or webfolder == "" :
        return

    # create new file
    default_htm = ""
    default_htm_new = ""
    with open(os.path.join(webfolder, 'default.htm'), 'r', encoding="utf8") as file:
        default_htm = file.read()
    #find the line in default.htm starting with <meta http-equiv=”Content-Security-Policy” content=” and replace it
    prevnl = -1
    done = False
    while not done:
      line, nextnl, prevnl, done = getline(prevnl, default_htm)

      if line.find('<!-- CONTENT SECURITY POLICY -->') >=0 :
          default_htm_new = default_htm_new + '<!-- CONTENT SECURITY POLICY -->\n'
          default_htm_new = default_htm_new + '<meta http-equiv="Content-Security-Policy" content="' + csp_value + '">\n'
          default_htm_new = default_htm_new + '<!-- CONTENT SECURITY POLICY -->\n'
          line=""
          while not done and line.find('<!-- CONTENT SECURITY POLICY -->') < 0 :
              line, nextnl, prevnl, done = getline(prevnl, default_htm)
      else:
          default_htm_new = default_htm_new + line + "\n"


    #print(f"rewriting to {webfolder} : {csp_value}")
    new_file = open(os.path.join(webfolder, 'default.htm'), "w", encoding="utf8")
    new_file.write(default_htm_new)
    new_file.close()