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

import string
import errno, os, stat, shutil, sys, psutil
from dirsync import sync

def string_split_to_filepath(string_to_split):
    string_to_split = to_filepath(string_to_split)
    new_string = ""
    x = 0
    while x < len(string_to_split):
        new_string = new_string + string_to_split[x:x+2] + os.sep
        x = x + 2
    return new_string

def to_filename(filename):
    valid_chars = "%s%s." % (string.ascii_letters, string.digits)
    filename = ''.join(c for c in filename if c in valid_chars).lower()
    return filename

def to_filepath(filepath):
    valid_chars = "%s%s" % (string.ascii_letters, string.digits)
    filepath = ''.join(c for c in filepath if c in valid_chars).upper()
    return filepath

def elements_in_folder(filepath):
    try:
        list = os.listdir(filepath)
        return len(list)
    except:
        return 0

def remove_folder(filepath, basepathname = ""):
    shutil.rmtree(filepath, ignore_errors=True)
    filepath, tail = os.path.split(filepath)

    if basepathname != "" :
        # remove the folders
        while elements_in_folder(filepath) == 0 and filepath != basepathname:
            # force delete of hidden folders and read only files
            remove_folder_recursively(filepath)
            # remove empty folders
            shutil.rmtree(filepath, ignore_errors=True)
            filepath, tail = os.path.split(filepath)

def remove_basefolder(filepath):
    if filepath != "":
        # force delete of hidden folders and read only files
        remove_folder_recursively(filepath)
        # remove empty folders
        shutil.rmtree(filepath, ignore_errors=True)
            
def remove_folder_recursively(folder):
    for root, subdirs, files in os.walk(folder):
        for d in subdirs:
            for f in os.listdir(os.path.join(root, d)):
                if os.path.isfile(os.path.join(root, d, f)):
                    try:
                        os.chmod(os.path.join(root, d, f), stat.S_IRWXU | stat.S_IRWXG | stat.S_IRWXO)
                        os.remove(os.path.join(root, d, f))
                    except OSError as err:
                        print("OS error: {0}".format(err))
            remove_folder_recursively(os.path.join(root, d))

def copy_folder(filepath_src, filepath_dst):
    for item in os.listdir(filepath_src):
        s = os.path.join(filepath_src, item)
        d = os.path.join(filepath_dst, item)
        if os.path.isdir(s):
            shutil.copytree(s, d)
        else:
            shutil.copy2(s, d)

def copy_folder_excluding_dot_folders(filepath_src, filepath_dst, alternatecopymethod = False):
    from ITSLogging import app_log

    for item in os.listdir(filepath_src):
        s = os.path.join(filepath_src, item)
        d = os.path.join(filepath_dst, item)
        lastfolder = os.path.basename(d)
        if os.path.isdir(s):
            if lastfolder[:1] != "." and lastfolder != "instance":
                try:
                    copy_folder_excluding_dot_folders(s, d)
                except:
                    app_log.info("Check folder failed.")
        else:
            if (not os.path.isfile(d)) or os.path.getmtime(s) != os.path.getmtime(d):
              app_log.info("Copy file from " + s + " to " + d)
              #ensure destination folder is there
              if not os.path.exists(os.path.dirname(d)):
                  os.makedirs(os.path.dirname(d))
              try:
                  if alternatecopymethod:
                   if os.path.isfile(d + ".old"):
                       os.remove(d + ".old")
                   shutil.copyfile(s, d + ".bkp")
                   if os.path.isfile(d):
                       os.rename(d, d + ".old")
                   os.rename(d + ".bkp", d )
                  else:
                   shutil.copy2(s, d)
              except:
                  app_log.info("Copy file from " + s + " to " + d + " failed.")


def list_folder(filepath):
    a = []
    for root, dirs, files in os.walk(filepath):
        for f in files:
            a.append( f )
    return a

class Empty:
    pass

def restart_program():
    """Restarts the current program, with file objects and descriptors
       cleanup
    """

    try:
        p = psutil.Process(os.getpid())
        for handler in p.get_open_files() + p.connections():
            os.close(handler.fd)
    except:
        e = sys.exc_info()[0]

    python = sys.executable
    os.execl(python, python, *sys.argv)

def getIP(request):
    ip_address = ""
    try:
        ip_address = request.environ['HTTP_X_FORWARDED_FOR']
    except:
        try:
            ip_address = request.environ['REMOTE_ADDR']
        except:
            return ""
    return ip_address


def getWWW(request):
    ip_address = ""
    try:
        ip_address = request.environ['HTTP_X_FORWARDED_HOST']
    except:
        try:
            ip_address = request.environ['HTTP_ORIGIN']
        except:
            try:
                ip_address = request.environ['HOST']
            except:
                return ""
    return ip_address


def getWWWForToken(request):
    tempwww = request.host
    tempwww = tempwww.replace(".", "_").replace(":", "_")

    try:
        if tempwww.find("//") > 0:
            tempwww = tempwww.split("//")[1]
    except:
        pass

    return tempwww
