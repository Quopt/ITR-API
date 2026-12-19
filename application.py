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
#

import os
import subprocess

os.chdir(os.path.dirname(os.path.realpath(__file__)))
subprocess.run(['pip', 'install', '-r', 'requirements.txt'])

import ITSSecurity


from flask import Flask, jsonify, request, url_for, render_template
import datetime
import json
import time
import hashlib, uuid, urllib
import types
import traceback
import shutil
from flask_cors import CORS
from flask_compress import Compress
from datetime import datetime, timezone, timedelta, date
from sqlalchemy import func as sql_func
from waitress import serve
import time
import threading
import signal
import pyotp
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_limiter.wrappers import Limit, LimitGroup

import ITSRestAPILogin
import ITSMailer
import ITSRestAPIORMExtensions
import ITSRestAPIORM
import ITSRestAPIDB
import ITSRestAPISettings
import ITSJsonify
from ITSRestAPIORMExtendedFunctions import *
from ITSLogging import app_log, log_handler_backup_count, log_file, init_app_log, log_formatter
from ITSPrefixMiddleware import *
import ITSTranslate
import ITSHelpers
from ITSHelpers import getIP, getWWW, getWWWForToken
import ITSGit
import ITSEncrypt
from ITSCache import ITRFileCache, ITRMemCache
from ITSSessionTriggers import sessionTestPostTrigger, sessionPostTrigger
import ITSSecurity

app = Flask(__name__, instance_relative_config=True)
app.wsgi_app = PrefixMiddleware(app.wsgi_app, prefix='/api')
app.json_encoder = ITSJsonify.CustomJSONEncoder

startRequestTimer = {}  # only for debug purposes ! will not work with multiple calls at the same time

# fix for relative path not being picked up on windows 2019 / python 3.8
app_instance_path_global = os.path.join(os.sep, app.root_path, app.instance_path)


def app_instance_path():
    global app_instance_path_global
    return app_instance_path_global


@app.before_request
def before_request_callback():
    global startRequestTimer
    startRequestTimer[request.path] = time.time()

@app.after_request
def set_default_response_headers(response):
    response.headers["frame-ancestors"] = "'self'"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["Referrer-Policy"] = "strict-origin"
    return response

@app.teardown_request
def teardown_request(exception=None):
    global startRequestTimer

    endRequestTimer = time.time()
    company_id = "x"
    user_id = "x"
    browser_id = "x"
    ip_address = "x.x.x.x"
    try:
        ip_address = getIP(request)
    except:
        pass

    try:
        company_id = request.headers['CompanyID']
    except:
        pass

    try:
        user_id = request.headers['SessionID']
    except:
        pass

    try:
        browser_id = request.headers['BrowserID']
    except:
        pass

    try:
        app_log.info('Method called %s, %s, %s, %s, %s, %s, Timing %s', request.path, request.method, company_id, user_id,
                     ip_address, browser_id, str(endRequestTimer - startRequestTimer[request.path]))
        del startRequestTimer[request.path]
    except:
        app_log.info('Method called %s, %s, %s, %s, %s, x, Timing x', request.path, request.method, company_id, user_id, ip_address)

def get_browser_id():
    try:
        try:
            token = request.headers['SessionID']
            company_id, user_id, token_validated, token_session_id = ITSRestAPILogin.get_info_with_session_token(token)
            return token_session_id
        except:
            pass

        remhost = "x"
        try:
            remhost = request.environ['REMOTE_HOST']
        except:
            pass

        return getIP(request) + ":" + request.environ['REMOTE_PORT'] + "-" + remhost
    except:
        #app_log.error("Unknown browser ID found, %s returned", get_remote_address())
        return get_remote_address()

compress = Compress()
CORS_enabled = False
if ITSRestAPISettings.get_setting('ENABLE_CORS') == 'Y':
    print("CORS enabled")
    CORS_enabled = True
    CORS(app, max_age=600)
limiter = Limiter(get_browser_id, app=app, storage_uri="memory://")


# process the API request


# login and account related paths
# /LOGIN - this is a login request. There are no additional parameters allowed. In the header a userid and password key value pair must be present.
# /SENDRESETPASSWORD - send a password reset mail to the user as set in the header.
# /RESETPASSWORD - reset the password
# /CHECKTOKEN - check if the token passed is valid and refresh the validity of the token, this is required every 5 minutes
# /LOGOUT - remove the token as valid token and thus logging out the user

# information related paths (support both get and post, no update or partial updates are supported)
# audittrail
# batteries
# educations
# generatedreports
# groups
# nationalities
# organisations
# persons
# sessiontests
# sessions
# reportdefinitions
# reportdefinitionchapters
# companies
# creditgrants
# creditusages
# datagathering
# rightstemplates
# logins
# tokens
# systemsettings
# screentemplates
# tests
# To do :
# /TestTaking - will expose all information for taking a test by the candidate. Only available path to test taking users
# /Search  -set the SearchField header to search accross the system for the indicated string

# Other supported parameters as host headers are :
# MASTER - this call refers to the master database instead of the customer database. The second parameter will then contain the session id.
#          Effectively the parameters are shifted one position to the left. Set to Y if this is a master database call.
# SessionID - a unique number that identifies the session. This is the only number stored server side, together with the user id and company id.
#             the rest of the information is completely transparent. If someone logs in twice with different users this means that data for example
#             can be copied between customers and so forth. The Session ID is required and must be issued
# UserID - the user name of this user
# CompanyID - the id of the company this user is linked to
# Password - in case of login the password of this user
# IncludeArchived - set to Y to include archived information when requesting data
# IncludeMaster - set to Y to include information from the master database (if supported on that specific path)
# StartPage - pagination support - the first page to return information for
# PageSize - the size (number of records) to return
# Filter - the filter that needs to be applied to the returned records (SQL style so field=value. This will be converted to a sql LIKE search)
# Sort - the sort order (SQL style, so field names seperated by commas and DESC when you need to sort the other way around)
# SearchField - if you want to search but not on a specific field then set this string. It will be applied as generic search term (not on all paths)

def check_master_header(request):
    try:
        # if we dont know the user then no master database access by default
        master_header = "N"
        try:
            master_header = request.headers['MASTER']
        except:
            pass

        include_master_header = "N"
        try:
            include_master_header = request.headers['IncludeMaster']
        except:
            pass

        if master_header == "N" and include_master_header == "Y":
            master_header = "Y"

        token = request.headers['SessionID']
        company_id, user_id, token_validated, token_session_id = ITSRestAPILogin.get_info_with_session_token(token)
        id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, author_report_user, author_test_screen_templates_user, translator_user, office_user, is_password_manager, is_researcher = ITSRestAPILogin.get_id_of_user_with_token_and_company_id(
            user_id, company_id)

        return id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, translator_user, office_user, company_id, is_password_manager, master_header
    except:
        pass


# API implementations
@app.route('/')
@limiter.limit("1/second")
def hello_world():
    return current_app.send_static_file('default.html')


@app.route('/test')
@limiter.limit("1/second")
def route_test():
    return render_template('APITestPage.html')


@app.route('/test401')
@limiter.limit("1/second")
def route_test401():
    return 'Not authorised', 401


@app.route('/copyright')
def route_copyright():
    user_company = ""

    # try to check the request.host against the know administrative ids in the database to determine the company id
    wwwid = request.host.lower()
    return_obj = ITRMemCache.check_in_cache("copyright."+wwwid)
    if return_obj is None:
        with ITSRestAPIDB.session_scope("") as session:
            tempCompany = session.query(ITSRestAPIORMExtensions.SecurityCompany).filter(
                ITSRestAPIORMExtensions.SecurityCompany.AdministrativeID == wwwid).first()
            if tempCompany is not None:
                user_company = str(tempCompany.ID)

        parValue = ""

        try:
            with ITSRestAPIDB.session_scope(user_company, False) as session:
                if request.method == 'GET':
                    param = session.query(ITSRestAPIORMExtensions.SystemParam).filter(
                        ITSRestAPIORMExtensions.SystemParam.ParameterName == "COPYRIGHT").first()
                    parValue = param.ParValue
        except:
            with ITSRestAPIDB.session_scope("") as Msession:
                if request.method == 'GET':
                    param = Msession.query(ITSRestAPIORMExtensions.SystemParam).filter(
                        ITSRestAPIORMExtensions.SystemParam.ParameterName == "COPYRIGHT").first()
                if param is not None:
                    parValue = param.ParValue

        ITRMemCache.add_to_cache_with_timeout("copyright."+wwwid, 10, parValue)
        return parValue, 200
    else:
        return return_obj, 200


@app.route('/companyname')
def route_companyname():
    user_company = ""

    # try to check the request.host against the know administrative ids in the database to determine the company id
    wwwid = request.host.lower()
    return_obj = ITRMemCache.check_in_cache("companyname."+wwwid)
    if return_obj is None:
        with ITSRestAPIDB.session_scope("") as session:
            tempCompany = session.query(ITSRestAPIORMExtensions.SecurityCompany).filter(
                ITSRestAPIORMExtensions.SecurityCompany.AdministrativeID == wwwid).first()
            if tempCompany is not None:
                user_company = str(tempCompany.ID)

        parValue = ""

        try:
            with ITSRestAPIDB.session_scope(user_company, False) as session:
                if request.method == 'GET':
                    param = session.query(ITSRestAPIORMExtensions.SystemParam).filter(
                        ITSRestAPIORMExtensions.SystemParam.ParameterName == "COMPANYNAME").first()
                    parValue = param.ParValue
        except:
            with ITSRestAPIDB.session_scope("") as Msession:
                if request.method == 'GET':
                    param = Msession.query(ITSRestAPIORMExtensions.SystemParam).filter(
                        ITSRestAPIORMExtensions.SystemParam.ParameterName == "COMPANYNAME").first()
                if param is not None:
                    parValue = param.ParValue

        ITRMemCache.add_to_cache_with_timeout("companyname." + wwwid, 10, parValue)
        return parValue, 200
    else:
        return return_obj, 200


@app.route('/companylogo')
def route_companylogo():
    user_company = ""

    # try to check the request.host against the know administrative ids in the database to determine the company id
    wwwid = request.host.lower()
    return_obj = ITRMemCache.check_in_cache("companylogo."+wwwid)
    if return_obj is None:
        with ITSRestAPIDB.session_scope("") as session:
            tempCompany = session.query(ITSRestAPIORMExtensions.SecurityCompany).filter(
                ITSRestAPIORMExtensions.SecurityCompany.AdministrativeID == wwwid).first()
            if tempCompany is not None:
                user_company = str(tempCompany.ID)

        parValue = ""

        try:
            with ITSRestAPIDB.session_scope(user_company, False) as session:
                if request.method == 'GET':
                    param = session.query(ITSRestAPIORMExtensions.SystemParam).filter(
                        ITSRestAPIORMExtensions.SystemParam.ParameterName == "COMPANYLOGO").first()
                    parValue = param.ParValue
        except:
            pass

        ITRMemCache.add_to_cache_with_timeout("companylogo." + wwwid, 10, parValue)
        return parValue, 200
    else:
        return return_obj, 200

@app.route('/activesessions', methods=['GET'])
def active_sessions():
    # get the company id and session id from the header
    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, translator_user, office_user, company_id, is_password_manager, master_header = check_master_header(
        request)

    if company_id == "":
        return "This API is only available to logged in office users", 403

    if office_user:
        amount_of_sessions = 0
        amount_of_testrun_sessions = 0
        server_amount_of_sessions = 0
        server_amount_of_testrun_sessions = 0

        with ITSRestAPIDB.session_scope("") as session:
            amount_of_sessions = session.query(ITSRestAPIORMExtensions.SecurityWebSessionToken).filter(
                ITSRestAPIORMExtensions.SecurityWebSessionToken.CompanyID == company_id).count()
            amount_of_testrun_sessions = session.query(ITSRestAPIORMExtensions.SecurityWebSessionToken).filter(
                ITSRestAPIORMExtensions.SecurityWebSessionToken.CompanyID == company_id).filter(
                ITSRestAPIORMExtensions.SecurityWebSessionToken.IsTestTakingUser).count()

            if master_user:
                server_amount_of_sessions = session.query(ITSRestAPIORMExtensions.SecurityWebSessionToken).count()
                server_amount_of_testrun_sessions = session.query(
                    ITSRestAPIORMExtensions.SecurityWebSessionToken).filter(
                    ITSRestAPIORMExtensions.SecurityWebSessionToken.IsTestTakingUser).count()

        if master_user:
            return "" + str(amount_of_sessions) + "(" + str(amount_of_testrun_sessions) + ")-" + str(
                server_amount_of_sessions) + "(" + str(server_amount_of_testrun_sessions) + ")", 200
        else:
            return "" + str(amount_of_sessions) + "(" + str(amount_of_testrun_sessions) + ")", 200
    else:
        return "This API is only available to logged in office users", 403


@app.route('/login', methods=['GET'])
@limiter.limit("1/second")
def login():
    user_id = ""
    user_password = ""
    poll = ""

    # first check if there is a polling code in the headers
    try:
        poll = request.headers['Poll']
    except:
        pass
    try:
        if poll != "":
            # try to locate the customer and sessions this poll is for
            with ITSRestAPIDB.session_scope("") as session:
                tempSession = session.query(ITSRestAPIORMExtensions.ClientSession).filter(
                    ITSRestAPIORMExtensions.ClientSession.ShortLoginCode == poll).first()
                tempUser = session.query(ITSRestAPIORMExtensions.SecurityUser).filter(
                    ITSRestAPIORMExtensions.SecurityUser.ID == tempSession.PersonID)\
                    .filter(ITSRestAPIORMExtensions.SecurityUser.IsTestTakingUser == True)\
                    .filter(ITSRestAPIORMExtensions.SecurityUser.IsOfficeUser == False).first()

                # CHG-001 P3: only organisations with the right to public sessions (decision 6)
                if not ORMExtendedFunctions.company_allows_public_sessions(tempUser.CompanyID):
                    app_log.warning('Poll login refused, no public sessions for company %s', tempUser.CompanyID)
                    return 'Public sessions are not available for this organisation.', 403

                with ITSRestAPIDB.session_scope(tempUser.CompanyID) as session_customer:
                    tempCustomerUser = session_customer.query(ITSRestAPIORMExtensions.ClientPerson).filter(
                    ITSRestAPIORMExtensions.ClientPerson.ID == tempSession.PersonID).first()

                    user_id = tempUser.Email
                    user_password = ITSEncrypt.decrypt_string(tempCustomerUser.Password)
    except:
        return 'Poll code not found', 401
    # get the user id and password from the header
    if user_id == "":
        user_id = request.headers['UserID']
    if user_password == "":
        user_password = request.headers['Password']
    user_company = ""
    ip_address = getIP(request)  # we need to check for ip in the future
    www = getWWW(request)

    app_log.info('Login started for %s %s %s %s', user_id, ip_address, www, request.host)

    if request.headers.__contains__('CompanyID'):
        user_company = request.headers['CompanyID']
    else:
        # try to check the request.host against the know administrative ids in the database to determine the company id
        wwwid = request.host.lower()
        with ITSRestAPIDB.session_scope("") as session:
            tempCompany = session.query(ITSRestAPIORMExtensions.SecurityCompany).filter(
                ITSRestAPIORMExtensions.SecurityCompany.AdministrativeID == wwwid).first()
            if tempCompany is not None:
                user_company = tempCompany.ID

    # check them against the database and return whether or not OK
    login_result, found_company_id, is_test_taking_user = ITSRestAPILogin.login_user(user_id, user_password,
                                                                                     user_company)

    # login failed
    if login_result == ITSRestAPILogin.LoginUserResult.user_not_found:
        # sleep just a little while on failed login attempts to stop brute force attacks
        # this will block a thread. A better solution would be nicer off course
        # time.sleep(0.1)
        return 'User not found or password not valid', 401

    # the user is there so assign a session token
    if user_company != "":
        token = ITSRestAPILogin.create_session_token(user_id, user_company,
                                                     ITSRestAPILogin.LoginTokenType.regular_session)
    else:
        token = ITSRestAPILogin.create_session_token(user_id, found_company_id,
                                                     ITSRestAPILogin.LoginTokenType.regular_session)

    app_log.info('Token assigned to %s %s %s %s %s', user_id, ip_address, www, request.host, token)

    now = datetime.now() + timedelta(0, 600)
    return_obj = {}
    return_obj['SessionID'] = token
    return_obj['ExpirationDateTime'] = now.isoformat()
    return_obj['CompanyID'] = found_company_id
    return_obj['MFAStatus'] = "NA"  # MFA status can be NA (for not applicable), CODE to request additional login code, and QR for registering the QR code as the common secret

    if login_result == ITSRestAPILogin.LoginUserResult.ok:
        # return a JSON that has Session, SessionID, multiple companies found = not present, ExpirationDateTime date time + 10 minutes (server based)
        return_obj['MultipleCompaniesFound'] = 'N'

        if not is_test_taking_user:
            # check if the company has MFA enabled
            with ITSRestAPIDB.session_scope("") as session:
                tempCompany = session.query(ITSRestAPIORMExtensions.SecurityCompany).filter(
                    ITSRestAPIORMExtensions.SecurityCompany.ID == found_company_id).first()

                if tempCompany.MFAEnabled:
                    # remove the current session token, a new token will be created after entering the MFA token or QR code
                    ITSRestAPILogin.delete_session_token(token)
                    return_obj['SessionID'] = ""
                    # check if the user already has a secret, if not the client must display a scan facility to register the shared secret
                    return_obj['MFAStatus'] = "QR"
                    user_secret_valid, user_secret = ITSRestAPILogin.get_user_secret(user_id, found_company_id, False)
                    if user_secret_valid and user_secret != "":
                        # If the user already has a secret then inform the client that the secret needs to be entered
                        return_obj['MFAStatus'] = "CODE"
                else:
                    pass
    if login_result == ITSRestAPILogin.LoginUserResult.multiple_companies_found:
        # return a JSON that has Session, SessionID, multiple companies found = T, ExpirationDateTime date time + 10 minutes (server based)
        return_obj['MultipleCompaniesFound'] = 'Y'
    return json.dumps(return_obj)


@app.route('/login/qrcode', methods=['GET'])
@limiter.limit("1/second")
def get_qr_code():
    # when the user is logged in a QR code for registering the shared secret can be requested
    user_id = request.headers['UserID']
    user_password = request.headers['Password']
    user_company = request.headers['CompanyID']
    ip_address = getIP(request)  # we need to check for ip in the future
    www = getWWWForToken(request)

    app_log.info('QR code for MFA login requested for %s %s %s %s', user_id, ip_address, www, request.host)

    login_result, found_company_id, is_test_taking_user = ITSRestAPILogin.login_user(user_id, user_password,
                                                                                     user_company)

    if login_result == ITSRestAPILogin.LoginUserResult.ok:
        # now return the QR code
        user_secret_valid, user_secret = ITSRestAPILogin.get_user_secret(user_id, user_company, True)
        if user_secret_valid:
            # turn this into qr code on client
            return 'otpauth://totp/{0}:{1}?secret={2}&issuer={0}'.format(www, user_id, user_secret)
        else:
            return 'User secret cannot be retrieved', 401
    else:
        # this will block a thread. A better solution would be nicer off course
        time.sleep(0.1)
        return 'User not found or password not valid', 401


@app.route('/login/mfacode', methods=['POST'])
@limiter.limit("1/second")
def process_mfa_code():
    # log the user in with the userid, password, mfa code, and company id
    # get the user id and password from the header
    user_id = request.headers['UserID']
    user_password = request.headers['Password']
    user_mfa_code = request.headers['MFACode'].replace(" ", "")
    user_company = request.headers['CompanyID']
    ip_address = getIP(request)  # we need to check for ip in the future
    www = getWWWForToken(request)

    app_log.info('MFA login started for %s %s %s %s', user_id, ip_address, www, request.host)

    login_result, found_company_id, is_test_taking_user = ITSRestAPILogin.login_user(user_id, user_password,
                                                                                     user_company)

    if login_result == ITSRestAPILogin.LoginUserResult.ok and not is_test_taking_user:
        # first check user id and password
        token = ITSRestAPILogin.create_session_token(user_id, found_company_id,
                                                     ITSRestAPILogin.LoginTokenType.regular_session)

        # now check the token
        token_ok = False

        user_secret_valid, user_secret = ITSRestAPILogin.get_user_secret(user_id, user_company, True)
        totp = pyotp.TOTP(user_secret)
        token_ok = totp.verify(user_mfa_code, valid_window=1)

        if token_ok and user_secret != "":
            app_log.info('MFA token assigned to %s %s %s %s %s', user_id, ip_address, www, request.host, token)

            now = datetime.now() + timedelta(0, 600);
            return_obj = {}
            return_obj['SessionID'] = token;
            return_obj['ExpirationDateTime'] = now.isoformat()
            return_obj['CompanyID'] = found_company_id
            return_obj['MFAStatus'] = "OK"
            return json.dumps(return_obj)
        else:
            # this will block a thread. A better solution would be nicer off course
            time.sleep(0.1)
            return 'Token not valid or expired, please try again', 401
    else:
        # this will block a thread. A better solution would be nicer off course
        time.sleep(0.1)
        return 'User not found or password not valid', 401


@app.route('/sendresetpassword', methods=['POST'])
@limiter.limit("1/second")
def send_reset_password():
    # send a mail with the reset password to the known email adress. If there is no known email adress return an error 404
    # otherwise return a 200 and send an email

    # get the user id and password from the header
    user_id = request.headers['Username']
    url_base = request.headers['BaseURL']
    langcode = request.headers['ITRLang']
    app_log.info('Sendresetpassword %s ', user_id)

    # check if we know this user
    if ITSRestAPILogin.check_if_user_account_is_valid(user_id) != ITSRestAPILogin.LoginUserResult.user_not_found:
        # store a temporary email token for a password reset link
        # return_obj = {}
        token = ITSRestAPILogin.create_session_token(user_id, ITSRestAPILogin.last_logged_in_company_id,
                                                     ITSRestAPILogin.LoginTokenType.password_reset)
        # return_obj['SessionID'] = token;
        # now = datetime.datetime.now() + datetime.timedelta(0, 600)
        # return_obj['ExpirationDateTime'] = now.isoformat()

        # and now sent an email to the user
        translatedSubject = ITSTranslate.get_translation_if_needed_from_file(langcode, 'PasswordResetMail.Subject',
                                                                             'Password reset mail', app_instance_path(),
                                                                             True)
        translatedMail = ITSTranslate.get_translation_if_needed_from_file(langcode, 'PasswordResetMail.Body',
                                                                          'You have requested a password reset. This link is valid for 5 minutes. Please copy & paste the following link in your browser window to reset your password : ',
                                                                          app_instance_path(), True)


        ITSMailer.send_mail('Master', translatedSubject,
                            translatedMail + "\r\n" +
                            url_base + "/?Token=" + token + "&Path=PasswordReset", user_id)

        return "An email is sent to the users known email address", 200
    else:
        return "User not found or no known email address linked to this user", 404


@app.route('/resetpassword', methods=['POST'])
@limiter.limit("1/second")
def reset_password():
    # get the user id and password from the header
    user_id = request.headers['Username']
    url_base = request.headers['BaseURL']
    langcode = request.headers['ITRLang']
    new_password = request.headers['Password']
    app_log.info('Resetpassword %s ', user_id)

    # check if we know this user
    if ITSRestAPILogin.check_if_user_account_is_valid(user_id) != ITSRestAPILogin.LoginUserResult.user_not_found:
        # check if the token is valid
        token = request.headers['SessionID']

        if ITSRestAPILogin.check_session_token(token) and len(new_password) > 6:
            ITSRestAPILogin.update_user_password(user_id, new_password)
            return "The password has been reset to the indicated password", 200
        else:
            return "Invalid data or expired token", 404
    else:
        return "User not found or no known email address linked to this user", 404


@app.route('/checktoken', methods=['POST'])
def check_token():
    token = request.headers['SessionID']
    app_log.info('Checktoken %s ', token)

    if ITSRestAPILogin.check_session_token(token):
        return "Token is valid", 200
    else:
        return "Invalid or expired token", 404


@app.route('/logout', methods=['POST'])
def logout():
    token = request.headers['SessionID']
    app_log.info('Logout %s ', token)

    if ITSRestAPILogin.check_session_token(token):
        # detect if this is a testrun user
        id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, translator_user, office_user, company_id, is_password_manager, master_header = check_master_header(
            request)

        if test_taking_user:
            with ITSRestAPIDB.session_scope(company_id) as qry_session:
                # save an audit trail record
                # copy the session id from the last audit trail record of this user
                sess_found = qry_session.query(ITSRestAPIORMExtensions.ClientAuditLog).filter(
                    ITSRestAPIORMExtensions.ClientAuditLog.UserID == id_of_user).order_by(ITSRestAPIORMExtensions.ClientAuditLog.CreateDate.desc()).first()
                temp_session_id = id_of_user
                if sess_found is not None:
                    temp_session_id = sess_found.SessionID

                new_audit_trail = ITSRestAPIORMExtensions.ClientAuditLog()
                new_audit_trail.ID = uuid.uuid4()
                new_audit_trail.ObjectID = id_of_user
                new_audit_trail.SessionID = temp_session_id
                new_audit_trail.CompanyID = company_id
                new_audit_trail.UserID = id_of_user
                new_audit_trail.ObjectType = 1  # 1 = session
                new_audit_trail.OldData = ""
                new_audit_trail.NewData = ""
                new_audit_trail.AuditMessage = "Logout or tab closed"
                new_audit_trail.MessageID = 1000  # 1000 = session logout
                new_audit_trail.CreateDate = datetime.now(timezone.utc)
                qry_session.add(new_audit_trail)

                is_candidate = qry_session.query(ITSRestAPIORMExtensions.ClientPerson).filter(
                    ITSRestAPIORMExtensions.ClientPerson.ID == id_of_user).count() > 0

            # CHG-001 (decision 72): a candidate with nothing left to take loses the login at logout (decision 62)
            if is_candidate:
                ORMExtendedFunctions.remove_unnecessary_user_logins(company_id, id_of_user)

        ITSRestAPILogin.delete_session_token(token)
        return "User has been logged out", 200
    else:
        return "Invalid or expired token", 404


@app.route('/audittrail', methods=['GET'])
def clientauditlog_get():
    return ITSRestAPIORMExtensions.ClientAuditLog().common_paginated_read_request(request,
                                                                                  ITR_minimum_access_levels.regular_office_user)


@app.route('/audittrail/object/<identity>', methods=['GET'])
def clientauditlog_get_for_object(identity):
    additional_where_clause = 'ObjectID = \'' + str(uuid.UUID(str(identity))) + '\''

    return ITSRestAPIORMExtensions.ClientAuditLog().common_paginated_read_request(request,
                                                                                  ITR_minimum_access_levels.regular_office_user,
                                                                                  additional_where_clause)


@app.route('/audittrail/session/<identity>', methods=['GET'])
def clientauditlog_get_for_session(identity):
    additional_where_clause = 'SessionID = \'' + str(uuid.UUID(str(identity))) + '\''

    return ITSRestAPIORMExtensions.ClientAuditLog().common_paginated_read_request(request,
                                                                                  ITR_minimum_access_levels.regular_office_user,
                                                                                  additional_where_clause)

global lastObjectTypeCleanUp
lastObjectTypeCleanUp = ""
@app.route('/audittrail/objecttype/<identity>', methods=['GET'])
def clientauditlog_get_for_objecttype(identity):
    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, translator_user, office_user, company_id, is_password_manager, master_header = check_master_header(
        request)

    global lastObjectTypeCleanUp

    additional_where_clause = 'ObjectType = \'' + str(int(str(identity))) + '\''

    # cleanup old object type logs
    if lastObjectTypeCleanUp != date.today():
        lastObjectTypeCleanUp = date.today()
        with ITSRestAPIDB.session_scope(company_id) as clientsession:
            clientsession.query(ITSRestAPIORMExtensions.ClientAuditLog).filter(
                ITSRestAPIORMExtensions.ClientAuditLog.ObjectType > 1000 ).filter(
                ITSRestAPIORMExtensions.ClientAuditLog.CreateDate <= date.today() - timedelta(days=90)
            ).delete()

    return ITSRestAPIORMExtensions.ClientAuditLog().common_paginated_read_request(request,
                                                                                  ITR_minimum_access_levels.organisation_supervisor,
                                                                                  additional_where_clause)


@app.route('/audittrail/<identity>', methods=['GET', 'POST', 'DELETE'])
def clientauditlog_get_id(identity):
    if request.method == 'GET':
        return ITSRestAPIORMExtensions.ClientAuditLog().return_single_object(request,
                                                                             ITR_minimum_access_levels.regular_office_user,
                                                                             identity)
    elif request.method == 'POST':
        return ITSRestAPIORMExtensions.ClientAuditLog().change_single_object(request,
                                                                             ITR_minimum_access_levels.regular_office_user,
                                                                             identity)
    elif request.method == 'DELETE':
        return ITSRestAPIORMExtensions.ClientAuditLog().delete_single_object(request,
                                                                             ITR_minimum_access_levels.master_user,
                                                                             identity)


@app.route('/batteries', methods=['GET'])
def batteries_get():
    return ITSRestAPIORMExtensions.ClientBatteries().common_paginated_read_request(request,
                                                                                   ITR_minimum_access_levels.regular_office_user)


@app.route('/batteries/<identity>', methods=['GET', 'POST', 'DELETE'])
def batteries_get_id(identity):
    if request.method == 'GET':
        return ITSRestAPIORMExtensions.ClientBatteries().return_single_object(request,
                                                                              ITR_minimum_access_levels.regular_office_user,
                                                                              identity)
    elif request.method == 'POST':
        return ITSRestAPIORMExtensions.ClientBatteries().change_single_object(request,
                                                                              ITR_minimum_access_levels.regular_office_user,
                                                                              identity)
    elif request.method == 'DELETE':
        return ITSRestAPIORMExtensions.ClientBatteries().delete_single_object(request,
                                                                              ITR_minimum_access_levels.regular_office_user,
                                                                              identity)


@app.route('/educations', methods=['GET'])
def educations_get():
    return ITSRestAPIORMExtensions.ClientEducation().common_paginated_read_request(request,
                                                                                   ITR_minimum_access_levels.regular_office_user)


@app.route('/educations/<identity>', methods=['GET', 'POST', 'DELETE'])
def educations_get_id(identity):
    if request.method == 'GET':
        return ITSRestAPIORMExtensions.ClientEducation().return_single_object(request,
                                                                              ITR_minimum_access_levels.regular_office_user,
                                                                              identity)
    elif request.method == 'POST':
        return ITSRestAPIORMExtensions.ClientEducation().change_single_object(request,
                                                                              ITR_minimum_access_levels.regular_office_user,
                                                                              identity)
    elif request.method == 'DELETE':
        return ITSRestAPIORMExtensions.ClientEducation().delete_single_object(request,
                                                                              ITR_minimum_access_levels.regular_office_user,
                                                                              identity)


@app.route('/generatedreports/<sourceid>', methods=['GET', 'DELETE'])
def generatedreports_get(sourceid):
    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, translator_user, office_user, company_id, is_password_manager, master_header = check_master_header(
        request)

    if request.method == 'GET':
        additional_where_clause = 'LinkedObjectID = \'' + str(uuid.UUID(str(sourceid))) + '\''
        return ITSRestAPIORMExtensions.ClientGeneratedReport().common_paginated_read_request(request,
                                                                                             ITR_minimum_access_levels.regular_office_user,
                                                                                             additional_where_clause)
    elif request.method == 'DELETE':
        if office_user:
            # remove linked stored reports
            with ITSRestAPIDB.session_scope(company_id) as clientsession:
                clientsession.query(ITSRestAPIORMExtensions.ClientGeneratedReport).filter(
                    ITSRestAPIORMExtensions.ClientGeneratedReport.LinkedObjectID == sourceid
                ).delete()
        else:
            return "You do not have the rights to remove generated session reports", 403


@app.route('/generatedreports/<sourceid>/<identity>', methods=['GET', 'POST', 'DELETE'])
def generatedreports_get_id(sourceid, identity):
    if request.method == 'GET':
        return ITSRestAPIORMExtensions.ClientGeneratedReport().return_single_object(request,
                                                                                    ITR_minimum_access_levels.regular_office_user,
                                                                                    identity)
    elif request.method == 'POST':
        return ITSRestAPIORMExtensions.ClientGeneratedReport().change_single_object(request,
                                                                                    ITR_minimum_access_levels.regular_office_user,
                                                                                    identity)
    elif request.method == 'DELETE':
        return ITSRestAPIORMExtensions.ClientGeneratedReport().delete_single_object(request,
                                                                                    ITR_minimum_access_levels.regular_office_user,
                                                                                    identity)


@app.route('/groups', methods=['GET'])
def groups_get():
    return ITSRestAPIORMExtensions.ClientGroup().common_paginated_read_request(request,
                                                                               ITR_minimum_access_levels.regular_office_user)


@app.route('/groups/<identity>', methods=['GET', 'POST', 'DELETE'])
def groups_get_id(identity):
    if request.method == 'GET':
        return ITSRestAPIORMExtensions.ClientGroup().return_single_object(request,
                                                                          ITR_minimum_access_levels.regular_office_user,
                                                                          identity)
    elif request.method == 'POST':
        return ITSRestAPIORMExtensions.ClientGroup().change_single_object(request,
                                                                          ITR_minimum_access_levels.regular_office_user,
                                                                          identity)
    elif request.method == 'DELETE':
        return ITSRestAPIORMExtensions.ClientGroup().delete_single_object(request,
                                                                          ITR_minimum_access_levels.regular_office_user,
                                                                          identity)


@app.route('/nationalities', methods=['GET'])
def nationalities_get():
    return ITSRestAPIORMExtensions.ClientNationality().common_paginated_read_request(request,
                                                                                     ITR_minimum_access_levels.regular_office_user)


@app.route('/nationalities/<identity>', methods=['GET', 'POST', 'DELETE'])
def nationalities_get_id(identity):
    if request.method == 'GET':
        return ITSRestAPIORMExtensions.ClientNationality().return_single_object(request,
                                                                                ITR_minimum_access_levels.regular_office_user,
                                                                                identity)
    elif request.method == 'POST':
        return ITSRestAPIORMExtensions.ClientNationality().change_single_object(request,
                                                                                ITR_minimum_access_levels.regular_office_user,
                                                                                identity)
    elif request.method == 'DELETE':
        return ITSRestAPIORMExtensions.ClientNationality().delete_single_object(request,
                                                                                ITR_minimum_access_levels.regular_office_user,
                                                                                identity)


@app.route('/organisations', methods=['GET'])
def organisations_get():
    return ITSRestAPIORMExtensions.ClientOrganisation().common_paginated_read_request(request,
                                                                                      ITR_minimum_access_levels.regular_office_user)


@app.route('/organisations/<identity>', methods=['GET', 'POST', 'DELETE'])
def organisations_get_id(identity):
    if request.method == 'GET':
        return ITSRestAPIORMExtensions.ClientOrganisation().return_single_object(request,
                                                                                 ITR_minimum_access_levels.regular_office_user,
                                                                                 identity)
    elif request.method == 'POST':
        return ITSRestAPIORMExtensions.ClientOrganisation().change_single_object(request,
                                                                                 ITR_minimum_access_levels.regular_office_user,
                                                                                 identity)
    elif request.method == 'DELETE':
        return ITSRestAPIORMExtensions.ClientOrganisation().delete_single_object(request,
                                                                                 ITR_minimum_access_levels.regular_office_user,
                                                                                 identity)


@app.route('/persons', methods=['GET'])
def persons_get():
    return ITSRestAPIORMExtensions.ClientPerson().common_paginated_read_request(request,
                                                                                ITR_minimum_access_levels.regular_office_user)

@app.route('/persons/deleteunused', methods=['POST'])
def persons_delete_unused():
    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, translator_user, office_user, company_id, is_password_manager, master_header = check_master_header(
        request)

    if office_user:
        ORMExtendedFunctions.remove_unused_user_logins(company_id)
        return "remove ok", 200
    else:
        return "Users cannot be deleted with your rights", 404

@app.route('/persons/<identity>', methods=['GET', 'POST', 'DELETE'])
def persons_get_id(identity):
    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, translator_user, office_user, company_id, is_password_manager, master_header = check_master_header(
        request)
    if request.method == 'GET':
        # test taking user may read their own data (to do : make sure they can only read their own data!)
        to_return = ITSRestAPIORMExtensions.ClientPerson().return_single_object(request,
                                                                                ITR_minimum_access_levels.test_taking_user,
                                                                                identity)
        if test_taking_user and not office_user:
            try:
                if str(to_return["ID"]) != str(id_of_user):
                    return "Person cannot be accessed as test taking user", 404
            except:
                pass
            return to_return
        else:
            return to_return
    elif request.method == 'POST':
        with ITSRestAPIDB.session_scope(company_id) as session:
            # if the person is in the login table in the master database then delete & recreate the user
            tempPerson = ITSRestAPIORMExtensions.ClientPerson()
            company_id, filter_expression, include_archived, include_master, limit_by_user_id, master_only, page_size, proceed, record_filter, sort_fields, start_page, include_client, is_test_taking_user, user_id = tempPerson.check_and_parse_request_parameters(
                "", tempPerson, request, ITR_minimum_access_levels.test_taking_user)
            request.get_data()
            data = request.data
            data_dict = json.loads(data)
            # save the password of the candidates in the database (NEVER save the password for consultants)
            old_password = data_dict['Password']
            new_password = ""
            fix_password = False
            allowed_fields_to_update = [col.name for col in ITSRestAPIORMExtensions.ClientPerson.__table__.columns]
            if office_user:
                if data_dict['Password'] == "":
                    #no password is given but this might be an archived user with an old password in the user. Check that
                    tempPerson = session.query(ITSRestAPIORMExtensions.ClientPerson).filter(
                        ITSRestAPIORMExtensions.ClientPerson.ID == identity).first()
                    if tempPerson is not None:
                        data_dict['Password'] = ITSEncrypt.decrypt_string(tempPerson.Password)
                new_password = ITSRestAPILogin.create_or_update_testrun_user(data_dict['ID'], company_id,
                                                                             data_dict['EMail'], data_dict['Password'],
                                                                             data_dict['Active'], False)
                fix_password = (old_password != new_password and new_password != "") or old_password != ""
            allowed_fields_to_update.remove("Password")
            allowed_fields_to_update = ",".join(allowed_fields_to_update)
            if test_taking_user and not office_user:
                # check if the offered session is for this person
                request.get_data()
                data = request.data
                data_dict = json.loads(data)
                if str(data_dict["ID"]) != str(id_of_user):
                    return "Person cannot be updated as test taking user", 404
                allowed_fields_to_update = 'DateOfLastTest'

            to_return = ITSRestAPIORMExtensions.ClientPerson().change_single_object(request,
                                                                                    ITR_minimum_access_levels.test_taking_user,
                                                                                    identity, allowed_fields_to_update)
            if fix_password:
                tempPerson = session.query(ITSRestAPIORMExtensions.ClientPerson).filter(
                    ITSRestAPIORMExtensions.ClientPerson.ID == identity).first()
                tempPerson.Password = ITSEncrypt.encrypt_string(new_password)
                session.add(tempPerson)

            return to_return
    elif request.method == 'DELETE':
        # if the person is in the login table in the master database then delete the user and the related sessions
        if office_user:
            ITSRestAPILogin.delete_login(identity)
            with ITSRestAPIDB.session_scope(company_id) as session:
                session.query(ITSRestAPIORMExtensions.ClientSessionTest).filter(
                    ITSRestAPIORMExtensions.ClientSessionTest.PersID == identity).delete()
                session.query(ITSRestAPIORMExtensions.ClientSession).filter(
                    ITSRestAPIORMExtensions.ClientSession.PersonID == identity).delete()

                return ITSRestAPIORMExtensions.ClientPerson().delete_single_object(request,
                                                                                   ITR_minimum_access_levels.regular_office_user,
                                                                                   identity)


@app.route('/persons/<identity>/password', methods=['GET'])
def persons_get_id_password(identity):
    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, translator_user, office_user, company_id, is_password_manager, master_header = check_master_header(
        request)

    if is_password_manager:
        with ITSRestAPIDB.session_scope(company_id) as qry_session:
            # save to the local master database
            user_found = qry_session.query(ITSRestAPIORMExtensions.ClientPerson).filter(
                ITSRestAPIORMExtensions.ClientPerson.ID == identity).first()
            return '{"Password":"' + ITSEncrypt.decrypt_string(user_found.Password) + '"}'
    else:
        return "You do not have the right to view a candidate password", 403


@app.route('/sessiontests', methods=['GET'])
def sessiontests_get():
    return ITSRestAPIORMExtensions.ClientSessionTest().common_paginated_read_request(request,
                                                                                     ITR_minimum_access_levels.regular_office_user)


@app.route('/sessiontestsview', methods=['GET'])
def sessiontestsview_get():
    a = ITSRestAPIORMExtensions.ViewClientSessionTestsWithPerson().common_paginated_read_request(request,
                                                                                                 ITR_minimum_access_levels.regular_office_user)
    return a


@app.route('/sessionsview', methods=['GET'])
def sessionsview_get():
    a = ITSRestAPIORMExtensions.ViewClientSessionsWithPerson().common_paginated_read_request(request,
                                                                                             ITR_minimum_access_levels.regular_office_user)
    return a


@app.route('/groupsessionsview', methods=['GET'])
def groupsessionsview_get():
    a = ITSRestAPIORMExtensions.ViewClientGroupSessions().common_paginated_read_request(request,
                                                                                        ITR_minimum_access_levels.regular_office_user)
    return a


@app.route('/sessiontests/<sessionid>', methods=['GET'])
def sessiontests_get_for_session(sessionid):
    additional_where_clause = "SessionID='" + str(sessionid) + "'"

    if request.method == 'GET':
        return ITSRestAPIORMExtensions.ClientSessionTest().common_paginated_read_request(request,
                                                                                         ITR_minimum_access_levels.regular_office_user,
                                                                                         additional_where_clause)


@app.route('/sessiontests/<sessionid>/<identity>', methods=['GET', 'POST', 'DELETE'])
def sessiontests_get_id(sessionid, identity):
    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, translator_user, office_user, company_id, is_password_manager, master_header = check_master_header(
        request)

    try:
        langcode = request.headers['ITRLang']
    except:
        langcode = "en"

    if request.method == 'GET':
        to_return = ITSRestAPIORMExtensions.ClientSessionTest().return_single_object(request,
                                                                                     ITR_minimum_access_levels.regular_office_user,
                                                                                     identity)

        # before the test is returned to the client check if it is billed (but only when the test is done)
        json_obj = json.loads(to_return.data)

        with ITSRestAPIDB.session_scope("") as mastersession:
            if (json_obj["Status"] >= 20) and (not json_obj["Billed"]):
                # check if the company has credits
                localcompany = mastersession.query(ITSRestAPIORMExtensions.SecurityCompany).filter(
                                ITSRestAPIORMExtensions.SecurityCompany.ID == company_id).first()
                if (localcompany.CurrentCreditLevel < 0) and (not localcompany.AllowNegativeCredits):
                    return "The session test is not invoiced yet. You are out of credits, even for free tests at least zero credit is required.", 403

        try:
            if json_obj["Status"] >= 30:
                if not json_obj["Billed"]:
                    sessionTestPostTrigger(company_id, id_of_user, identity, langcode, app_instance_path())
                    to_return = ITSRestAPIORMExtensions.ClientSessionTest().return_single_object(request,
                                                                                                 ITR_minimum_access_levels.regular_office_user,
                                                                                                 identity)
                    json_obj = json.loads(to_return.data)
                    if not json_obj["Billed"]:
                        return "The session test is not invoiced yet. Are you out of credits?", 403
        except:
            return "The session test is not invoiced yet. Are you out of credits?", 403

        return to_return
    elif request.method == 'POST':
        to_return = ITSRestAPIORMExtensions.ClientSessionTest().change_single_object(request,
                                                                                     ITR_minimum_access_levels.regular_office_user,
                                                                                     identity)
        # now save the test session to the anonymous results, but only when it is done
        sessionTestPostTrigger(company_id, id_of_user, identity, langcode, app_instance_path())

        return to_return
    elif request.method == 'DELETE':
        with ITSRestAPIDB.session_scope(company_id) as qry_session:
            temp_test = ITSRestAPIORMExtensions.ClientSessionTest().return_single_object(request,
                                                                                         ITR_minimum_access_levels.regular_office_user,
                                                                                         identity)
            json_obj = json.loads(temp_test.data)

            # save an audit trail record
            new_audit_trail = ITSRestAPIORMExtensions.ClientAuditLog()
            new_audit_trail.ID = uuid.uuid4()
            new_audit_trail.ObjectID = identity
            new_audit_trail.SessionID = str(json_obj["SessionID"])
            new_audit_trail.CompanyID = company_id
            new_audit_trail.UserID = id_of_user
            new_audit_trail.ObjectType = 2  # 2 = sessiontest
            new_audit_trail.OldData = ""
            new_audit_trail.NewData = '{ "TestID": ' + str(json_obj["TestID"]) + ' }'
            new_audit_trail.AuditMessage = "Session test deleted from session"
            new_audit_trail.MessageID = 4  # 4 = sessiontest delete
            new_audit_trail.CreateDate = datetime.now(timezone.utc)
            qry_session.add(new_audit_trail)

        return ITSRestAPIORMExtensions.ClientSessionTest().delete_single_object(request,
                                                                                ITR_minimum_access_levels.regular_office_user,
                                                                                identity)


@app.route('/sessionteststaking/<sessionid>', methods=['GET'])
# copy of sessiontests point only for test taking users
def sessionteststaking_get(sessionid):
    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, translator_user, office_user, company_id, is_password_manager, master_header = check_master_header(
        request)
    additional_where_clause = 'PersID=\'' + str(id_of_user) + "',SessionID='" + str(sessionid) + "'"
    return ITSRestAPIORMExtensions.ClientSessionTest().common_paginated_read_request(request,
                                                                                     ITR_minimum_access_levels.test_taking_user,
                                                                                     additional_where_clause)


@app.route('/sessionteststaking/<sessionid>/<identity>', methods=['GET', 'POST'])
def sessionteststaking_get_id(sessionid, identity):
    try:
        id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, translator_user, office_user, company_id, is_password_manager, master_header = check_master_header(
          request)
    except:
        return "Session expired", 403

    try:
        langcode = request.headers['ITRLang']
    except:
        langcode = "en"

    if request.method == 'GET':
        to_return = ITSRestAPIORMExtensions.ClientSessionTest().return_single_object(request,
                                                                                     ITR_minimum_access_levels.test_taking_user,
                                                                                     identity)
        try:
            if str(to_return["PersID"]) != str(id_of_user):
                return "Session cannot be accessed as test taking user", 404
        except:
            pass
        return to_return
    elif request.method == 'POST':
        # check if the request is for this person
        request.get_data()
        data = request.data
        data_dict = json.loads(data)
        if str(data_dict["PersID"]) != str(id_of_user):
            return  "Session cannot be updated as test taking user", 404
        results_limit = int( ITSRestAPISettings.get_setting_for_customer("", "MAX_RESULTS_LIMIT", true, ""))
        scores_limit = int( ITSRestAPISettings.get_setting_for_customer("", "MAX_SCORES_LIMIT", true, ""))
        plugin_data_limit = int( ITSRestAPISettings.get_setting_for_customer("", "MAX_PLUGINDATA_LIMIT", true, ""))

        if results_limit > 0 and len(str(data_dict["Results"])) > results_limit:
            app_log.error('Results field limit exceeded')
            return "Results field has exceeded maximum configured limit",429
        if scores_limit > 0 and len(str(data_dict["Scores"])) > scores_limit:
            app_log.error('Scores field limit exceeded')
            return "Scores field has exceeded maximum configured limit",429
        if plugin_data_limit > 0 and len(str(data_dict["PluginData"])) > plugin_data_limit:
            app_log.error('PluginData field limit exceeded')
            return "PluginData field has exceeded maximum configured limit",429

        # check if the session in the database is also for this person
        to_check = ITSRestAPIORMExtensions.ClientSessionTest().return_single_object(request,
                                                                                    ITR_minimum_access_levels.test_taking_user,
                                                                                    identity)
        jsonObj = json.loads(to_check.data)
        if str(jsonObj["PersID"]) != str(id_of_user) or str(jsonObj["SessionID"]) != str(sessionid):
            return  "Session cannot be updated as test taking user", 404

        # CHG-005 (CHG-004 item 28): ordered screen saves. The web client posts the whole session test on
        # every screen change without waiting for the answer, so under load an older post can arrive after a
        # newer one. ClientSessionTest.before_post (ITSRestAPIORMExtensions.py) locks the row and ignores
        # an older post; see there. An ignored post answers 200 "IGNORED" and does not run the trigger
        # (no audit record, no billing). A post without Generation is processed as before.
        request.environ['ITR_ORDERED_SESSIONTEST_SAVE'] = True
        to_return = ITSRestAPIORMExtensions.ClientSessionTest().change_single_object(request,
                                                                                     ITR_minimum_access_levels.test_taking_user,
                                                                                     identity,
                                                                                     'Results,Scores,TestStart,TestEnd,PercentageOfQuestionsAnswered,TotalTestTime,Status,CurrentPage,TotalPages,PluginData,Generation')
        if isinstance(to_return, tuple) and len(to_return) == 2 and to_return[0] == "IGNORED":
            return to_return

        # the saved state is known here, so the trigger does not need to read the record again for an unfinished test
        known_state = None
        if isinstance(to_return, tuple) and len(to_return) == 2 and to_return[1] == 200:
            known_state = {"Status": data_dict.get("Status", jsonObj["Status"]),
                           "CurrentPage": data_dict.get("CurrentPage", jsonObj["CurrentPage"]),
                           "SessionID": jsonObj["SessionID"],
                           "TestID": jsonObj["TestID"]}
        sessionTestPostTrigger(company_id, id_of_user, identity, langcode, app_instance_path(), known_state)

        return to_return


@app.route('/sessions', methods=['GET'])
def sessions_get():
    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, translator_user, office_user, company_id, is_password_manager, master_header = check_master_header(
        request)

    additional_where_clause = ""
    if test_taking_user and not office_user:
        additional_where_clause = 'PersonID=\'' + str(id_of_user) + '\''
    return ITSRestAPIORMExtensions.ClientSession().common_paginated_read_request(request,
                                                                                 ITR_minimum_access_levels.test_taking_user,
                                                                                 additional_where_clause)


@app.route('/sessions/<identity>/groupmembers', methods=['GET'])
def sessions_groupmembers(identity):
    additional_where_clause = 'parentsessionid=\'' + str(identity) + '\''
    return ITSRestAPIORMExtensions.ViewClientGroupSessionCandidates().common_paginated_read_request(request,
                                                                                                    ITR_minimum_access_levels.regular_office_user,
                                                                                                    additional_where_clause)

@app.route('/sessions/<identity>/<testid>/results', methods=['GET'])
def sessions_groupresults(identity, testid):
    # GroupSessionID on the session and TestID= on the session test
    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, translator_user, office_user, company_id, is_password_manager, master_header = check_master_header(
        request)
    if request.method == 'GET':
        # get all the sessions and tests
        with ITSRestAPIDB.session_scope(company_id) as clientsession:
            # loop through all sessions and locate the test
            clientsessions = clientsession.query(ITSRestAPIORMExtensions.ClientSessionTest).filter(
                ITSRestAPIORMExtensions.ClientSessionTest.TestID == testid).join(
                ITSRestAPIORMExtensions.ClientSession, ITSRestAPIORMExtensions.ClientSessionTest.SessionID == ITSRestAPIORMExtensions.ClientSession.ID).filter(
                ITSRestAPIORMExtensions.ClientSession.GroupSessionID == identity).filter(
                ITSRestAPIORMExtensions.ClientSession.SessionType == 1).all()

            init_json = '{ "tests" : ['
            temp_json = init_json
            for elem in clientsessions:
                if temp_json != init_json:
                    temp_json += ","
                temp_json += json.dumps(elem.object_to_dict())
            temp_json += "]}"

            return temp_json, 200

    return "No access allowed", 403

@app.route('/sessions/<identity>/deletealltests', methods=['DELETE'])
def sessions_delete_tests(identity):
    # delete all tests from this session that have not been started yet
    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, translator_user, office_user, company_id, is_password_manager, master_header = check_master_header(
        request)
    if request.method == 'DELETE':
        if office_user:
            with ITSRestAPIDB.session_scope(company_id) as qry_session:
                qry_session.query(ITSRestAPIORMExtensions.ClientSessionTest).filter(
                    ITSRestAPIORMExtensions.ClientSessionTest.SessionID == identity).filter(
                    ITSRestAPIORMExtensions.ClientSessionTest.Status == 10).delete()

                # save an audit trail record
                new_audit_trail = ITSRestAPIORMExtensions.ClientAuditLog()
                new_audit_trail.ID = uuid.uuid4()
                new_audit_trail.ObjectID = identity
                new_audit_trail.SessionID = identity
                new_audit_trail.CompanyID = company_id
                new_audit_trail.UserID = id_of_user
                new_audit_trail.ObjectType = 2  # 2 = sessiontest
                new_audit_trail.OldData = ""
                new_audit_trail.NewData = ""
                new_audit_trail.AuditMessage = "Session update : all ready tests will be redefined"
                new_audit_trail.MessageID = 5  # 4 = sessiontest list refresh
                new_audit_trail.CreateDate = datetime.now(timezone.utc)
                qry_session.add(new_audit_trail)

            return "OK", 200
        else:
            return "you do not have the rights to delete tests from the session", 403

@app.route('/sessions/group/<identity>', methods=['DELETE'])
def group_session_delete(identity):
    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, translator_user, office_user, company_id, is_password_manager, master_header = check_master_header(
        request)

    if office_user:
        # delete this by using queries. This might be a HUGE amount of data.
        id = uuid.UUID(str(identity))
        connection = ITSRestAPIDB.get_db_engine_connection_client(company_id)
        try:
            # TO DO check and delete all users
            # select distinct "PersonID" FROM "ClientSessions"
            #            where "GroupSessionID" = '3da74613-0113-41a0-d580-c2912be76368' or "ID" = '3da74613-0113-41a0-d580-c2912be76368'
            # .filter((AddressBook.lastname == 'bulger') | (AddressBook.firstname == 'whitey'))
            users_to_check = []
            with ITSRestAPIDB.session_scope(company_id) as clientsession:
                session_list = clientsession.query(ITSRestAPIORMExtensions.ClientSession).filter(
                    (ITSRestAPIORMExtensions.ClientSession.ID == id) |
                    (ITSRestAPIORMExtensions.ClientSession.GroupSessionID == id)).all()
                for client_session in session_list:
                    users_to_check.append(client_session.PersonID)

            with connection.engine.begin() as conn:
                tempStr = """delete from "ClientAuditLog" where
                            "SessionID" in (
                             SELECT "ID" FROM "ClientSessions"
                            where "GroupSessionID" = '{id}' or "ID" = '{id}' ) """.format(id=id)
                app_log.info('Bulk query %s ', tempStr)
                conn.exec_driver_sql(tempStr)
                #connection.execution_options(isolation_level="AUTOCOMMIT").execute(tempStr)

                tempStr = """delete from "ClientSessionTests" where
                            "SessionID" in (
                             SELECT "ID" FROM "ClientSessions"
                            where "GroupSessionID" = '{id}' or "ID" = '{id}' ) """.format(id=id)
                app_log.info('Bulk query %s ', tempStr)
                conn.exec_driver_sql(tempStr)
                #connection.execution_options(isolation_level="AUTOCOMMIT").execute(tempStr)

                tempStr = """delete from "ClientGeneratedReports" where
                            "LinkedObjectID" in (
                             SELECT "ID" FROM "ClientSessions"
                            where "GroupSessionID" = '{id}' or "ID" = '{id}' ) """.format(id=id)
                app_log.info('Bulk query %s ', tempStr)
                conn.exec_driver_sql(tempStr)
                #connection.execution_options(isolation_level="AUTOCOMMIT").execute(tempStr)

                tempStr = """DELETE FROM "ClientSessions"
                            where "GroupSessionID" = '{id}' or "ID" = '{id}' """.format(id=id)
                app_log.info('Bulk query %s ', tempStr)
                conn.exec_driver_sql(tempStr)
                #connection.execution_options(isolation_level="AUTOCOMMIT").execute(tempStr)

            for checkuser in users_to_check:
                ORMExtendedFunctions.remove_unnecessary_user_logins(company_id, checkuser, session_deleted=True)
        finally:
            connection.close()

        connection = ITSRestAPIDB.get_db_engine_connection_master()
        try:
            tempStr = """DELETE FROM "ClientSessions"
                        where "GroupSessionID" = '{id}' or "ID" = '{id}' """.format(id=id)
            app_log.info('Bulk query %s ', tempStr)
            with connection.engine.begin() as conn:
                conn.exec_driver_sql(tempStr)
            #connection.execution_options(isolation_level="AUTOCOMMIT").execute(tempStr)
        finally:
            pass  # shared cached engine: no dispose() (CHG-004 item 16)

        return "ok"
    else:
        return "Session cannot be deleted as test taking user"

@app.route('/sessions/group/<identity>/archive', methods=['POST'])
def archive_sessions_group_on(identity):
    if archive_group_status_toggle(request, identity, False):
        return 'OK'
    else:
        return "Archive status cannot be changed with your permissions"

@app.route('/sessions/group/<identity>/unarchive', methods=['POST'])
def archive_sessions_group_offch(identity):
    if archive_group_status_toggle(request, identity, True):
        return 'OK'
    else:
        return "Archive status cannot be changed with your permissions"


def archive_group_status_toggle(request, session_id, archive_status):
    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, translator_user, office_user, company_id, is_password_manager, master_header = check_master_header(
        request)

    if office_user:
        # delete this by using queries. This might be a HUGE amount of data.
        id = uuid.UUID(str(session_id))
        connection = ITSRestAPIDB.get_db_engine_connection_client(company_id)
        try:
            users_to_check = []
            with ITSRestAPIDB.session_scope(company_id) as clientsession:
                session_list = clientsession.query(ITSRestAPIORMExtensions.ClientSession).filter(
                    (ITSRestAPIORMExtensions.ClientSession.ID == id) |
                    (ITSRestAPIORMExtensions.ClientSession.GroupSessionID == id)).all()
                for client_session in session_list:
                    users_to_check.append(client_session.PersonID)

            tempStr = """UPDATE "ClientSessions"
                        set "Active" = {activeflag}
                        where "GroupSessionID" = '{id}' or "ID" = '{id}' """.format(id=id, activeflag=archive_status)
            app_log.info('Bulk query %s ', tempStr)
            with connection.engine.begin() as conn:
                conn.exec_driver_sql(tempStr)
            #connection.execution_options(isolation_level="AUTOCOMMIT").execute(tempStr)

            for thisuser in users_to_check:
                if archive_status:
                    ORMExtendedFunctions.reactivate_archived_user_logins(company_id, thisuser)
                else:
                    ORMExtendedFunctions.remove_unnecessary_user_logins(company_id, thisuser)
        finally:
            pass  # shared cached engine: no dispose() (CHG-004 item 16)
        return True
    else:
        return False

@app.route('/sessions/<identity>', methods=['GET', 'POST', 'DELETE'])
def sessions_get_id(identity):
    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, translator_user, office_user, company_id, is_password_manager, master_header = check_master_header(
        request)
    try:
        langcode = request.headers['ITRLang']
    except:
        langcode = "en"

    if request.method == 'GET':
        # test taking user may read their own data (to do : make sure they can only read their own data!)
        to_return = ITSRestAPIORMExtensions.ClientSession().return_single_object(request,
                                                                                 ITR_minimum_access_levels.test_taking_user,
                                                                                 identity)
        if test_taking_user and not office_user:
            temp_return = json.loads(to_return.data)
            try:
                if str(temp_return["PersonID"]) != str(id_of_user):
                    return "Session cannot be accessed as test taking user", 404
            except:
                pass

            # now check if this is a public session. If so then clone the public session and return the new one
            if str(temp_return["SessionType"]) == "200" or str(temp_return["SessionType"]) == "1200" :
                token = request.headers['SessionID']
                company_id, user_id, token_validated, token_session_id = ITSRestAPILogin.get_info_with_session_token(
                    token)
                # CHG-001 P4: no new session from a public session without the right
                if not ORMExtendedFunctions.company_allows_public_sessions(company_id):
                    app_log.warning('Public session start refused, no public sessions for company %s session %s', company_id, identity)
                    return 'Public sessions are not available for this organisation.', 403
                new_session_id = token_session_id
                ORMExtendedFunctions.clone_session(company_id, identity, new_session_id, 1, " " + datetime.now().strftime("%d-%b-%Y %H:%M"))

                return ITSRestAPIORMExtensions.ClientSession().return_single_object(request,
                                                                                 ITR_minimum_access_levels.test_taking_user,
                                                                                 new_session_id)
            else:
                return to_return
        else:
            return to_return
    elif request.method == 'POST':
        # test taking user may also post results (to do : make sure they can only post their own data!)
        allowed_fields_to_update = ''

        request.get_data()
        data = request.data
        data_dict = json.loads(data)

        if test_taking_user and not office_user:
            # check if the offered session is for this person
            if str(data_dict["PersonID"]) != str(id_of_user):
                return "Session cannot be updated as test taking user", 404

            plugin_data_limit = int(ITSRestAPISettings.get_setting_for_customer("", "MAX_PLUGINDATA_LIMIT", true, ""))

            if plugin_data_limit > 0 and len(str(data_dict["PluginData"])) > plugin_data_limit:
                app_log.error('PluginData field limit exceeded')
                return "PluginData field has exceeded maximum configured limit", 429

            # check if the session in the database is also for this person
            to_return = ITSRestAPIORMExtensions.ClientSession().return_single_object(request,
                                                                                     ITR_minimum_access_levels.test_taking_user,
                                                                                     identity)

            try:
                if to_return["PersonID"] != id_of_user or to_return["ID"] != data_dict["ID"]:
                    return "Session cannot be updated as test taking user", 404
            except:
                pass

            allowed_fields_to_update = 'Status,SessionState,StartedAt,EndedAt,PluginData'

        if office_user:
            # CHG-001 (decision 61, §4.3c): a new session or a new group is refused when the organisation has reached
            # MaxOpenSessions. Members of a group, public sessions and existing sessions are never refused.
            new_session_type = str(data_dict.get("SessionType", ""))
            counted_or_group = new_session_type in [str(x) for x in ORMExtendedFunctions.open_session_counted_types] + ["100", "1000"]
            group_member = str(data_dict.get("GroupSessionID", "") or "").strip("{}") not in ("", "00000000-0000-0000-0000-000000000000")
            if counted_or_group and not group_member:
                with ITSRestAPIDB.session_scope(company_id) as check_session:
                    existing_session = check_session.query(ITSRestAPIORMExtensions.ClientSession).filter(
                        ITSRestAPIORMExtensions.ClientSession.ID == identity).count()
                if existing_session == 0:
                    limit_reached, max_open = ORMExtendedFunctions.open_sessions_limit_reached(company_id)
                    if limit_reached:
                        app_log.warning('New session refused, %s open sessions reached for company %s', max_open, company_id)
                        return "Maximum number of open sessions reached (" + str(max_open) + "). Finish or archive sessions first.", 429
        if office_user:
            # CHG-001 P1: a new public session only with the right (decision 23)
            if str(data_dict.get("SessionType", "")) in ("200", "1200"):
                with ITSRestAPIDB.session_scope(company_id) as check_session:
                    existing_public = check_session.query(ITSRestAPIORMExtensions.ClientSession).filter(
                        ITSRestAPIORMExtensions.ClientSession.ID == identity).count()
                if existing_public == 0 and not ORMExtendedFunctions.company_allows_public_sessions(company_id):
                    app_log.warning('New public session refused, no public sessions for company %s session %s', company_id, identity)
                    return 'Public sessions are not available for this organisation.', 403
            # check if there is a short login code. If so AND this is a group session type (200 or 1200) then save the session in the master database as well.
            if ( str(data_dict["SessionType"]) == "200" or str(data_dict["SessionType"]) == "1200" ) and (str(data_dict["ShortLoginCode"]) != ""):
                ITSRestAPIORMExtensions.ClientSession().change_single_object(request,
                                                                             ITR_minimum_access_levels.test_taking_user,
                                                                             identity, "", True)

        to_return = ITSRestAPIORMExtensions.ClientSession().change_single_object(request,
                                                                                 ITR_minimum_access_levels.test_taking_user,
                                                                                 identity, allowed_fields_to_update)

        # perform the session post trigger
        sessionPostTrigger(company_id, id_of_user, identity, data_dict, request, langcode, app_instance_path())

        return to_return
    elif request.method == 'DELETE':
        return ORMExtendedFunctions.delete_session(request, company_id, identity)


@app.route('/reportdefinitions', methods=['GET'])
def reportdefinition_get():
    return ITSRestAPIORMExtensions.Report().common_paginated_read_request(request,
                                                                          ITR_minimum_access_levels.regular_office_user)
@app.route('/reportdefinitions/<identity>', methods=['GET', 'POST', 'DELETE'])
def reportdefinition_get_id(identity):
    if request.method == 'GET':
        # test taking users may request all test definitions since they need them for test taking, but will get limited fields back to protect scoring and norming rules
        token = request.headers['SessionID']
        company_id, user_id, token_validated, token_session_id = ITSRestAPILogin.get_info_with_session_token(token)
        id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, author_report_user, author_test_screen_templates_user, translator_user, office_user, is_password_manager, is_researcher = ITSRestAPILogin.get_id_of_user_with_token_and_company_id(
            user_id, company_id)

        # check if the master report is requested
        try:
            include_master = request.headers['IncludeMaster'] == "Y"
        except:
            pass

        # determine cache key name and folder
        cachefilename = "report.json"
        cachefolder = ITSHelpers.to_filename(str(company_id))
        # check if in cache
        is_in_cache, keycontent = ITRFileCache.check_in_cache( app_instance_path(), str(identity), cachefolder, cachefilename)

        if is_in_cache:
            return keycontent, 200
        else:
            to_return = ITSRestAPIORMExtensions.Report().return_single_object(request,
                                                                              ITR_minimum_access_levels.test_taking_user,
                                                                              identity)
            try:
                if to_return[1] == 404:
                    to_return = ITSRestAPIORMExtensions.Report().return_single_object(request,
                                                                                      ITR_minimum_access_levels.test_taking_user,
                                                                                      identity, True)
            except:
                pass

            try:
                if to_return.status == "200 OK":
                    tempdump = json.dumps(to_return.json)
                    ITRFileCache.add_to_cache(app_instance_path(), str(identity), cachefolder, cachefilename, tempdump)
            except:
                pass

            return to_return
    elif request.method == 'POST':
        # clear cache
        ITRFileCache.remove_folder_from_cache(app_instance_path(), str(identity), '')

        return ITSRestAPIORMExtensions.Report().change_single_object(request,
                                                                     ITR_minimum_access_levels.report_author,
                                                                     identity)
    elif request.method == 'DELETE':
        # clear cache
        ITRFileCache.remove_folder_from_cache(app_instance_path(), str(identity), '')

        return ITSRestAPIORMExtensions.Report().delete_single_object(request,
                                                                     ITR_minimum_access_levels.report_author,
                                                                     identity)


@app.route('/reportdefinitions/<identity>/usage/session/<sessionid>', methods=['POST'])
def reportdefinition_register_usage_by_session(identity, sessionid):
    if request.method == 'POST':
        # test taking users may request all test definitions since they need them for test taking, but will get limited fields back to protect scoring and norming rules
        token = request.headers['SessionID']
        company_id, user_id, token_validated, token_session_id = ITSRestAPILogin.get_info_with_session_token(token)
        id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, author_report_user, author_test_screen_templates_user, translator_user, office_user, is_password_manager, is_researcher = ITSRestAPILogin.get_id_of_user_with_token_and_company_id(
            user_id, company_id)

        # register the usage in the master database, or if already present, update the datetime and the open counter
        with ITSRestAPIDB.session_scope("") as mastersession:
            # get the report definition, assume it is in cache
            # determine cache key name and folder
            cachefilename = "report.json"
            cachefolder = ITSHelpers.to_filename(str(company_id))
            # check if in cache
            is_in_cache, keycontent = ITRFileCache.check_in_cache(app_instance_path(), str(identity), cachefolder, cachefilename)

            if not is_in_cache:
                return "report not found in cache, retrieve report definition before making this call", 404

            json_report_obj = json.loads(keycontent)
            test_description = (json_report_obj['Description'] + "_" + json_report_obj['ID'])[:50]

            # already registered?
            temp_invoicelog = mastersession.query(ITSRestAPIORMExtensions.SecurityCreditUsage).filter(
                ITSRestAPIORMExtensions.SecurityCreditUsage.InvoiceCode == test_description).filter(
                ITSRestAPIORMExtensions.SecurityCreditUsage.SessionID == sessionid).first()

            # update the existing entry
            if temp_invoicelog is not None:
                counter = int(temp_invoicelog.SessionName.split('x')[0])+1
                temp_invoicelog.SessionName = str(counter) + "x viewed"
                temp_invoicelog.UsageDateTime = datetime.now(timezone.utc)
            else:
                # create a new entry
                newinvoicelog = ITSRestAPIORMExtensions.SecurityCreditUsage()
                newinvoicelog.ID = uuid.uuid4()
                newinvoicelog.UserID = id_of_user
                newinvoicelog.CompanyID = company_id
                newinvoicelog.InvoiceCode = test_description
                newinvoicelog.OriginalTicks = 0
                newinvoicelog.DiscountedTicks = 0
                newinvoicelog.TotalTicks = 0
                newinvoicelog.UsageDateTime = datetime.now(timezone.utc)
                newinvoicelog.SessionID = sessionid
                newinvoicelog.SessionName = "1x viewed"
                newinvoicelog.UserName = "*ANONIMISED*"
                mastersession.add(newinvoicelog)

        return "Usage registered", 200


@app.route('/companies', methods=['GET'])
def companies_get():
    return ITSRestAPIORMExtensions.SecurityCompany().common_paginated_read_request(request,
                                                                                   ITR_minimum_access_levels.master_user,
                                                                                   "", "",
                                                                                   True)


@app.route('/companies/<identity>', methods=['GET', 'POST', 'DELETE'])
def companies_get_id(identity):
    allowTestTakingUser = false
    token = request.headers['SessionID']

    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, translator_user, office_user, company_id, is_password_manager, master_header = check_master_header(
        request)
    if identity == "currentcompany":
        identity = company_id
        allowTestTakingUser = true

    if request.method == 'GET':
        if allowTestTakingUser:
            return ITSRestAPIORMExtensions.SecurityCompany().return_single_object(request,
                                                                                  ITR_minimum_access_levels.test_taking_user,
                                                                                  identity, True)
        else:
            if identity == company_id and not master_user:
                return ITSRestAPIORMExtensions.SecurityCompany().return_single_object(request,
                                                                                      ITR_minimum_access_levels.regular_office_user,
                                                                                      identity, True)
            if master_user:
                return ITSRestAPIORMExtensions.SecurityCompany().return_single_object(request,
                                                                                      ITR_minimum_access_levels.regular_office_user,
                                                                                      identity, True)
    elif request.method == 'POST' and master_user:
        return ITSRestAPIORMExtensions.SecurityCompany().change_single_object(request,
                                                                              ITR_minimum_access_levels.master_user,
                                                                              identity, "", True)
    elif request.method == 'DELETE' and master_user:
        company_id, user_id, token_validated, token_session_id = ITSRestAPILogin.get_info_with_session_token(token)

        # delete the database
        try:
            ITSRestAPIDB.drop_database(identity)
        except:
            exc_type, exc_value, exc_traceback = sys.exc_info()
            lines = traceback.format_exception(exc_type, exc_value, exc_traceback)
            app_log.info('Database drop failed for %s. Trace %s', company_id, ''.join(' ' + line for line in lines))

        # delete the logins
        ITSRestAPILogin.delete_all_company_users(identity)
        # delete the credit grants
        with ITSRestAPIDB.session_scope("") as session:
            session.query(ITSRestAPIORMExtensions.SecurityCreditGrant).filter(
                ITSRestAPIORMExtensions.SecurityCreditGrant.CompanyID == identity).delete()
        # delete the credit usages
        with ITSRestAPIDB.session_scope("") as session:
            session.query(ITSRestAPIORMExtensions.SecurityCreditUsage).filter(
                ITSRestAPIORMExtensions.SecurityCreditUsage.CompanyID == identity).delete()

        # delete any stored files
        folder_to_delete = os.path.join(os.sep, app_instance_path(), 'media', str(identity))
        shutil.rmtree(folder_to_delete, ignore_errors=True)

        return ITSRestAPIORMExtensions.SecurityCompany().delete_single_object(request,
                                                                              ITR_minimum_access_levels.master_user,
                                                                              identity, True)

    return "You need to be master user to make this call with these parameters", 403


creditgrants_checkdate = ""
@app.route('/creditgrants', methods=['GET'])
def creditgrants_get():
    global creditgrants_checkdate
    token = request.headers['SessionID']
    company_id, user_id, token_validated, token_session_id = ITSRestAPILogin.get_info_with_session_token(token)
    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, author_report_user, author_test_screen_templates_user, translator_user, office_user, is_password_manager, is_researcher = ITSRestAPILogin.get_id_of_user_with_token_and_company_id(
        user_id, company_id)

    if master_user:
        return ITSRestAPIORMExtensions.SecurityCreditGrant().common_paginated_read_request(request,
                                                                                           ITR_minimum_access_levels.master_user,
                                                                                           "", "", True)
    else:
        if creditgrants_checkdate != datetime.now().strftime("%D"):
            creditgrants_checkdate = datetime.now().strftime("%D")

            qryDelete10Years = 'DELETE FROM "SecurityCreditGrants" where DATE_PART(\'year\', "GrantedWhen"::date) < date_part(\'year\', CURRENT_DATE)-10'
            masterengine = ITSRestAPIDB.get_db_engine_connection_master()
            with masterengine.engine.begin() as conn:
                conn.exec_driver_sql(qryDelete10Years)
            #masterengine.execution_options(isolation_level="AUTOCOMMIT").execute(qryDelete10Years)
            clientengine = ITSRestAPIDB.get_db_engine_connection_client(company_id)
            with clientengine.engine.begin() as conn:
                conn.exec_driver_sql(qryDelete10Years)
            #clientengine.execution_options(isolation_level="AUTOCOMMIT").execute(qryDelete10Years)

        additional_where_clause = "CompanyID='" + str(company_id) + "'"
        return ITSRestAPIORMExtensions.SecurityCreditGrant().common_paginated_read_request(request,
                                                                                           ITR_minimum_access_levels.regular_office_user,
                                                                                           additional_where_clause, "",
                                                                                           True)

    return "You need to be master user, or query the grants for your own organisation", 403


@app.route('/creditgrants/<identity>', methods=['GET', 'POST', 'DELETE'])
def creditgrants_get_id(identity):
    if request.method == 'GET':
        return ITSRestAPIORMExtensions.SecurityCreditGrant().return_single_object(request,
                                                                                  ITR_minimum_access_levels.master_user,
                                                                                  identity, True)
    elif request.method == 'POST':
        # increase the companies credit level with the saved credit grant
        token = request.headers['SessionID']
        company_id, user_id, token_validated, token_session_id = ITSRestAPILogin.get_info_with_session_token(token)
        id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, author_report_user, author_test_screen_templates_user, translator_user, office_user, is_password_manager, is_researcher = ITSRestAPILogin.get_id_of_user_with_token_and_company_id(
            user_id, company_id)

        if master_user:
            request.get_data()
            data = request.data
            data_dict = json.loads(data)

            masterengine = ITSRestAPIDB.get_db_engine_connection_master()
            qryToAdd = 'UPDATE "SecurityCompanies" SET "CurrentCreditLevel" = "CurrentCreditLevel" + ' + str(
                data_dict["CreditsGranted"]) + ' where "ID" = \'' + str(data_dict["CompanyID"]) + '\' '
            app_log.info('Adding credits ' + qryToAdd)
            with masterengine.engine.begin() as conn:
                conn.exec_driver_sql(qryToAdd)
            #masterengine.execution_options(isolation_level="AUTOCOMMIT").execute(qryToAdd)

        return ITSRestAPIORMExtensions.SecurityCreditGrant().change_single_object(request,
                                                                                  ITR_minimum_access_levels.master_user,
                                                                                  identity, "", True)
    elif request.method == 'DELETE':
        return ITSRestAPIORMExtensions.SecurityCreditGrant().delete_single_object(request,
                                                                                  ITR_minimum_access_levels.master_user,
                                                                                  identity, True)


creditusages_checkdate = ""
@app.route('/creditusages', methods=['GET'])
def creditusage_get():
    global creditusages_checkdate
    token = request.headers['SessionID']
    company_id, user_id, token_validated, token_session_id = ITSRestAPILogin.get_info_with_session_token(token)

    if creditusages_checkdate != datetime.now().strftime("%D"):
        creditusages_checkdate = datetime.now().strftime("%D")

        qryDelete7Years = 'DELETE FROM "SecurityCreditUsage" where DATE_PART(\'year\', "UsageDateTime"::date) < date_part(\'year\', CURRENT_DATE)-7'
        qryDelete3Years = 'DELETE FROM "SecurityCreditUsage" where DATE_PART(\'year\', "UsageDateTime"::date) < date_part(\'year\', CURRENT_DATE)-2'
        masterengine = ITSRestAPIDB.get_db_engine_connection_master()
        with masterengine.engine.begin() as conn:
            conn.exec_driver_sql(qryDelete7Years)
        #masterengine.execution_options(isolation_level="AUTOCOMMIT").execute(qryDelete7Years)
        clientengine = ITSRestAPIDB.get_db_engine_connection_client(company_id)
        with clientengine.engine.begin() as conn:
            conn.exec_driver_sql(qryDelete3Years)
        #clientengine.execution_options(isolation_level="AUTOCOMMIT").execute(qryDelete3Years)

    return ITSRestAPIORMExtensions.SecurityCreditUsage().common_paginated_read_request(request,
                                                                                       ITR_minimum_access_levels.regular_office_user)


@app.route('/creditusagespermonth', methods=['GET'])
def creditusagespermonth_get():
    token = request.headers['SessionID']
    company_id, user_id, token_validated, token_session_id = ITSRestAPILogin.get_info_with_session_token(token)
    if company_id != "":
     id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, author_report_user, author_test_screen_templates_user, translator_user, office_user, is_password_manager, is_researcher = ITSRestAPILogin.get_id_of_user_with_token_and_company_id(
        user_id, company_id)

    if company_id != "" and office_user:
        qry_session = ITSRestAPIDB.get_db_engine_connection_client(company_id)
        try:
            a = []
            with qry_session.connect() as qry_session:
                a = qry_session.exec_driver_sql(
                    'select date_part( \'year\', "UsageDateTime") as Year, date_part( \'month\', "UsageDateTime") as Month, sum("TotalTicks") as Ticks, sum("DiscountedTicks") as DiscountedTicks ' +
                    'from "SecurityCreditUsage"' +
                    'where "UsageDateTime" >= make_date(CAST(date_part( \'year\', CURRENT_DATE)-2 AS INT), 1, 1)' +
                    'group by date_part( \'year\', "UsageDateTime"), date_part( \'month\', "UsageDateTime") ' +
                    'order by date_part( \'year\', "UsageDateTime") desc, date_part( \'month\', "UsageDateTime") desc ').mappings().fetchall()
            if a == []:
                a.append({'Year': '2000', 'Month': '1', 'Ticks': '0', 'DiscountedTicks': '0'})
        except Exception as e:
            app_log.error('Unexpected and unhandled exception: %s', e, exc_info=True)
        return ITSRestAPIDB.query_array_to_jsonify(a)
    else:
        return "404", "No valid session token"


@app.route('/creditusagespermonthforall/<year>', methods=['GET'])
def creditusagespermonthforall_get(year):
    token = request.headers['SessionID']
    company_id, user_id, token_validated, token_session_id = ITSRestAPILogin.get_info_with_session_token(token)
    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, author_report_user, author_test_screen_templates_user, translator_user, office_user, is_password_manager, is_researcher = ITSRestAPILogin.get_id_of_user_with_token_and_company_id(
        user_id, company_id)

    if company_id != "" and master_user:
        qry_session = ITSRestAPIDB.get_db_engine_connection_master()
        try:
            yearfilter = ''
            if int(year) > 0:
                yearfilter = 'where "UsageDateTime" >= make_date(CAST(' + year + ' AS INT), 1, 1) and "UsageDateTime" <= make_date(CAST(' + year + ' AS INT), 12, 31) '
            query = ''' select date_part( 'year', "UsageDateTime") as Year, date_part( 'month', "UsageDateTime") as Month, sum("TotalTicks") as Ticks, sum("DiscountedTicks") as DiscountedTicks, "InvoiceCode", count(*) as UsedCount, B."CompanyName", B."ID"
                    from "SecurityCreditUsage" A left join "SecurityCompanies" B on A."CompanyID" = B."ID" ''' + yearfilter + '''
                    group by date_part( 'year', "UsageDateTime"), date_part( 'month', "UsageDateTime"), "InvoiceCode", B."CompanyName", B."ID"
                    order by date_part( 'year', "UsageDateTime") desc, date_part( 'month', "UsageDateTime") desc, "InvoiceCode", B."CompanyName" '''

            a = []
            with qry_session.connect() as qry_session:
                a = qry_session.exec_driver_sql(query).mappings().fetchall()
            if a == []:
                a.append({'Year': '2000', 'Month': '1', 'Ticks': '0', 'DiscountedTicks': '0'})
        except Exception as e:
            app_log.error('Unexpected and unhandled exception: %s', e, exc_info=True)
        return ITSRestAPIDB.query_array_to_jsonify(a)
    else:
        return "404", "No valid session token"


@app.route('/creditusages/<identity>', methods=['GET', 'POST', 'DELETE'])
def creditusage_get_id(identity):
    if request.method == 'GET':
        return ITSRestAPIORMExtensions.SecurityCreditUsage().return_single_object(request,
                                                                                  ITR_minimum_access_levels.regular_office_user,
                                                                                  identity)
    elif request.method == 'POST':
        return ITSRestAPIORMExtensions.SecurityCreditUsage().change_single_object(request,
                                                                                  ITR_minimum_access_levels.master_user,
                                                                                  identity)
    elif request.method == 'DELETE':
        return ITSRestAPIORMExtensions.SecurityCreditUsage().delete_single_object(request,
                                                                                  ITR_minimum_access_levels.master_user,
                                                                                  identity)


@app.route('/datagathering', methods=['GET'])
def datagathering_get():
    return ITSRestAPIORMExtensions.SecurityDataGathering().common_paginated_read_request(request,
                                                                                         ITR_minimum_access_levels.data_researcher)


@app.route('/datagathering/<identity>', methods=['GET', 'POST', 'DELETE'])
def datagathering_get_id(identity):
    if request.method == 'GET':
        return ITSRestAPIORMExtensions.SecurityDataGathering().return_single_object(request,
                                                                                    ITR_minimum_access_levels.data_researcher,
                                                                                    identity)
    elif request.method == 'POST':
        return ITSRestAPIORMExtensions.SecurityDataGathering().change_single_object(request,
                                                                                    ITR_minimum_access_levels.data_researcher,
                                                                                    identity)
    elif request.method == 'DELETE':
        return ITSRestAPIORMExtensions.SecurityDataGathering().delete_single_object(request,
                                                                                    ITR_minimum_access_levels.data_researcher,
                                                                                    identity)


@app.route('/rightstemplates', methods=['GET'])
def rightstemplates_get():
    return ITSRestAPIORMExtensions.SecurityTemplate().common_paginated_read_request(request,
                                                                                    ITR_minimum_access_levels.regular_office_user)


@app.route('/rightstemplates/<identity>', methods=['GET', 'POST', 'DELETE'])
def rightstemplates_get_id(identity):
    if request.method == 'GET':
        return ITSRestAPIORMExtensions.SecurityTemplate().return_single_object(request,
                                                                               ITR_minimum_access_levels.regular_office_user,
                                                                               identity)
    elif request.method == 'POST':
        return ITSRestAPIORMExtensions.SecurityTemplate().change_single_object(request,
                                                                               ITR_minimum_access_levels.organisation_supervisor,
                                                                               identity)
    elif request.method == 'DELETE':
        return ITSRestAPIORMExtensions.SecurityTemplate().delete_single_object(request,
                                                                               ITR_minimum_access_levels.organisation_supervisor,
                                                                               identity)


@app.route('/logins', methods=['GET'])
def logins_get():
    token = request.headers['SessionID']
    company_id, user_id, token_validated, token_session_id = ITSRestAPILogin.get_info_with_session_token(token)

    if company_id == "":
        return "This API is only available to logged in office users", 403

    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, author_report_user, author_test_screen_templates_user, translator_user, office_user, is_password_manager, is_researcher = ITSRestAPILogin.get_id_of_user_with_token_and_company_id(
        user_id, company_id)

    additional_where_clause = ""
    if (not master_user) :
        additional_where_clause = "IsMasterUser = false"

    return ITSRestAPIORMExtensions.SecurityUser().common_paginated_read_request(request,
                                                                                ITR_minimum_access_levels.regular_office_user,
                                                                                additional_where_clause)


@app.route('/logins/<identity>', methods=['GET', 'POST', 'DELETE'])
def logins_get_id(identity):
    # get the session id and the user id from the token
    master_db_query = False
    token = request.headers['SessionID']
    company_id, user_id, token_validated, token_session_id = ITSRestAPILogin.get_info_with_session_token(token)
    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, author_report_user, author_test_screen_templates_user, translator_user, office_user, is_password_manager, is_researcher = ITSRestAPILogin.get_id_of_user_with_token_and_company_id(
        user_id, company_id)
    if identity == 'currentuser':
        identity = id_of_user
        # master_db_query = True
    else:
        if not organisation_supervisor_user and not master_user:
            return "You are not allowed to change other users settings", 403

    if request.method == 'GET':
        to_return = ITSRestAPIORMExtensions.SecurityUser().return_single_object(request,
                                                                                ITR_minimum_access_levels.test_taking_user,
                                                                                identity)
        # if not found then try the master database as well, candidates will NOT be created in the local company database
        try:
            if to_return[1] == 404:
                to_return = ITSRestAPIORMExtensions.SecurityUser().return_single_object(request,
                                                                                        ITR_minimum_access_levels.test_taking_user,
                                                                                        identity, True)
        except:
            pass

        return to_return
    elif request.method == 'POST':
        with ITSRestAPIDB.session_scope(company_id) as clientsession:
            # CHG-001: user types. 1 = regular user, 2 = API user, 3 = public session e-mail address.
            # Types 2 and 3 exist only in the customer database (decision 55).
            request.get_data()
            try:
                type_body = json.loads(request.data)
            except:
                return "Invalid request", 400
            existing_user = clientsession.query(ITSRestAPIORMExtensions.SecurityUser).filter(
                ITSRestAPIORMExtensions.SecurityUser.ID == identity).first()
            try:
                if existing_user is not None:
                    user_type = int(existing_user.UserType)
                    if int(type_body.get('UserType', user_type)) != user_type:
                        return "The type of an existing user cannot be changed", 400
                else:
                    user_type = int(type_body.get('UserType', 1))
            except:
                return "Invalid user type", 400
            if user_type not in (1, 2, 3):
                return "Invalid user type", 400
            if user_type in (2, 3):
                with ITSRestAPIDB.session_scope("") as mastersession:
                    type_company = mastersession.query(ITSRestAPIORMExtensions.SecurityCompany).filter(
                        ITSRestAPIORMExtensions.SecurityCompany.ID == company_id).first()
                    allow_external_api = type_company is not None and type_company.AllowExternalAPI
                    allow_public_sessions = type_company is not None and type_company.AllowPublicSessions
                if user_type == 2 and not allow_external_api:
                    return "The external API is not available for this organisation", 403
                if user_type == 3 and not allow_public_sessions:
                    return "Public sessions are not available for this organisation", 403
                # no rights, no password, default password expiration (licence end date stays, decision 68)
                for type_flag in ['IsMasterUser', 'IsTestTakingUser', 'IsOfficeUser', 'IsOrganisationSupervisor',
                                  'IsTestAuthor', 'IsReportAuthor', 'IsTestScreenTemplateAuthor', 'IsPasswordManager',
                                  'IsResearcher', 'IsTranslator', 'MayOrderCredits', 'HasPersonalCreditPool',
                                  'HasTestingOfficeAccess', 'HasEducationalOfficeAccess']:
                    type_body[type_flag] = False
                type_body['Password'] = ""
                type_body.pop('PasswordExpirationDate', None)
            if user_type == 2:
                try:
                    uuid.UUID(str(identity))
                except:
                    return "The ID of an API user must be a GUID", 400
                # the client id is the user id; the e-mail field plays no role for an API user
                type_body['Email'] = str(identity)
            if user_type == 3:
                consultant_with_address = clientsession.query(ITSRestAPIORMExtensions.SecurityUser).filter(
                    ITSRestAPIORMExtensions.SecurityUser.Email == str(type_body.get('Email', ''))).filter(
                    ITSRestAPIORMExtensions.SecurityUser.UserType == 1).filter(
                    ITSRestAPIORMExtensions.SecurityUser.ID != identity).count()
                if consultant_with_address > 0:
                    return "This address already belongs to a consultant", 400
            if user_type == 1:
                new_email = str(type_body.get('Email', ''))
                if new_email != "" and (existing_user is None or existing_user.Email != new_email):
                    # the address becomes a consultant: remove it from the public session e-mail addresses
                    type3_rows = clientsession.query(ITSRestAPIORMExtensions.SecurityUser).filter(
                        ITSRestAPIORMExtensions.SecurityUser.Email == new_email).filter(
                        ITSRestAPIORMExtensions.SecurityUser.UserType == 3).all()
                    for type3_row in type3_rows:
                        new_audit_trail = ITSRestAPIORMExtensions.ClientAuditLog()
                        new_audit_trail.ID = uuid.uuid4()
                        new_audit_trail.ObjectID = type3_row.ID
                        new_audit_trail.CompanyID = company_id
                        new_audit_trail.UserID = id_of_user
                        new_audit_trail.ObjectType = 3  # 3 = user (CHG-001)
                        new_audit_trail.OldData = '{ "Email": ' + json.dumps(new_email) + ', "UserType": 3 }'
                        new_audit_trail.NewData = ""
                        new_audit_trail.AuditMessage = "Public session e-mail address removed, it now belongs to a consultant"
                        new_audit_trail.MessageID = 2  # 2 = public session e-mail address removed
                        new_audit_trail.CreateDate = datetime.now(timezone.utc)
                        clientsession.add(new_audit_trail)
                        clientsession.delete(type3_row)
                    clientsession.flush()
            type_body['UserType'] = user_type
            request.data = json.dumps(type_body)

            # clientsession = sessionmaker(bind=ITSRestAPIDB.get_db_engine_connection_client(company_id))()
            # make sure that a new account cannot be added when the system is already at the maximum amount of consultants
            max_number_of_consultants = ITSRestAPISettings.get_setting_for_customer(company_id,
                                                                                    'MAXNUMBEROFCONSULTANTS', True, "")
            if max_number_of_consultants != "" and user_type == 1:
                max_number_of_consultants = int(max_number_of_consultants)
                if max_number_of_consultants >= 0:
                    consultant_count = clientsession.query(ITSRestAPIORMExtensions.SecurityUser).filter(
                        ITSRestAPIORMExtensions.SecurityUser.UserType == 1).count()
                    if (consultant_count >= max_number_of_consultants):
                        # check if this is a new account, in that case abort
                        consultant_to_add_check = clientsession.query(ITSRestAPIORMExtensions.SecurityUser).filter(
                            ITSRestAPIORMExtensions.SecurityUser.ID == identity).count()
                        if (consultant_to_add_check == 0):
                            return "Maximum number of consultants reached", 404
            # make sure the current user cannot grant more rights than the user itself owns
            consultant = clientsession.query(ITSRestAPIORMExtensions.SecurityUser).filter(
                ITSRestAPIORMExtensions.SecurityUser.ID == id_of_user).first()
            AllowedFieldsToChange = [col.name for col in ITSRestAPIORMExtensions.SecurityUser.__table__.columns]

            if (not master_user) and consultant.IsMasterUser:
                return "You are not allowed to change a master user record", 403

            if not consultant.IsMasterUser and not consultant.IsOrganisationSupervisor:
                AllowedFieldsToChange.remove('IsMasterUser')
                if not consultant.IsTestTakingUser:
                    AllowedFieldsToChange.remove('IsTestTakingUser')
                if not consultant.IsOfficeUser:
                    AllowedFieldsToChange.remove('IsOfficeUser')
                if not consultant.IsOrganisationSupervisor:
                    AllowedFieldsToChange.remove('IsOrganisationSupervisor')
                if not consultant.IsTestAuthor:
                    AllowedFieldsToChange.remove('IsTestAuthor')
                if not consultant.IsReportAuthor:
                    AllowedFieldsToChange.remove('IsReportAuthor')
                if not consultant.IsTestScreenTemplateAuthor:
                    AllowedFieldsToChange.remove('IsTestScreenTemplateAuthor')
                if not consultant.IsPasswordManager:
                    AllowedFieldsToChange.remove('IsPasswordManager')
                if not consultant.IsResearcher:
                    AllowedFieldsToChange.remove('IsResearcher')
                if not consultant.IsTranslator:
                    AllowedFieldsToChange.remove('IsTranslator')
                if not consultant.MayOrderCredits:
                    AllowedFieldsToChange.remove('MayOrderCredits')
                if consultant.MayWorkWithBatteriesOnly:
                    AllowedFieldsToChange.remove('MayWorkWithBatteriesOnly')
                AllowedFieldsToChange.remove('HasTestingOfficeAccess')
                AllowedFieldsToChange.remove('HasEducationalOfficeAccess')
            if consultant.IsOrganisationSupervisor:
                AllowedFieldsToChange.remove('IsMasterUser')

            # CHG-001: the old API key is no longer used; the API secret is only set by /logins/<id>/apisecret
            for not_changeable in ['APIKey', 'ApiSecretHash', 'ApiSecretCreated', 'ApiSecretHash2', 'ApiSecretCreated2']:
                AllowedFieldsToChange.remove(not_changeable)

            # check if the password is present and can be updated
            temp_param = ITSHelpers.Empty()
            temp_param = json.loads(request.data)
            password = temp_param["Password"]
            password = password.strip()
            if len(password) < 10:
                if password == "":
                    AllowedFieldsToChange.remove('Password')
                else:
                    return "The password should be at least 10 characters long", 404

            # save the user to the master database (types 2 and 3 never, decision 55)
            if user_type == 1:
                ITSRestAPIORMExtensions.SecurityUser().change_single_object(request,
                                                                            ITR_minimum_access_levels.regular_office_user,
                                                                            identity, ",".join(AllowedFieldsToChange), True)

                if len(password) >= 10:
                    ITSRestAPILogin.update_user_password(temp_param["Email"], password)

                # an archived user is logged out (CHG-001)
                if temp_param.get("Active", True) is False:
                    ITSRestAPILogin.delete_tokens_of_user(temp_param["Email"], company_id)

            # never save the password in the clients database
            try:
                AllowedFieldsToChange.remove('Password')
            except:
                pass

            # save the user to the clients database
            return ITSRestAPIORMExtensions.SecurityUser().change_single_object(request,
                                                                               ITR_minimum_access_levels.regular_office_user,
                                                                               identity,
                                                                               ",".join(AllowedFieldsToChange))
    elif request.method == 'DELETE':
        delete_user_type = 1
        with ITSRestAPIDB.session_scope(company_id) as clientsession:
            user_to_delete = clientsession.query(ITSRestAPIORMExtensions.SecurityUser).filter(
                ITSRestAPIORMExtensions.SecurityUser.ID == identity).first()
            if user_to_delete is not None:
                delete_user_type = user_to_delete.UserType
        if delete_user_type == 1:
            ITSRestAPIORMExtensions.SecurityUser().delete_single_object(request,
                                                                        ITR_minimum_access_levels.regular_office_user,
                                                                        identity, True)
        return ITSRestAPIORMExtensions.SecurityUser().delete_single_object(request,
                                                                           ITR_minimum_access_levels.regular_office_user,
                                                                           identity)


@app.route('/logins/<identity>/apisecret', methods=['POST'])
@app.route('/logins/<identity>/apisecret/<slot>', methods=['POST', 'DELETE'])
def logins_apisecret(identity, slot="1"):
    # CHG-001: generate (POST) or delete (DELETE) a client secret of an API user (type 2). Shown once, stored hashed,
    # only in the customer database (decision 55). Only organisation supervisors and master users (D4).
    # An API user has two secrets, slot 1 and slot 2, both valid, so a secret can be replaced without downtime
    # (owner 2026-12-13). Without a slot the call is for slot 1.
    token = request.headers['SessionID']
    company_id, user_id, token_validated, token_session_id = ITSRestAPILogin.get_info_with_session_token(token)
    if company_id == "":
        return "This API is only available to logged in office users", 403
    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, author_report_user, author_test_screen_templates_user, translator_user, office_user, is_password_manager, is_researcher = ITSRestAPILogin.get_id_of_user_with_token_and_company_id(
        user_id, company_id)
    if not organisation_supervisor_user and not master_user:
        return "You are not allowed to generate an API secret", 403
    try:
        uuid.UUID(str(identity))
    except:
        return "API user not found", 404
    if str(slot) not in ("1", "2"):
        return "Unknown secret slot, use 1 or 2", 404
    hash_field = "ApiSecretHash" if str(slot) == "1" else "ApiSecretHash2"
    created_field = "ApiSecretCreated" if str(slot) == "1" else "ApiSecretCreated2"
    delete = request.method == "DELETE"
    with ITSRestAPIDB.session_scope(company_id) as clientsession:
        api_user = clientsession.query(ITSRestAPIORMExtensions.SecurityUser).filter(
            ITSRestAPIORMExtensions.SecurityUser.ID == identity).filter(
            ITSRestAPIORMExtensions.SecurityUser.UserType == 2).first()
        if api_user is None:
            return "API user not found", 404
        if delete:
            new_secret = ""
            setattr(api_user, hash_field, "")
            setattr(api_user, created_field, None)
        else:
            new_secret = ITSRestAPILogin.generate_api_secret()
            setattr(api_user, hash_field, ITSRestAPILogin.hash_api_secret(new_secret, api_user.ID))
            setattr(api_user, created_field, datetime.now(timezone.utc).replace(tzinfo=None))
        new_audit_trail = ITSRestAPIORMExtensions.ClientAuditLog()
        new_audit_trail.ID = uuid.uuid4()
        new_audit_trail.ObjectID = api_user.ID
        new_audit_trail.CompanyID = company_id
        new_audit_trail.UserID = id_of_user
        new_audit_trail.ObjectType = 3  # 3 = user (CHG-001)
        new_audit_trail.OldData = ""
        new_audit_trail.NewData = ""
        new_audit_trail.AuditMessage = ("API secret " + str(slot) + " deleted") if delete else ("New API secret " + str(slot) + " generated")
        new_audit_trail.MessageID = 2 if delete else 1  # 1 = API secret generated, 2 = API secret deleted
        new_audit_trail.CreateDate = datetime.now(timezone.utc)
        clientsession.add(new_audit_trail)
        client_id = str(api_user.ID)
    if delete:
        app_log.info('API secret %s deleted for API user %s of company %s', slot, client_id, company_id)
        return jsonify({"ClientID": client_id, "Slot": int(slot)}), 200
    app_log.info('New API secret %s generated for API user %s of company %s', slot, client_id, company_id)
    return jsonify({"ClientID": client_id, "Slot": int(slot), "ClientSecret": new_secret}), 200


@app.route('/logins/currentuser/companies', methods=['GET'])
def logins_get_companies_memberships():
    # this is only available to the user him/herself
    # get the session id and the user id from the token
    token = request.headers['SessionID']
    company_id, user_id, token_validated, token_session_id = ITSRestAPILogin.get_info_with_session_token(token)

    if company_id == "":
        return "no company id known", 404

    if user_id != "":
        user_id = user_id.replace("'", "''")

        return ITSRestAPIORMExtensions.SecurityCompany().common_paginated_read_request(request,
                                                                                       ITR_minimum_access_levels.test_taking_user,
                                                                                       additional_unchecked_where_clause=
                                                                                       'a."ID" in (select distinct b."CompanyID" from "SecurityUsers" as b where b."Email" = \'' + user_id + '\')',
                                                                                       force_masterdb=True)
    else:
        return "User not found or no known token linked to this user", 404


@app.route('/logins/currentuser/changepassword', methods=['POST'])
@limiter.limit("1/second")
def login_change_password():
    # this is only available to the user him/herself
    # get the session id and the user id from the token
    token = request.headers['SessionID']
    app_log.info('logins currentuser changepassword %s %s ', token, request.method)
    company_id, user_id, token_validated, token_session_id = ITSRestAPILogin.get_info_with_session_token(token)
    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, author_report_user, author_test_screen_templates_user, translator_user, office_user, is_password_manager, is_researcher = ITSRestAPILogin.get_id_of_user_with_token_and_company_id(
        user_id, company_id)

    if user_id != "":
        user_id = user_id.replace("'", "''")

        request.get_data()
        temp_param = ITSHelpers.Empty()
        temp_param = json.loads(request.data)
        oldPW = temp_param["old_password"]
        newPW = temp_param["new_password"]

        login_result, found_company_id, is_test_taking_user = ITSRestAPILogin.login_user(user_id, oldPW, company_id)
        if login_result in (ITSRestAPILogin.LoginUserResult.ok, ITSRestAPILogin.LoginUserResult.multiple_companies_found):
            ITSRestAPILogin.update_user_password(user_id, newPW)
            return "The password has been changed", 200
        else:
            return "Your old password is not correct, please retry", 404
    else:
        return "User not found or no known token linked to this user", 404


@app.route('/tokens', methods=['GET'])
@limiter.limit("1/second")
def tokens_get():
    app_log.warning('TOKEN LIST RETRIEVED')
    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, translator_user, office_user, company_id, is_password_manager, master_header = check_master_header(
        request)

    if master_user:
        return ITSRestAPIORMExtensions.SecurityWebSessionToken().common_paginated_read_request(request,
                                                                                               ITR_minimum_access_levels.master_user)
    else:
        return ITSRestAPIORMExtensions.SecurityWebSessionToken().common_paginated_read_request(request,
                                                                                               ITR_minimum_access_levels.regular_office_user,
                                                                                               additional_unchecked_where_clause="\"CompanyID\" = '" + str(
                                                                                                   company_id) + "'",
                                                                                               force_masterdb=True)


@app.route('/tokens/<identity>', methods=['GET', 'POST', 'DELETE'])
def tokens_get_id(identity):
    if request.method == 'GET':
        return ITSRestAPIORMExtensions.SecurityWebSessionToken().return_single_object(request,
                                                                                      ITR_minimum_access_levels.master_user,
                                                                                      identity)
    elif request.method == 'POST':
        return ITSRestAPIORMExtensions.SecurityWebSessionToken().change_single_object(request,
                                                                                      ITR_minimum_access_levels.master_user,
                                                                                      identity)
    elif request.method == 'DELETE':
        return ITSRestAPIORMExtensions.SecurityWebSessionToken().delete_single_object(request,
                                                                                      ITR_minimum_access_levels.master_user,
                                                                                      identity)


@app.route('/tokens/<identity>/<newcompany>', methods=['POST'])
def token_change_company(identity, newcompany):
    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, translator_user, office_user, company_id, is_password_manager, master_header = check_master_header(
        request)

    if master_user:
        try:
            token = request.headers['SessionID']
            company_id, user_id, token_validated, token_session_id = ITSRestAPILogin.get_info_with_session_token(token)

            #invalidate all caching of users here
            ITRMemCache.reset_cache()
            ITSRestAPILogin.change_token_company(identity, newcompany)

            # create a login for this company if it does not exist yet
            ITSRestAPILogin.clone_user_login(user_id, id_of_user, company_id, newcompany)
        except:
            exc_type, exc_value, exc_traceback = sys.exc_info()
            lines = traceback.format_exception(exc_type, exc_value, exc_traceback)
            app_log.info('Exception on db switch %s', ''.join(' ' + line for line in lines))
            return "An error occured during the switch", 404
        return "switch OK", 200
    else:
        return "You are not authorised to make this call ", 404


@app.route('/systemsettings', methods=['GET'])
def systemsettings_get():
    additional_where_clause = "ParProtected = false"
    return ITSRestAPIORMExtensions.SystemParam().common_paginated_read_request(request,
                                                                               ITR_minimum_access_levels.regular_office_user,
                                                                               additional_where_clause)


@app.route('/systemsettings/<identity>', methods=['GET', 'POST', 'DELETE'])
def systemsettings_get_id(identity):
    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, translator_user, office_user, company_id, is_password_manager, master_header = check_master_header(
        request)

    if not office_user:
        return "You do not have sufficient rights to make this call", 404

    include_master_header = "N"
    try:
        include_master_header = request.headers['IncludeMaster']
    except:
        pass
    include_client_header = "N"
    try:
        include_client_header = request.headers['IncludeClient']
    except:
        pass

    if include_master_header == "Y":
        if not master_user and request.method != 'GET':
            return "You do not have sufficient rights to make this call", 404
        sessionid = ""
    else:
        if not organisation_supervisor_user and request.method != 'GET':
            return "You do not have sufficient rights to make this call", 404
        if (not master_user) and (identity.upper() == "MAXNUMBEROFCONSULTANTS") and (request.method != 'GET'):
            return "You do not have sufficient rights to make this call", 404
        sessionid = company_id

    if include_master_header == "Y" and include_client_header == "N":
        cache_key = "master"
    else:
        cache_key = str(company_id)

    with ITSRestAPIDB.session_scope(sessionid) as session:
        if request.method == 'GET':
            if identity == "CC_ADDRESS":
                cached = ITRMemCache.check_in_cache('systemsettings.' + cache_key + "." + identity)
                if cached is not None:
                    return cached

                with ITSRestAPIDB.session_scope("") as master_session:
                    comp = master_session.query(ITSRestAPIORMExtensions.SecurityCompany).filter(
                        ITSRestAPIORMExtensions.SecurityCompany.ID == company_id).first()

                    ITRMemCache.add_to_cache_with_timeout('systemsettings.' + cache_key + "." + identity, 60, comp.CCEMail)

                    return comp.CCEMail
            else:
                param = ITRMemCache.check_in_cache('systemsettings.' + cache_key + "." + identity)

                if param is None:
                    param = session.query(ITSRestAPIORMExtensions.SystemParam).filter(
                        ITSRestAPIORMExtensions.SystemParam.ParameterName == identity).first()
                    if param is not None:
                        session.expunge(param)
                        ITRMemCache.add_to_cache_with_timeout('systemsettings.' + cache_key + "." + identity, 60, param)

                if param is None:
                    return "Parameter not found", 404
                else:
                    if param.ParProtected and (organisation_supervisor_user or master_user):
                        return param.ParValue
                    else:
                        if not param.ParProtected:
                            return param.ParValue
                        else:
                            return "You do not have sufficient rights to make this call", 404
        elif request.method == 'POST':
            ITRMemCache.reset_cache()

            request.get_data()
            if identity == "CC_ADDRESS":
                with ITSRestAPIDB.session_scope("") as master_session:
                    comp = master_session.query(ITSRestAPIORMExtensions.SecurityCompany).filter(
                        ITSRestAPIORMExtensions.SecurityCompany.ID == company_id).first()
                    comp.CCEMail = request.data.decode('utf-8')

                    return "Parameter value updated", 200
            else:
                param = session.query(ITSRestAPIORMExtensions.SystemParam).filter(
                    ITSRestAPIORMExtensions.SystemParam.ParameterName == identity).first()

                if param is None:
                    param2 = ITSRestAPIORMExtensions.SystemParam()
                    param2.ParameterName = identity
                    param2.ParValue = request.data.decode('utf-8')
                    # check if this parameter is protected
                    param2.ParProtected = False
                    try:
                        temp_param = ITSHelpers.Empty()
                        temp_param = json.loads(request.data)
                        param2.ParProtected = temp_param.ParProtected
                    except:
                        pass
                    session.add(param2)
                    session.commit()
                    return "Parameter added", 200
                else:
                    param.ParValue = request.data.decode('utf-8')
                    session.commit()

                    if identity == "CONTENT_SECURITY_POLICY":
                        ITSSecurity.updateCSP()

                    return "Parameter value updated", 200
        elif request.method == 'DELETE':
            if not master_user:
                return "You do not have sufficient rights to make this call", 404

            ITRMemCache.reset_cache()

            session.query(ITSRestAPIORMExtensions.SystemParam).filter(
                ITSRestAPIORMExtensions.SystemParam.ParameterName == identity).delete()
            session.commit()
            return "Parameter deleted", 200


@app.route('/screentemplates', methods=['GET'])
def screentemplates_get():
    return ITSRestAPIORMExtensions.TestScreenTemplate().common_paginated_read_request(request,
                                                                                      ITR_minimum_access_levels.test_taking_user)


@app.route('/screentemplates/<identity>', methods=['GET', 'POST', 'DELETE'])
def screentemplates_get_id(identity):
    if request.method == 'GET':
        # test taking users may request all screen templates since that is needed for test taking
        token = request.headers['SessionID']
        company_id, user_id, token_validated, token_session_id = ITSRestAPILogin.get_info_with_session_token(token)
        id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, author_report_user, author_test_screen_templates_user, translator_user, office_user, is_password_manager, is_researcher = ITSRestAPILogin.get_id_of_user_with_token_and_company_id(
            user_id, company_id)

        cachefilename = "template.json"
        cachefolder = ITSHelpers.to_filename(str(company_id))

        # check if in cache
        is_in_cache, keycontent = ITRFileCache.check_in_cache( app_instance_path(), str(identity), cachefolder, cachefilename)

        if is_in_cache:
            return keycontent, 200
        else:
            to_return = ITSRestAPIORMExtensions.TestScreenTemplate().return_single_object(request,
                                                                                          ITR_minimum_access_levels.test_taking_user,
                                                                                          identity)
            try:
                if to_return[1] == 404:
                    to_return = ITSRestAPIORMExtensions.TestScreenTemplate().return_single_object(request,
                                                                                                  ITR_minimum_access_levels.test_taking_user,
                                                                                                  identity, True)
            except:
                pass

            try:
                if to_return.status == "200 OK":
                    tempdump = json.dumps(to_return.json)
                    ITRFileCache.add_to_cache(app_instance_path(), str(identity), cachefolder, cachefilename, tempdump)
            except:
                pass

            return to_return
    elif request.method == 'POST':
        # clear cache
        ITRFileCache.remove_folder_from_cache(app_instance_path(), str(identity), '')

        temp = ITSRestAPIORMExtensions.TestScreenTemplate().change_single_object(request,
                                                                                 ITR_minimum_access_levels.test_screen_template_author,
                                                                                 identity)
        return temp
    elif request.method == 'DELETE':
        # clear cache
        ITRFileCache.remove_folder_from_cache(app_instance_path(), str(identity), '')

        return ITSRestAPIORMExtensions.TestScreenTemplate().delete_single_object(request,
                                                                                 ITR_minimum_access_levels.test_screen_template_author,
                                                                                 identity)


@app.route('/tests', methods=['GET'])
def tests_get():
    return ITSRestAPIORMExtensions.Test().common_paginated_read_request(request,
                                                                        ITR_minimum_access_levels.regular_office_user)


@app.route('/tests/<identity>', methods=['GET', 'POST', 'DELETE'])
def tests_get_id(identity):
    if request.method == 'GET':
        # test taking users may request all test definitions since they need them for test taking, but will get limited fields back to protect scoring and norming rules
        token = request.headers['SessionID']
        company_id, user_id, token_validated, token_session_id = ITSRestAPILogin.get_info_with_session_token(token)
        id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, author_report_user, author_test_screen_templates_user, translator_user, office_user, is_password_manager, is_researcher = ITSRestAPILogin.get_id_of_user_with_token_and_company_id(
            user_id, company_id)

        # determine cache key name
        cachefilename = "test.json"
        if (not office_user) and test_taking_user:
            # use a special cache file for the test cache for test takers
            cachefilename = "test_limited.json"

        # return the object
        try:
            include_master = request.headers['IncludeMaster'] == "Y"
        except:
            pass

        # check if in cache
        cachefolder = ITSHelpers.to_filename(str(company_id))
        is_in_cache, keycontent = ITRFileCache.check_in_cache( app_instance_path(), str(identity), cachefolder, cachefilename)

        if is_in_cache:
            return keycontent, 200
        else:
            to_return = ITSRestAPIORMExtensions.Test().return_single_object(request,
                                                                            ITR_minimum_access_levels.test_taking_user,
                                                                            identity)
            try:
                if to_return[1] == 404:
                    to_return = ITSRestAPIORMExtensions.Test().return_single_object(request,
                                                                                    ITR_minimum_access_levels.test_taking_user,
                                                                                    identity, True)
            except:
                pass

            try:
                if to_return.status == "200 OK":
                    tempjson = to_return.json
                    # remove the fields for a protected test
                    if cachefilename == "test_limited.json":
                        if tempjson['TestDefinitionIsProtected']:
                            del tempjson["norms"]
                            del tempjson["documents"]
                            del tempjson["scoreRules"]
                            del tempjson["ScoringScript"]
                            del tempjson["BeforeNormingScript"]
                            del tempjson["AfterNormingScript"]
                            del tempjson["Per360"]
                            del tempjson["Post360"]
                            del tempjson["Pre360"]
                            del tempjson["graphs"]
                            del tempjson["RequiredParsPerson"]
                            del tempjson["RequiredParsSession"]
                            del tempjson["RequiredParsGroup"]
                            del tempjson["RequiredParsOrganisation"]
                    tempdump = json.dumps(tempjson)
                    ITRFileCache.add_to_cache(app_instance_path(), str(identity), cachefolder, cachefilename, tempdump)
            except:
                pass

            return to_return
    elif request.method == 'POST':
        # clear cache
        ITRFileCache.remove_folder_from_cache(app_instance_path(), str(identity), '')

        return ITSRestAPIORMExtensions.Test().change_single_object(request,
                                                                   ITR_minimum_access_levels.test_author,
                                                                   identity)
    elif request.method == 'DELETE':
        # clear cache
        ITRFileCache.remove_folder_from_cache(app_instance_path(), str(identity), '')

        return ITSRestAPIORMExtensions.Test().delete_single_object(request,
                                                                   ITR_minimum_access_levels.test_author,
                                                                   identity)


@app.route('/files/<company_id>/<maintainingObjectIdentity>/<fileType>', methods=['GET', 'DELETE'])
def files_get_id(company_id, maintainingObjectIdentity, fileType):
    masterFiles = False
    if company_id == "master":
        masterFiles = True
    token = request.headers['SessionID']
    company_id, user_id, token_validated, token_session_id = ITSRestAPILogin.get_info_with_session_token(token)
    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, author_report_user, author_test_screen_templates_user, translator_user, office_user, is_password_manager, is_researcher = ITSRestAPILogin.get_id_of_user_with_token_and_company_id(
        user_id, company_id)
    pathname = os.path.dirname(
        os.path.join(os.sep, app_instance_path(), 'media', str(company_id),
                     ITSHelpers.string_split_to_filepath(maintainingObjectIdentity)))
    basepathname = os.path.dirname(
        os.path.join(os.sep, app_instance_path(), 'media', str(company_id)))
    # check if path exists, if not try the master path
    if (not os.path.isdir(pathname)) or masterFiles:
        pathname = os.path.dirname(
            os.path.join(os.sep, app_instance_path(), 'media', 'master',
                         ITSHelpers.string_split_to_filepath(maintainingObjectIdentity)))
        basepathname = os.path.dirname(
            os.path.join(os.sep, app_instance_path(), 'media', 'master'))
    fileType = fileType.upper()
    if fileType != "ALL":
        pathname = pathname + os.sep + fileType

    if master_user or organisation_supervisor_user or author_user or test_taking_user:
        if request.method == 'GET':
            # return a list of files in this folder
            file_array = ITSHelpers.list_folder(pathname)
            return jsonify(file_array), 200
        elif request.method == 'DELETE':
            # delete this folder
            if os.path.exists(pathname) and not test_taking_user:
                ITSHelpers.remove_folder(pathname, basepathname)
            return "folder removed", 200
    else:
        return "You need to be master user, organisation supervisor or test author to use the files/<maintainingObjectId> endpoint", 403


@app.route('/filecopy/<maintainingObjectIdentity_src>/<maintainingObjectIdentity_dst>', methods=['POST'])
@limiter.limit("1/second")
def files_copy_folder(maintainingObjectIdentity_src, maintainingObjectIdentity_dst):
    token = request.headers['SessionID']
    company_id, user_id, token_validated, token_session_id = ITSRestAPILogin.get_info_with_session_token(token)
    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, author_report_user, author_test_screen_templates_user, translator_user, office_user, is_password_manager, is_researcher = ITSRestAPILogin.get_id_of_user_with_token_and_company_id(
        user_id, company_id)
    pathname_src = os.path.dirname(
        os.path.join(os.sep, app_instance_path(), 'media', str(company_id),
                     ITSHelpers.string_split_to_filepath(maintainingObjectIdentity_src)))
    if maintainingObjectIdentity_dst.upper() == "MASTER":
        pathname_dst = os.path.dirname(os.path.join(os.sep, app_instance_path(), 'media', 'master',
                                                    ITSHelpers.string_split_to_filepath(maintainingObjectIdentity_src)))
    else:
        pathname_dst = os.path.dirname(
            os.path.join(os.sep, app_instance_path(), 'media', str(company_id),
                         ITSHelpers.string_split_to_filepath(maintainingObjectIdentity_dst)))

    if master_user or organisation_supervisor_user or author_user:
        # make sure to remove any files in the target dir before copying
        if os.path.exists(pathname_dst):
            shutil.rmtree(pathname_dst)
        # and now copy
        if os.path.exists(pathname_src):
            os.makedirs(pathname_dst)
            ITSHelpers.copy_folder(pathname_src, pathname_dst)
        return "Folder copied", 200
    else:
        return "You need to be master user, organisation supervisor or test author to use the files/<maintainingObjectId> endpoint", 403


@app.route('/files/<company_id>/<maintainingObjectIdentity>/<fileType>/<fileId>', methods=['GET', 'POST', 'DELETE'])
def files_get_file(company_id, maintainingObjectIdentity, fileType, fileId):
    if request.method != 'GET':
        try:
            token = request.headers['SessionID']
        except Exception as e:
            app_log.error('File API failed %s', str(e))
            return "File API failed", 500
        # get the company id from the token instead of the api
        company_id, user_id, token_validated, token_session_id = ITSRestAPILogin.get_info_with_session_token(token)
        id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, author_report_user, author_test_screen_templates_user, translator_user, office_user, is_password_manager, is_researcher = ITSRestAPILogin.get_id_of_user_with_token_and_company_id(
            user_id, company_id)
    fileType = fileType.upper()
    pathname = os.path.dirname(
        os.path.join(os.sep, app_instance_path(), 'media', str(company_id),
                     ITSHelpers.string_split_to_filepath(maintainingObjectIdentity))) + os.sep + fileType
    filename = pathname + os.sep + ITSHelpers.to_filename(fileId)

    if request.method == 'GET':
        # if the file is not found try the master folder
        if not os.path.exists(filename):
            pathname = os.path.dirname(
                os.path.join(os.sep, app_instance_path(), 'media', 'master',
                             ITSHelpers.string_split_to_filepath(maintainingObjectIdentity))) + os.sep + fileType
            filename = pathname + os.sep + ITSHelpers.to_filename(fileId)

        # return the file
        if os.path.exists(filename):
            raw_bytes = ""
            with open(filename, 'rb') as r:
                raw_bytes = r.read()
            response = make_response(raw_bytes)
            response.headers['Content-Type'] = "application/octet-stream"
            head, tail = os.path.split(filename)
            response.headers['Content-Disposition'] = "inline; filename=" + tail
            return response
        else:
            return 'File not found', 404
    elif request.method == 'POST':
        if master_user or organisation_supervisor_user or author_user:
            # replace or create the file
            if not os.path.exists(pathname):
                os.makedirs(pathname)
            request.get_data()

            f = open(filename, "wb")
            try:
                tempStr = request.data
                f.write(tempStr)
            except Exception as e:
                app_log.error('File uploading failed %s', str(e))
                return "File uploading failed", 500
            f.close()
            app_log.info('File written to %s', filename)
            return "File uploaded OK", 200
        else:
            return "You need to be master user, organisation supervisor or test author to post to files/<maintainingObjectId>/<fileId> endpoint", 403
    elif request.method == 'DELETE':
        if master_user or organisation_supervisor_user or author_user:
            # delete the file
            if os.path.exists(filename):
                os.remove(filename)
                return "File removed", 200
            else:
                return 'File not found', 404
        else:
            return "You need to be master user, organisation supervisor or test author to delete from  files/<maintainingObjectId>/<fileId> endpoint", 403


@app.route('/translations', methods=['GET'])
def list_available_translations():
    pathname = os.path.dirname(os.path.join(app_instance_path(), 'translations/'))
    # check for master database existence. if not init the system for a smoother first time user experience
    # session = sessionmaker(bind=ITSRestAPIDB.get_db_engine_connection_master())()
    with ITSRestAPIDB.session_scope("") as session:
        if os.path.isdir(pathname):
            onlyfiles = [f for f in os.listdir(pathname) if
                         os.path.isfile(os.path.join(pathname, f)) and f.endswith('.json')]
            returnfiles = []
            for line in onlyfiles:
                returnfiles.append(line[: line.index('.json')])
            return jsonify(returnfiles), 200
        else:
            return "[]", 200

@app.route('/translations/<langcode>/file', methods=['POST'])
@limiter.limit("1/second")
def translations_upload(langcode):
    langcode = langcode.lower()
    if len(langcode) != 2:
        return "Langcode invalid",400
    filename = os.path.join(app_instance_path(), 'translations/', langcode + '.json')
    if request.method == 'POST':
        token = request.headers['SessionID']
        company_id, user_id, token_validated, token_session_id = ITSRestAPILogin.get_info_with_session_token(token)

        if company_id == "":
            return "no company id known", 404

        id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, author_report_user, author_test_screen_templates_user, translator_user, office_user, is_password_manager, is_researcher = ITSRestAPILogin.get_id_of_user_with_token_and_company_id(
            user_id, company_id)

        if master_user or translator_user:
            request.get_data()
            new_data = json.loads(request.data)
            if len(new_data) > 20*1024*1024:
                return "Lang file limit exceeded", 400
            with open(filename, 'w') as translationFile:
                translationFile.write(json.dumps(new_data, indent=1, sort_keys=True))
                translationFile.close()
            return "OK", 200

@app.route('/translations/<langcode>', methods=['GET', 'POST'])
@limiter.limit("1/second")
def translations(langcode):
    if langcode == "":
        langcode = "en"
    langcode = langcode.lower()
    filename = os.path.join(app_instance_path(), 'translations/', langcode + '.json')
    if request.method == 'GET':
        if os.path.isfile(filename):
            with open(filename, 'r') as translationFile:
                return translationFile.read(), 200
        else:
            return "[]", 200
    elif request.method == 'POST':
        token = request.headers['SessionID']
        company_id, user_id, token_validated, token_session_id = ITSRestAPILogin.get_info_with_session_token(token)

        if company_id == "":
            return "no company id known", 404

        id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, author_report_user, author_test_screen_templates_user, translator_user, office_user, is_password_manager, is_researcher = ITSRestAPILogin.get_id_of_user_with_token_and_company_id(
            user_id, company_id)

#        if (master_user or translator_user) and ITSTranslate.translation_available():
        if office_user and ITSTranslate.translation_available():
            # get the request data into json
            linesChanged = 0
            request.get_data()
            new_data = json.loads(request.data)
            old_data = {}
            if os.path.isfile(filename):
                old_data = json.load(open(filename, 'r'))
            else:
                if not os.path.isdir(os.path.dirname(filename)):
                    os.makedirs(os.path.dirname(filename))
            for line in new_data:
                # needs translation
                header_force_translation = False
                try:
                    header_force_translation = request.headers['ForceTranslation'] == "Y"
                except:
                    pass
                if header_force_translation:
                    newTranslation = True
                    translatedText = new_data[line]['value']
                else:
                    translatedText, newTranslation = ITSTranslate.get_translation_if_needed(langcode, line,
                                                                                            new_data[line]['value'],
                                                                                            old_data)
                if translatedText is not None and newTranslation:
                    old_data[line] = new_data[line]
                    old_data[line]['originalValue'] = new_data[line]['value']
                    old_data[line]['value'] = translatedText
                    old_data[line]['valueAsOriginal'] = 'N'
                    if old_data[line]['originalValue'] == old_data[line]['value']:
                        old_data[line]['valueAsOriginal'] = 'Y'
                    old_data[line]['changeDateTime'] = datetime.now().isoformat()
                    old_data[line]['changedBy'] = str(id_of_user) + " (" + str(company_id) + ")"

                    linesChanged = linesChanged + 1

                    if linesChanged > 0 and linesChanged % 25 == 0:
                        with open(filename, 'w') as translationFile:  # make sure to save every 25 translations
                            translationFile.write(json.dumps(old_data, indent=1, sort_keys=True))
                            translationFile.close()
            # and now save the file
            if linesChanged > 0:
                with open(filename, 'w') as translationFile:
                    translationFile.write(json.dumps(old_data, indent=1, sort_keys=True))
                    translationFile.close()
            return "OK", 200
        else:
            return "no master user or no translation key set", 404


@app.route('/translate/<sourcelangcode>/<targetlangcode>', methods=['GET'])
def translate_string(sourcelangcode, targetlangcode):
    token = request.headers['SessionID']
    company_id, user_id, token_validated, token_session_id = ITSRestAPILogin.get_info_with_session_token(token)
    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, author_report_user, author_test_screen_templates_user, translator_user, office_user, is_password_manager, is_researcher = ITSRestAPILogin.get_id_of_user_with_token_and_company_id(
        user_id, company_id)

    if (master_user or translator_user or author_user or author_report_user) and ITSTranslate.translation_available():
        request.get_data()
        x = request.headers['ToTranslate']
        text_to_translate = urllib.parse.unquote(x)

        translated_text = ITSTranslate.get_translation_with_source_language(sourcelangcode, targetlangcode,
                                                                            text_to_translate)
        return translated_text, 200
    else:
        return "Translations not available, check the azure translate string and the user's rights", 404


@app.route('/sendmail', methods=['POST'])
def send_mail():
    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, translator_user, office_user, company_id, is_password_manager, master_header = check_master_header(
        request)

    if office_user:
        request.get_data()
        data = request.data
        data_dict = json.loads(data)

        # and now sent an email to the user
        try:
            LinkedSessionId = ""
            try:
                LinkedSessionId = request.headers['LinkedSessionId']
            except:
                pass

            ITSMailer.send_mail(company_id, data_dict["Subject"],
                                data_dict["Body"],
                                data_dict["To"],
                                data_dict["CC"],
                                data_dict["BCC"],
                                data_dict["From"], [],
                                data_dict["ReplyTo"],
                                consultant_id=id_of_user,
                                session_id=LinkedSessionId)

            return "An email is sent", 200
        except Exception as e:
            return str(e), 500
    else:
        return "You are not authorised to sent emails", 404

@app.route('/sendmailconsultant/<sessionid>', methods=['POST'])
def send_mail_consultant(sessionid):
    # and now sent an email to a registered consultant
    try:
        id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, translator_user, office_user, company_id, is_password_manager, master_header = check_master_header(
            request)

        request.get_data()
        data = request.data
        data_dict = json.loads(data)

        consultantmail = data_dict["To"]

        # check if the consultant is known and has a valid licence
        # The licence date is compared in the database (as in ITSRestAPILogin): DateTimeFormatted returns
        # dates as ISO strings, so comparing the attribute with a Python datetime raised a TypeError.
        with ITSRestAPIDB.session_scope(company_id) as session:
            consultant = session.query(ITSRestAPIORMExtensions.SecurityUser).filter(
                ITSRestAPIORMExtensions.SecurityUser.Email == consultantmail,
                ITSRestAPIORMExtensions.SecurityUser.EndDateLicense > sql_func.now()).first()

            # CHG-001 (decision 56): a type 3 address only when active; API users never
            if consultant is not None and (consultant.UserType == 2 or (consultant.UserType == 3 and not consultant.Active)):
                consultant = None

            if consultant is not None:
                # get the session results data
                this_session = session.query(ITSRestAPIORMExtensions.ClientSession).filter(
                    ITSRestAPIORMExtensions.ClientSession.ID == sessionid).first()
                this_session_tests = session.query(ITSRestAPIORMExtensions.ClientSessionTest).filter(
                    ITSRestAPIORMExtensions.ClientSessionTest.SessionID == sessionid).all()
                json_results = {}

                for this_test_result in this_session_tests:
                    json_results['Scores'] = json.loads(this_test_result.Scores)
                    json_results['Results'] = json.loads(this_test_result.Results)
                    json_results[str(this_test_result.TestID)+'.Scores'] = json.loads(this_test_result.Scores)
                    json_results[str(this_test_result.TestID)+'.Results'] = json.loads(this_test_result.Results)

                    if consultant.UserType == 1:
                        this_session.ManagedByUserID = consultant.ID

                    # send the mail with the session results attached
                    # the audit trail shows the candidate whose test run asked for the mail
                    ITSMailer.send_mail(company_id, data_dict["Subject"],
                                data_dict["Body"],
                                data_dict["To"],
                                data_to_attach=json.dumps(json_results),
                                audit_user_id=str(id_of_user))

        return "An email is sent when the session id and the consultant mail were valid", 200
    except Exception as e:
        app_log.info('Error sending mail to consulant %s ', e)
        return str(e), 500

@app.route('/refreshpublics', methods=['POST'])
def refresh_publics(force=False):
    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, translator_user, office_user, company_id, is_password_manager, master_header = check_master_header(
        request)
    clone_needed = False

    if master_user:
        currentrefreshday = (datetime.today() - datetime.utcfromtimestamp(0)).days
        lastrefreshday = 0
        with ITSRestAPIDB.session_scope("") as session:
            param = session.query(ITSRestAPIORMExtensions.SystemParam).filter(
                ITSRestAPIORMExtensions.SystemParam.ParameterName == "LASTREPOREFRESH").first()
            newinstall = False
            if param is None:
                param = ITSRestAPIORMExtensions.SystemParam()
                param.ParameterName = "LASTREPOREFRESH"
                session.add(param)
                newinstall = True
            else:
                lastrefreshday = int(param.ParValue)
            if lastrefreshday != currentrefreshday:
                param.ParValue = currentrefreshday
                clone_needed = True

        if clone_needed or force:
            user_name = ""
            password = ""
            try:
                # try to get the password header
                password = request.headers['github-password']
                user_name = request.headers['github-username']
            except:
                pass
            ITSGit.clone_or_refresh_repo(app_instance_path(), 'https://github.com/Quopt/itr-reporttemplates', user_name, password)
            ITSGit.clone_or_refresh_repo(app_instance_path(), 'https://github.com/Quopt/itr-testtemplates', user_name, password)
            ITSGit.clone_or_refresh_repo(app_instance_path(), 'https://github.com/Quopt/itr-testscreentemplates', user_name, password)
            ITSGit.clone_or_refresh_repo(app_instance_path(), 'https://github.com/Quopt/itr-plugins', user_name, password)
            ITSGit.clone_or_refresh_repo(app_instance_path(), 'https://github.com/Quopt/itr-translations', user_name, password)
            ITSGit.clone_or_refresh_repo(app_instance_path(), 'https://github.com/Quopt/itr-webclient', user_name, password)
            ITSGit.clone_or_refresh_repo(app_instance_path(), 'https://github.com/Quopt/itr-api', user_name, password)
            ITSGit.clone_or_refresh_repo(app_instance_path(), 'https://github.com/Quopt/itr-public-api', user_name, password)

        return "OK", 200

    else:
        return "You are not authorised to refresh the public repositories", 404


@app.route('/listpublics/<reponame>', methods=['GET'])
def list_publics(reponame):
    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, translator_user, office_user, company_id, is_password_manager, master_header = check_master_header(
        request)
    if master_user:
        # app_log.info("List publics %s %s", str(app_instance_path()), str(reponame))
        tempfile = ITSGit.list_repo_files(app_instance_path(), reponame)
        return tempfile, 200


@app.route('/listpublics/<reponame>/<filename>', methods=['GET'])
def list_publics_file(reponame, filename):
    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, translator_user, office_user, company_id, is_password_manager, master_header = check_master_header(
        request)
    if master_user:
        short_repo_name = reponame.split('/')[-1]
        newfilename = os.path.join(os.sep, app_instance_path(), 'cache', 'git', short_repo_name, filename)
        if os.path.exists(newfilename):
            raw_bytes = ""
            with open(newfilename, 'rb') as r:
                raw_bytes = r.read()
            response = make_response(raw_bytes)
            response.headers['Content-Type'] = "application/octet-stream"
            head, tail = os.path.split(newfilename)
            response.headers['Content-Disposition'] = "inline; filename=" + tail
            return response
        else:
            return 'File not found', 404


@app.route('/installpublics/itr-translations/<filename>', methods=['POST', 'DELETE'])
def install_publics_file(filename):
    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, translator_user, office_user, company_id, is_password_manager, master_header = check_master_header(
        request)
    if master_user:
        srcfilename = os.path.join(os.sep, app_instance_path(), 'cache', 'git', 'itr-translations', filename)
        newfilename = os.path.join(os.sep, app_instance_path(), 'translations', filename)
        if request.method == "POST":
            try:
                os.makedirs(os.path.dirname(newfilename), exist_ok=True)
                shutil.copyfile(srcfilename, newfilename)
                return "OK", 200
            except Exception as e:
                app_log.error('Install publics API failed %s', str(e))
                return "File copy failed. Maybe you do not have sufficient rights on the file system", 404
        elif request.method == "DELETE":
            try:
                os.remove(newfilename)
                return "OK", 200
            except Exception as e:
                app_log.error('Install publicsls API failed %s', str(e))
                return "File delete failed. Maybe you do not have sufficient rights on the file system", 404


@app.route('/installpublics/itr-api', methods=['POST'])
def install_publics_itr_api():
    global APIRequiresRestart

    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, translator_user, office_user, company_id, is_password_manager, master_header = check_master_header(
        request)
    if master_user:
        # force clone now
        user_name = ""
        password = ""
        try:
            # try to get the password header
            password = request.headers['github-password']
            user_name = request.headers['github-username']
        except:
            pass
        ITSGit.clone_or_refresh_repo(app_instance_path(), 'https://github.com/Quopt/ITR-API',user_name,password)
        # copy into folder
        srcfoldername = os.path.join(os.sep, app_instance_path(), 'cache', 'git', 'ITR-API')
        newfoldername = os.path.join(os.sep, app.root_path)
        if request.method == "POST":
            # Copy only requirements.txt
            srcfilename = os.path.join(os.sep, srcfoldername, 'requirements.txt')
            newfilename = os.path.join(os.sep, newfoldername, 'requirements.txt')
            app_log.info("Installing new requirements.txt  " + srcfilename + " - " + newfilename)
            shutil.copyfile(srcfilename, newfilename)

            if not pip_install():
                return "PIP Install failed", 500

            app_log.info("Syncing folders from " + srcfoldername + " to " + newfoldername)
            ITSHelpers.copy_folder_excluding_dot_folders(srcfoldername, newfoldername, True)

            return "OK", 200
    return "You are not authorised to install public repositories", 403


def pip_install():
    # install new requirements if set
    try:
        os.chdir(app.root_path)
        app_log.info(app.root_path)
        output_text = subprocess.run(['pip', 'install', '-r', 'requirements.txt'], stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, stdin=subprocess.DEVNULL)
        app_log.info(output_text.stdout)
        #output_text = subprocess.run(['pip', 'install', '--upgrade', 'pip'], stdout=subprocess.PIPE,
        #                             stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True, check=True)
        #app_log.info(output_text.stdout)
        return True
    except Exception as err:
        app_log.error('pip -r install requirements.txt failed ' + "Error {}".format(err))
        return False


@app.route('/installpublics/itr-webclient', methods=['POST'])
def install_publics_itr_webclient():
    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, translator_user, office_user, company_id, is_password_manager, master_header = check_master_header(
        request)
    if master_user:
        # force clone now
        user_name = ""
        password = ""
        try:
            # try to get the password header
            password = request.headers['github-password']
            user_name = request.headers['github-username']
        except:
            pass
        ITSGit.clone_or_refresh_repo(app_instance_path(), 'https://github.com/Quopt/ITR-webclient', user_name,password)
        # copy into folder
        srcfoldername = os.path.join(os.sep, app_instance_path(), 'cache', 'git', 'ITR-webclient')
        newfoldername = ITSRestAPISettings.get_setting('WEBFOLDER')
        if request.method == "POST":
            app_log.info("Syncing folders from " + srcfoldername + " to " + newfoldername)
            ITSHelpers.copy_folder_excluding_dot_folders(srcfoldername, newfoldername)
            ITSSecurity.updateCSP()

        return "OK", 200
    return "You are not authorised to install public repositories", 403


@app.route('/installpublics/itr-public-api', methods=['POST'])
def install_publics_itr_public_api():
    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, translator_user, office_user, company_id, is_password_manager, master_header = check_master_header(
        request)
    if master_user:
        # force clone now
        user_name = ""
        password = ""
        try:
            # try to get the password header
            password = request.headers['github-password']
            user_name = request.headers['github-username']
        except:
            pass
        ITSGit.clone_or_refresh_repo(app_instance_path(), 'https://github.com/Quopt/ITR-Public-API',user_name,password)
        # copy into folder
        srcfoldername = os.path.join(os.sep, app_instance_path(), 'cache', 'git', 'ITR-Public-API')
        newfoldername = ITSRestAPISettings.get_setting('EXTERNALAPIFOLDER')
        if request.method == "POST":
            app_log.info("Syncing folders from " + srcfoldername + " to " + newfoldername)
            ITSHelpers.copy_folder_excluding_dot_folders(srcfoldername, newfoldername)
            # make sure to restart the API
            filename = os.path.join(newfoldername, 'api_refresh_date.txt')
            with open(filename, 'w') as file_write:
                file_write.write(str(datetime.now()))
            return "OK", 200
    return "You are not authorised to install public repositories", 403


@app.route('/installpublics/itr-stop', methods=['POST'])
def install_publics_itr_restart():
    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, translator_user, office_user, company_id, is_password_manager, master_header = check_master_header(
        request)
    if master_user:
        try:
            os.chdir(app.root_path)
            app_log.info(app.root_path)
            output_text = subprocess.run(['pip', 'install', '-r', 'requirements.txt'], stdout=subprocess.PIPE,
                                         stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, shell=True)
            app_log.info(output_text.stdout)
        except Exception as err:
            app_log.error('pip -r install requirements.txt failed ' + "Error {}".format(err))

        app_log.info('Stopping waitress')
        os._exit(1)

    return "You are not authorised to stop the server", 403


@app.route('/version', methods=['GET'])
def version():
    return "ITR API " + time.ctime(os.path.getmtime('application.py')), 200


@app.route('/log/<logid>/<startlogdatetime>', methods=['GET'])
def log(logid, startlogdatetime):
    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, translator_user, office_user, company_id, is_password_manager, master_header = check_master_header(
        request)
    if master_user:
        try:
            log_id = int(logid)
            if len(startlogdatetime) > 20:
                startlogdatetime = startlogdatetime[:20]
            start_datetime = startlogdatetime.upper()

            log_filename = log_file
            if log_id > 0:
                log_filename = log_filename + "." + str(log_id)

            if start_datetime == "LAST":
                # retrieve last 100 lines in the log
                return jsonify(open(log_filename, "r").readlines()[-100:]), 200
            elif start_datetime == "ALL":
                # retrieve all log lines
                return jsonify(open(log_filename, "r").readlines()), 200
            else:
                lines_to_scan = open(log_filename, "r").readlines()
                scan_index = len(lines_to_scan) - 1
                border = datetime.strptime(start_datetime, log_formatter.default_time_format)
                line_found = False
                while scan_index > 0 and not line_found:
                    try:
                        line_border = datetime.strptime(lines_to_scan[scan_index][4:23],
                                                        log_formatter.default_time_format)
                        if line_border < border:
                            line_found = True
                        else:
                            scan_index -= 1
                    except:
                        scan_index -= 1
                scan_index += 1
                return jsonify(lines_to_scan[-(len(lines_to_scan) - scan_index):]), 200

        except:
            return "You are not authorised to retrieve server log files using these parameters. It may also be that the log file is not present yet", 403

    return "You are not authorised to retrieve server log files", 403

@app.route('/cache/clear', methods=['POST'])
def cache_clear():
    id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, translator_user, office_user, company_id, is_password_manager, master_header = check_master_header(
        request)
    if master_user:
        ITRFileCache.reset_cache(app_instance_path())
        ITRMemCache.reset_cache()
        refresh_publics(True)
    return "You are not authorised to clear the server cache", 403

@app.errorhandler(500)
def internal_error(error):
    app_log.error("Internal server error 500 : %s", error)
    app_log.error(traceback.format_exc())
    return "500 error"


waitress_thread = ""

def start_waitress():
    global waitress_thread, limiter
    init_app_log()

    # Compression of API responses in Python (Flask-Compress) only when COMPRESS_API_RESPONSES = 'Y' (environment or
    # application.cfg). Normally the web server in front compresses: nginx in the Docker installation
    # (gzip_proxied any), which costs much less processor time. Set it to Y where the web server in front does not
    # compress, for example IIS without dynamic compression.
    if str(ITSRestAPISettings.get_setting('COMPRESS_API_RESPONSES')).strip().upper() == 'Y':
        compress.init_app(app)
        app_log.info('COMPRESS_API_RESPONSES is Y: responses are compressed by the API')

    # init rate limiter per browser id for 10 calls/sec
    default_limit = "10/second"
    try:
        default_limit = ITSRestAPISettings.get_setting_for_customer( "", "MAX_CALL_LIMIT", true, "") + "/second"
    except:
        pass
    app_log.info("Call rate limit set to %s", default_limit)
    # do NOT re-initialise the limiter object, instead use this hack to set the default limit. otherwise limits set on the decorator will not work
    #limiter = Limiter.( app, key_func=get_browser_id, default_limits=[default_limit] )
    ##limiter.default_limits_per_method.extend([ LimitGroup(default_limit,get_browser_id, None, False, None, None, None, None, None ) ])
    # make sure OPTIONS requests are excluded
    ##Limiter.limit(limiter, limit_value=get_browser_id, methods=['GET', 'POST', 'DELETE'])
    # and init the app limiter
    limiter = Limiter(get_browser_id, app=app, storage_uri="memory://", default_limits_per_method=default_limit)
    limiter.init_app(app)

    waitress_thread = threading.current_thread()

    itrport = "443"
    try:
        itrport = str(os.environ['ITRPORT'])
    except:
        pass
    itrthreads = 25
    try:
        itrthreads = int(os.environ['ITRTHREADS'])
    except:
        pass
    itrqueue = 2500
    try:
        itrqueue = int(os.environ['ITRQUEUE'])
    except:
        pass

    connection_limit = 500
    try:
        connection_limit = int(os.environ['ITRCONNECTIONLIMIT'])
    except:
        pass

    app_log.info("Starting waitress server on port %s with %s threads and queue size of %s and connection limit %s.",
                 itrport, itrthreads, itrqueue, connection_limit)
    serve(app.wsgi_app, threads=itrthreads, listen="*:" + itrport, backlog=itrqueue, connection_limit=connection_limit)


if __name__ == '__main__':
    # app.debug = True
    # MET FLASK app.run()
    # app.run(debug=True)
    start_waitress()
