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

import os, time
import subprocess
import json
from application import app_log
import ITSRestAPISettings

def clone_or_refresh_repo(instance_path, repo_url, user_name="", password=""):
    # on windows the explicit location of git is REQUIRED (depending on the windows version)
    git_program = ITSRestAPISettings.get_setting('GIT')
    if git_program == "":
      git_program = 'git'
    short_repo_name = repo_url.split('/')[-1]
    basepathname = os.path.join(os.sep, instance_path, 'cache', 'git')
    pathname = os.path.join(os.sep, instance_path, 'cache', 'git', short_repo_name)
    app_log.info('Method clone_or_refresh_repo called %s %s',basepathname , repo_url)
    if user_name != "":
        repo_url.replace( "https://", f"https://{user_name}:{password}")
    if not os.path.exists(basepathname):
        os.makedirs(basepathname)
    if not os.path.exists(pathname):
        try:
            subprocess.Popen([git_program,'clone',repo_url], cwd=basepathname, encoding='utf-8', close_fds=True)
        except Exception as e:
            app_log.error('Clone failed %s', str(e))
    else:
        outputtext = subprocess.Popen([git_program, 'fetch', '--all'], cwd=pathname, encoding='utf-8', close_fds=True)
        outputtext = subprocess.Popen([git_program, 'reset', '--hard', 'origin/master'], cwd=pathname, encoding='utf-8', close_fds=True)
        outputtext = subprocess.Popen([git_program, 'pull', 'origin', 'master'], cwd=pathname, encoding='utf-8', close_fds=True)

def print_outputtext( outputtext):
    for line in outputtext.stdout.split('\n'):
        app_log.warning(outputtext)

def list_repo_files(instance_path, repo_url):
    short_repo_name = repo_url.split('/')[-1]
    pathname = os.path.join(os.sep, instance_path, 'cache', 'git', short_repo_name)

    returnlist = []
    onlyfiles = [f for f in os.listdir(pathname) if os.path.isfile(os.path.join(pathname, f))]
    for f in onlyfiles:
        if f != "LICENSE" and f != "README.md" and f.split('.')[-1] != "itrinfo":
            a = {}
            a['name'] = f
            a['getdate'] = time.ctime(os.path.getmtime(os.path.join(pathname, f)))
            a['explanation'] = ''
            tempfilename = os.path.join(pathname, f + '.itrinfo')
            if os.path.exists(tempfilename):
                a['explanation'] = open(tempfilename,"r").read()

            returnlist.append(a)

    return json.dumps(returnlist)


