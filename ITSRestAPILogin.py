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

# this python file contains all logic to login users and send/reset passwords and other single user account
# related functions
import ITSRestAPIDB
import ITSRestAPIORMExtensions
import ITSEncrypt
from sqlalchemy.orm import *
from enum import Enum
import hashlib, uuid
from copy import deepcopy
import datetime
import secrets
import string
import pyotp

from ITSLogging import *
from ITSCache import ITRMemCache
from ITSRestAPIORMExtendedFunctions import *

class LoginUserResult(Enum):
    ok = 1
    user_not_found = 2
    multiple_companies_found = 3


class LoginTokenType(Enum):
    regular_session = 1
    password_reset = 2


last_logged_in_user_id = ''
last_logged_in_company_id = ''


def login_user(user_id, user_password, company_id=""):
    # check if this is correct according to the database
    global last_logged_in_user_id
    global last_logged_in_company_id
    user_guid = ""
    password = ""
    connection = ITSRestAPIDB.get_db_engine_connection_master()
    number_of_companies = 0
    found_company_id = ""
    is_test_taking_user = True

    # check user id and password against the database
    try:
        with connection.connect() as connection:
            if company_id != "":
                app_log.info('Verifying company ids for %s', user_id)
                # first verify if company is active
                comp_result = connection.exec_driver_sql('select "ID" from "SecurityCompanies" where "Active" and "ID" = %(company_id)s and "LicenseEndDate" > now() and "LicenseStartDate" <= now()',
                                                         dict(company_id=company_id))
                if comp_result.rowcount > 0:
                    # then get the user
                    result = connection.exec_driver_sql(
                        'select "CompanyID", "ID", "Password", "IsTestTakingUser" from "SecurityUsers" where "Active" and "Email" = %(user_id)s and "CompanyID" = %(company_id)s and "EndDateLicense" > now()',
                        dict(user_id=user_id, company_id=company_id))
            else:
                app_log.info('Fetching company ids for %s', user_id)
                tempStr = 'select A."CompanyID", A."ID", A."Password", A."IsTestTakingUser" from "SecurityUsers" A inner join "SecurityCompanies" B on A."CompanyID" = B."ID" where A."Active" and A."Email" = %(id)s and A."EndDateLicense" > now() and B."Active" and B."LicenseEndDate" > now() and B."LicenseStartDate" <= now()'
                result = connection.exec_driver_sql(tempStr,dict(id=user_id))
                #result = connection.execute(
                #    'select "CompanyID", "ID", "Password", "IsTestTakingUser"  from "SecurityUsers" where "Active" and "Email" = %s and "EndDateLicense" > now()',
                #    user_id)
            for recs in result:
                temp_user_guid = recs[1]
                temp_password = recs[2]
                hashed_password = generate_hashed_password(user_password,temp_user_guid)
                    #hashlib.sha512((user_password + str(temp_user_guid)).encode('utf-8')).hexdigest()
                if hashed_password == temp_password or temp_password == user_password:
                    number_of_companies = number_of_companies + 1
                    last_logged_in_user_id = user_id
                    last_logged_in_company_id = recs[0]
                    found_company_id = recs[0]
                    user_guid = recs[1]
                    password = recs[2]
                    is_test_taking_user = recs[3]
    except Exception as e:
        app_log.error('Unexpected and unhandled exception: %s', e, exc_info=True)

    app_log.info('Number of companies found : %s', str(number_of_companies))
    if number_of_companies == 1:
        # check the password
        password_ok = False
        if password == user_password:
            password_ok = True
        hashed_password = generate_hashed_password(user_password,user_guid)
        if hashed_password == password:
            password_ok = True
        if password_ok :
            #result = connection.execution_options(isolation_level="AUTOCOMMIT").execute('update "SecurityUsers" set "LastLoginDateTime" = now() where "Email" = %s and "Password" = %s and "CompanyID" = %s',
            #        user_id, user_password, found_company_id)
            tempStr='update "SecurityUsers" set "LastLoginDateTime" = now() where "Email" = %(user_id)s and "Password" = %(user_password)s and "CompanyID" = %(found_company_id)s'
            with connection.engine.begin() as conn:
                conn.exec_driver_sql(tempStr, dict(user_id=user_id, user_password=user_password, found_company_id=found_company_id) )
            #connection.dispose()
            connection = ITSRestAPIDB.get_db_engine_connection_client(last_logged_in_company_id)
            #result = connection.execution_options(isolation_level="AUTOCOMMIT").execute(
            #    'update "SecurityUsers" set "LastLoginDateTime" = now() where "Email" = %s ', user_id)
            tempStr = 'update "SecurityUsers" set "LastLoginDateTime" = now() where "Email" = %(user_id)s'
            with connection.engine.begin() as conn:
                conn.exec_driver_sql(tempStr, dict(user_id=user_id))
            #connection.dispose()
            return LoginUserResult.ok, found_company_id, is_test_taking_user
        else:
            #connection.dispose()
            return LoginUserResult.user_not_found, found_company_id, is_test_taking_user
    if number_of_companies > 1:
        #connection.dispose()
        return LoginUserResult.multiple_companies_found, found_company_id, is_test_taking_user

    # connection.dispose()

    return LoginUserResult.user_not_found, found_company_id, is_test_taking_user

def get_user_secret(user_id, company_id, create_when_needed):
    connection = ITSRestAPIDB.get_db_engine_connection()
    mfa_secret = ""
    try:
        with connection.begin() as connection:
            result = connection.exec_driver_sql(
                'select "otp_secret" from "SecurityUsers" where "Email" = %(user_id)s and "CompanyID" = %(company_id)s',
                dict(user_id=user_id, company_id=company_id))

            for recs in result:
                mfa_secret = recs[0]

            if mfa_secret == "" and create_when_needed:
                # if the secret is not there generate and store it
                mfa_secret = pyotp.random_base32()
                result = connection.exec_driver_sql(
                    'update "SecurityUsers" set "otp_secret" = %(mfa_secret)s where "Email" = %(user_id)s and "CompanyID" = %(company_id)s',
                    dict(mfa_secret=mfa_secret, user_id=user_id, company_id=company_id) )

            return True, mfa_secret
    except Exception as e:
        app_log.error('Unexpected exception: %s', e, exc_info=True)
        return False, ""

def check_if_user_account_is_valid(user_id):
    # check if this is correct according to the database
    global last_logged_in_user_id
    global last_logged_in_company_id
    connection = ITSRestAPIDB.get_db_engine_connection()
    number_of_companies = 0

    # check user id and password against the database
    try:
        with connection.connect() as connection:
            result = connection.exec_driver_sql(
                'select "CompanyID" from "SecurityUsers" where "Email" = %(user_id)s and "EndDateLicense" > now() and "Active"',
                dict(user_id=user_id))
            for recs in result:
                last_logged_in_user_id = user_id
                last_logged_in_company_id = recs[0]
                number_of_companies = number_of_companies + 1
    except Exception as e:
        app_log.error('Unexpected and unhandled exception: %s', e, exc_info=True)

    if number_of_companies == 1:
        return LoginUserResult.ok
    if number_of_companies > 1:
        return LoginUserResult.multiple_companies_found

    return LoginUserResult.user_not_found


def create_session_token(user_id, company_id, login_token_type):
    # first create the token and then store it in the database
    # the token is returned as a string
    test_taking_user = False

    if login_token_type == LoginTokenType.regular_session:  # regular internet session
        token = 'W' + uuid.uuid4().hex
        with ITSRestAPIDB.session_scope("") as session:
            temp_user = session.query(ITSRestAPIORMExtensions.SecurityUser).filter(
                ITSRestAPIORMExtensions.SecurityUser.Email == user_id).filter(
                ITSRestAPIORMExtensions.SecurityUser.CompanyID == company_id).first()
            try:
                test_taking_user = temp_user.IsTestTakingUser
            except:
                pass
    else:  # password reset token
        token = 'P' + uuid.uuid4().hex
    connection = ITSRestAPIDB.get_db_engine_connection()
    try:
        with connection.begin() as connection:
            token_session_id = uuid.uuid4()
    #        connection.execution_options(isolation_level="AUTOCOMMIT").execute('insert into "SecurityWebSessionTokens" ("Token", "UserID", "CompanyID", "IsTestTakingUser", "TokenSessionID") values (%s,%s,%s,%s,%s)',
    #                       token, user_id, company_id, test_taking_user, token_session_id)

            tempStr = 'insert into "SecurityWebSessionTokens" ("Token", "UserID", "CompanyID", "IsTestTakingUser", "TokenSessionID") values (%(token)s,%(user_id)s,%(company_id)s,%(test_taking_user)s,%(token_session_id)s)'
            connection.exec_driver_sql(tempStr,
                    dict(token=token, user_id=user_id, company_id=company_id, test_taking_user=test_taking_user, token_session_id=token_session_id) )
    except Exception as e:
        app_log.error('Unexpected and unhandled exception: %s', e, exc_info=True)

    return token

def check_session_token(token_id):
    # Please note that the company id may change once on a token. This is currently not validated.
    # We only validate the combination of user_id and token_id for this token. IP addresses et cetera are ignored as well
    # this function returns True if the token is present and false if it is not
    last_token_check = ITRMemCache.check_in_cache("check_session_token."+str(token_id))
    if last_token_check is None:
        connection = ITSRestAPIDB.get_db_engine_connection()
        number_of_tokens = 0
        try:
            with connection.engine.begin() as connection:
                check_for_dead_tokens(connection)
                for recs in connection.exec_driver_sql(
                        'select count(*) from "SecurityWebSessionTokens" where "Token" = %(token_id)s and "TokenValidated" > now() - interval \'10 minutes\' ',
                        dict(token_id=token_id) ):
                    number_of_tokens = recs[0]

                if number_of_tokens == 1:
                    #connection.execution_options(isolation_level="AUTOCOMMIT").execute(
                    #    'update "SecurityWebSessionTokens" set "TokenValidated" = now() where "Token" = %s and "TokenValidated"::time < ( now()::time - INTERVAL \'59 secs\' )',
                    #    token_id)
                    tempStr = 'update "SecurityWebSessionTokens" set "TokenValidated" = now() where "Token" = %(token_id)s and "TokenValidated"::time < ( now()::time - INTERVAL \'59 secs\' )'
                    connection.exec_driver_sql(tempStr, dict(token_id=token_id))
        except Exception as e:
            app_log.error('Unexpected and unhandled exception: %s', e, exc_info=True)
        ITRMemCache.add_to_cache("check_session_token."+str(token_id), { "number_of_tokens": number_of_tokens})
        return number_of_tokens == 1
    else:
        return last_token_check["number_of_tokens"] == 1

def delete_session_token(token_id):
    connection = ITSRestAPIDB.get_db_engine_connection()
    try:
        #connection.execution_options(isolation_level="AUTOCOMMIT").execute('delete from "SecurityWebSessionTokens" where "Token" = %s', token_id)
        tempStr = 'delete from "SecurityWebSessionTokens" where "Token" = %s'
        with connection.engine.begin() as conn:
            conn.exec_driver_sql(tempStr, (token_id))
    except Exception as e:
        app_log.error('Unexpected and unhandled exception: %s', e, exc_info=True)

check_for_dead_tokens_last_check = datetime.datetime.now().strftime("%H:%M")
def check_for_dead_tokens(connection):
    global check_for_dead_tokens_last_check
    datecheck = datetime.datetime.now().strftime("%H:%M")
    if check_for_dead_tokens_last_check != datecheck:
        check_for_dead_tokens_last_check = datecheck

        for recs in connection.exec_driver_sql(
                'select "TokenSessionID", "CompanyID" from "SecurityWebSessionTokens" where "TokenValidated" < now() - interval \'9 minutes\' '):
            try:
                ORMExtendedFunctions.delete_session(None, recs[1], recs[0], [30,31], [1]);
            except Exception as err:
                app_log.info('Temp public session delete error %s', err)

        connection.exec_driver_sql(
            'delete from "SecurityWebSessionTokens" where "TokenValidated" < now() - interval \'10 minutes\' ');


def get_company_with_session_token(token_id):
    # Please note that the company id may change once on a token. This is currently not validated.
    # We only validate the combination of user_id and token_id for this token. IP addresses et cetera are ignored as well
    # this function returns True if the token is present and false if it is not
    comp_cache = ITRMemCache.check_in_cache("get_company_with_session_token."+str(token_id))
    if comp_cache is None:
        connection = ITSRestAPIDB.get_db_engine_connection()
        number_of_tokens = 0
        company_id = ""
        user_id = ""

        try:
            with connection.engine.begin() as connection:
                for recs in connection.exec_driver_sql(
                        'select "CompanyID", "UserID" from "SecurityWebSessionTokens" where "Token" = %(token_id)s and "TokenValidated" > now() - interval \'10 minutes\' ',
                        dict(token_id=token_id)):
                    company_id = recs[0]
                    user_id = recs[1]

                if company_id != "":
                    #connection.execution_options(isolation_level="AUTOCOMMIT").execute(
                    #    'update "SecurityWebSessionTokens" set "TokenValidated" = now() where "Token" = %s and "UserID" = %s',
                    #    token_id, user_id)
                    tempStr = 'update "SecurityWebSessionTokens" set "TokenValidated" = now() where "Token" = %(token_id)s and "UserID" = %(user_id)s'
                    connection.exec_driver_sql(tempStr, dict(token_id=token_id, user_id=user_id))
        except Exception as e:
            app_log.error('Unexpected and unhandled exception: %s', e, exc_info=True)
        ITRMemCache.add_to_cache("get_company_with_session_token."+str(token_id), {"company_id": company_id })
        return company_id
    else:
        return comp_cache["company_id"]

def get_info_with_session_token(token_id):
    curkey = ITRMemCache.check_in_cache( 'get_info_with_session_token.' + token_id)
    if curkey is not None:
        return curkey["company_id"], curkey["user_id"], curkey["token_validated"], curkey["token_session_id"]

    # get the user name as stored with the session token
    connection = ITSRestAPIDB.get_db_engine_connection()
    company_id = ""
    user_id = ""
    token_validated = ""
    token_session_id = ""

    try:
        with connection.engine.connect() as connection:
            for recs in connection.exec_driver_sql(
                    'select "CompanyID", "UserID", "TokenValidated", "TokenSessionID" from "SecurityWebSessionTokens" where "Token" = %(token_id)s ',
                    dict(token_id=token_id) ):
                company_id = recs[0]
                user_id = recs[1]
                token_validated = recs[2]
                token_session_id = recs[3]
    except Exception as e:
        app_log.error('Unexpected and unhandled exception: %s', e, exc_info=True)

    ITRMemCache.add_to_cache('get_info_with_session_token.' + token_id, {
        "company_id": company_id,
        "user_id": user_id,
        "token_validated": token_validated,
        "token_session_id": token_session_id
    })
    return company_id, user_id, token_validated, token_session_id


def get_id_of_user_with_token_and_company_id(user_id, company_id):
    curkey = ITRMemCache.check_in_cache('get_id_of_user_with_token_and_company_id.' + str(user_id) + '.' + str(company_id))
    if curkey is not None:
        return curkey["id_of_user"], \
               curkey["master_user"], \
               curkey["test_taking_user"], \
               curkey["organisation_supervisor_user"], \
               curkey["author_user"], \
               curkey["author_report_user"], \
               curkey["author_test_screen_templates_user"], \
               curkey["translator_user"], \
               curkey["office_user"], \
               curkey["is_password_manager"], \
               curkey["is_researcher"]

    # get the id of the user name with the company id and the user id
    connection = ITSRestAPIDB.get_db_engine_connection()
    id_of_user = ""
    master_user = ""
    test_taking_user = ""
    organisation_supervisor_user = ""
    author_user = ""
    translator_user = ""
    author_report_user = ""
    author_test_screen_templates_user = ""
    office_user = ""
    is_password_manager = ""
    is_researcher = ""

    try:
        with connection.engine.connect() as connection:
            for recs in connection.exec_driver_sql(
                    'select "ID", "IsMasterUser", "IsTestTakingUser", "IsOrganisationSupervisor", "IsTestAuthor", "IsReportAuthor", "IsTestScreenTemplateAuthor", "IsTranslator", "IsOfficeUser", "IsPasswordManager", "IsResearcher" from "SecurityUsers" where "CompanyID" = %(company_id)s and "Email" = %(user_id)s order by "IsOfficeUser"',
                    dict(company_id=company_id, user_id=user_id) ):
                id_of_user = recs[0]
                master_user = recs[1]
                test_taking_user = recs[2]
                organisation_supervisor_user = recs[3]
                author_user = recs[4]
                author_report_user = recs[5]
                author_test_screen_templates_user = recs[6]
                translator_user = recs[7]
                office_user = recs[8]
                is_password_manager = recs[9]
                is_researcher = recs[10]
    except Exception as e:
        app_log.error('Unexpected and unhandled exception: %s', e, exc_info=True)

    ITRMemCache.add_to_cache('get_id_of_user_with_token_and_company_id.' + str(user_id) + '.' + str(company_id), {
        "id_of_user": id_of_user,
        "master_user": master_user,
        "test_taking_user": test_taking_user,
        "organisation_supervisor_user": organisation_supervisor_user,
        "author_user": author_user,
        "author_report_user": author_report_user,
        "author_test_screen_templates_user": author_test_screen_templates_user,
        "translator_user": translator_user,
        "office_user": office_user,
        "is_password_manager": is_password_manager,
        "is_researcher": is_researcher
    })
    return id_of_user, master_user, test_taking_user, organisation_supervisor_user, author_user, author_report_user, author_test_screen_templates_user, translator_user, office_user, is_password_manager, is_researcher


def create_or_update_testrun_user(user_guid, company_id, user_id, new_password, active_status, delete_only):
    with ITSRestAPIDB.session_scope("") as session:
        user_query = session.query(ITSRestAPIORMExtensions.SecurityUser).filter(ITSRestAPIORMExtensions.SecurityUser.Email == user_id).\
            filter(ITSRestAPIORMExtensions.SecurityUser.CompanyID == company_id).\
            filter(ITSRestAPIORMExtensions.SecurityUser.ID == user_guid)
        user_list = user_query.all()
        old_id = ""

        if len(user_list) > 1 :
            old_id = user_list[0].ID
            user_query.delete()

        if len(user_list) == 1 :
            new_user = user_list[0]
        else :
            if new_password == "":
                # this is a new user without password. That is not good. Create one
                alphabet = string.ascii_letters + string.digits
                new_password = ''.join(secrets.choice(alphabet) for i in range(8))
            new_user = ITSRestAPIORMExtensions.SecurityUser()
            new_user.ID = user_guid
            new_user.CompanyID = company_id
            new_user.IsOfficeUser = False

        #insert new
        if active_status and not delete_only:
            new_user.Email = user_id
            new_user.UserName = user_id
            if new_password != "":
                hashed_password = generate_hashed_password(new_password,user_guid)
                new_user.Password = hashed_password
            new_user.Active = active_status
            new_user.IsTestTakingUser = True
            session.add(new_user)

    return new_password

def generate_api_secret():
    # CHG-001: a client secret for an API user (type 2), 256 bits, shown once
    return secrets.token_urlsafe(32)

def hash_api_secret(secret, user_guid):
    # CHG-001: the secret is stored as sha512(secret + user id), the same way as a password
    return generate_hashed_password(secret, user_guid)

def delete_tokens_of_user(email, company_id):
    # CHG-001: remove the login tokens of an archived type 1 user
    with ITSRestAPIDB.session_scope("") as session:
        session.query(ITSRestAPIORMExtensions.SecurityWebSessionToken).filter(
            ITSRestAPIORMExtensions.SecurityWebSessionToken.UserID == email).filter(
            ITSRestAPIORMExtensions.SecurityWebSessionToken.CompanyID == company_id).delete()

def delete_login(user_guid):
    with ITSRestAPIDB.session_scope("") as session:
        session.query(ITSRestAPIORMExtensions.SecurityUser).filter(ITSRestAPIORMExtensions.SecurityUser.ID == user_guid).delete()

def generate_hashed_password(new_password, user_guid):
    return hashlib.sha512((new_password + str(user_guid)).encode('utf-8')).hexdigest()

def update_user_password(user_id, new_password, user_guid = ""):
    connection = ITSRestAPIDB.get_db_engine_connection()
    try:
        with connection.engine.begin() as connection:
            if user_guid == "":
              result = connection.exec_driver_sql(
                    'select "CompanyID", "ID" from "SecurityUsers" where "Email" = %(user_id)s',
                    dict(user_id=user_id) )
            else:
                result = connection.exec_driver_sql(
                    'select "CompanyID", "ID" from "SecurityUsers" where "ID" = %(user_guid)s',
                    dict(user_guid=user_guid) )
            for recs in result:
                company_id = recs[0]
                user_guid = recs[1]

                hashed_password = generate_hashed_password(new_password,user_guid)
                #connection.execution_options(isolation_level="AUTOCOMMIT").execute('update "SecurityUsers" set "Password" = %s, "PasswordExpirationDate" = (NOW() + interval \'3 months\') where "Email" = %s and "ID" = %s',
                #        hashed_password, user_id, user_guid)
                tempStr = 'update "SecurityUsers" set "Password" = %(hashed_password)s, "PasswordExpirationDate" = (NOW() + interval \'3 months\') where "Email" = %(user_id)s and "ID" = %(user_guid)s'
                connection.exec_driver_sql(tempStr, dict(hashed_password=hashed_password, user_id=user_id, user_guid=user_guid) )

                clientconnection = ITSRestAPIDB.get_db_engine_connection(str(company_id))
                #clientconnection.execution_options(isolation_level="AUTOCOMMIT").execute(
                #    'update "SecurityUsers" set "PasswordExpirationDate" = (NOW() + interval \'3 months\') where "ID" = %s',
                #    user_guid)
                tempStr = 'update "SecurityUsers" set "PasswordExpirationDate" = (NOW() + interval \'3 months\') where "ID" = %(user_guid)s'
                with clientconnection.engine.begin() as conn:
                    conn.exec_driver_sql(tempStr, dict(user_guid=user_guid))
    except Exception as e:
        app_log.error('Unexpected and unhandled exception: %s', e, exc_info=True)

def delete_session_token(token_id):
    connection = ITSRestAPIDB.get_db_engine_connection()
    try:
        #connection.execution_options(isolation_level="AUTOCOMMIT").execute('delete from "SecurityWebSessionTokens" where "Token" = %s',
        #               token_id)
        tempStr = 'delete from "SecurityWebSessionTokens" where "Token" = %(token_id)s'
        with connection.engine.begin() as conn:
            conn.exec_driver_sql(tempStr, dict(token_id=token_id))
    except Exception as e:
        app_log.error('Unexpected and unhandled exception: %s', e, exc_info=True)

def delete_all_company_users(company_id):
    if company_id != "":
        connection = ITSRestAPIDB.get_db_engine_connection()
        try:
            #connection.execution_options(isolation_level="AUTOCOMMIT").execute('delete from "SecurityUsers" where "CompanyID" = %s',
            #   company_id)
            tempStr = 'delete from "SecurityUsers" where "CompanyID" = %(company_id)s'
            with connection.engine.begin() as conn:
                conn.exec_driver_sql(tempStr, dict(company_id=company_id))
        except Exception as e:
            app_log.error('Unexpected and unhandled exception: %s', e, exc_info=True)

def change_token_company(token_id, company_id):
    connection = ITSRestAPIDB.get_db_engine_connection()
    try:
        #connection.execution_options(isolation_level="AUTOCOMMIT").execute('update "SecurityWebSessionTokens" set "CompanyID" = %s where "Token" = %s',
        #    company_id, token_id)
        tempStr = 'update "SecurityWebSessionTokens" set "CompanyID" = %(company_id)s where "Token" = %(token_id)s'
        with connection.engine.begin() as conn:
            conn.exec_driver_sql(tempStr, dict(company_id=company_id, token_id=token_id))
    except Exception as e:
        app_log.error('Unexpected and unhandled exception: %s', e, exc_info=True)

    # check if the database exists, otherwise create
    # (the engine is shared and cached: no dispose(), see ITSRestAPIDB.get_db_engine_connection)
    connection = ITSRestAPIDB.get_db_engine_connection_client(company_id)

def clone_user_login(user_id, user_guid, old_company_id, new_company_id):
    connection = ITSRestAPIDB.get_db_engine_connection()

    try:
        with connection.engine.begin() as conn:
            result = conn.exec_driver_sql(
                    'select count(*) from "SecurityUsers" where "Email" = %(email)s and "CompanyID" = %(company_id)s',
                    dict(company_id=new_company_id, email=user_id))
            for recs in result:
                new_count = recs[0]

            if new_count == 0:
                query = """INSERT INTO
                "SecurityUsers"(
                    "ID", "CompanyID", "Email", "Password", "UserOpeningsScreen", "UserName", "UserRights", "UserParameters",
                    "PreferredLanguage", "MailAddress", "VisitingAddress", "InvoiceAddress", "InformationAddress", "Remarks",
                    "PasswordExpirationDate", "StartDateLicense", "EndDateLicense", "LastLoginDateTime", "LastRefreshDateTime",
                    "IsMasterUser", "IsTestTakingUser", "IsOfficeUser", "IsOrganisationSupervisor", "IsTestAuthor",
                    "IsReportAuthor", "IsTestScreenTemplateAuthor", "IsTranslator", "MayOrderCredits",
                    "MayWorkWithBatteriesOnly", "DoNotRenewLicense", "Active", "UserCulture", "SessionPool",
                    "MayWorkWithOwnObjectsOnly", "SecurityTemplateID", "HasPersonalCreditPool", "CurrentPersonalCreditLevel",
                    "PluginData","IsPasswordManager")
                select
                %(new_user_guid)s, %(new_company_id)s, "Email", %(initial_password)s as "Password", "UserOpeningsScreen", "UserName", "UserRights", "UserParameters", "PreferredLanguage", "MailAddress", "VisitingAddress", "InvoiceAddress", "InformationAddress", "Remarks", "PasswordExpirationDate", "StartDateLicense", "EndDateLicense", "LastLoginDateTime", "LastRefreshDateTime", "IsMasterUser", "IsTestTakingUser", "IsOfficeUser", "IsOrganisationSupervisor", "IsTestAuthor", "IsReportAuthor", "IsTestScreenTemplateAuthor", "IsTranslator", "MayOrderCredits", "MayWorkWithBatteriesOnly", "DoNotRenewLicense", "Active", "UserCulture", "SessionPool", "MayWorkWithOwnObjectsOnly", "SecurityTemplateID", "HasPersonalCreditPool", "CurrentPersonalCreditLevel", "PluginData", "IsPasswordManager"
                from
                "SecurityUsers"
                where
                "ID" = %(user_guid)s """

                new_user_guid =  uuid.uuid4()
                #connection.execution_options(isolation_level="AUTOCOMMIT").execute(query,
                #      new_user_guid, new_company_id, user_guid)
                # initial password: ITR_ADMIN_PASSWORD (hashed) or the historic fixed value, see ITSRestAPIDB.get_initial_password
                conn.exec_driver_sql(query, dict( new_user_guid=new_user_guid, new_company_id=new_company_id, user_guid=user_guid,
                    initial_password=ITSRestAPIDB.get_initial_password(new_user_guid)))
                conn.commit()

                # now copy this login to the client database
                with ITSRestAPIDB.session_scope("") as mastersession:
                    with ITSRestAPIDB.session_scope(new_company_id) as clientsession:
                        consultant = mastersession.query(ITSRestAPIORMExtensions.SecurityUser).filter(
                            ITSRestAPIORMExtensions.SecurityUser.ID == new_user_guid).first()
                        try:
                            clientsession.query(ITSRestAPIORMExtensions.SecurityUser).filter(
                              ITSRestAPIORMExtensions.SecurityUser.Email == user_id).delete()
                        except:
                            pass
                        newconsultant = ITSRestAPIORMExtensions.SecurityUser()
                        newconsultant.ID = consultant.ID
                        newconsultant.CompanyID = consultant.CompanyID
                        newconsultant.Email = consultant.Email
                        newconsultant.UserName = consultant.UserName
                        newconsultant.PasswordExpirationDate = datetime.datetime(2000, 1, 1)
                        newconsultant.Password = ""
                        newconsultant.IsMasterUser = consultant.IsMasterUser
                        newconsultant.IsOfficeUser = consultant.IsOfficeUser
                        newconsultant.IsOrganisationSupervisor = consultant.IsOrganisationSupervisor
                        newconsultant.IsTestAuthor = consultant.IsTestAuthor
                        newconsultant.IsReportAuthor = consultant.IsReportAuthor
                        newconsultant.IsTestScreenTemplateAuthor = consultant.IsTestScreenTemplateAuthor
                        newconsultant.IsTranslator = consultant.IsTranslator
                        newconsultant.IsResearcher = consultant.IsResearcher
                        newconsultant.IsPasswordManager = consultant.IsPasswordManager
                        newconsultant.MayOrderCredits = consultant.MayOrderCredits
                        newconsultant.MayWorkWithBatteriesOnly = consultant.MayWorkWithBatteriesOnly
                        newconsultant.MayWorkWithOwnObjectsOnly = consultant.MayWorkWithOwnObjectsOnly
                        newconsultant.Active = consultant.Active
                        clientsession.add(newconsultant)
                        clientsession.commit()
    except Exception as e:
        app_log.error('creating new user failed : ' + str(e))
