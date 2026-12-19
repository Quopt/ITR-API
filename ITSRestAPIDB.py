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

# this python file contains all database related functions
import sqlalchemy
import urllib
import os
import sys
import traceback
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import Pool, NullPool
import sqlalchemy_utils
from flask import *
import uuid
import hashlib
import threading
import time

import ITSRestAPISettings
import ITSRestAPIORM
import ITSRestAPIORMExtensions
from ITSLogging import *
from contextlib import contextmanager
from application import app

@contextmanager
def session_scope(company_id, create_db_if_it_does_not_exist = True):
    """Provide a transactional scope around a series of operations."""
    session = sessionmaker(bind=get_db_engine_connection_client(company_id, create_db_if_it_does_not_exist))()
    #session = Session()
    try:
        yield session
        session.commit()
    except:
        session.rollback()
        raise
    finally:
        session.close()

database_version_checked = False
version_checked_databases = []
db_engines_created = {}
migration_lock_engines = {}  # CHG-005: engines without a pool, for the migration lock only
sem = threading.Semaphore()

def get_db_engine_connection_master():
    return get_db_engine_connection('')


def get_db_engine_connection_client(client_db, create_db_if_it_does_not_exist = True):
    return get_db_engine_connection(client_db, create_db_if_it_does_not_exist)


def get_orm_client_master():
    session = sessionmaker(bind=get_db_engine_connection())
    return session()


def get_orm_client_session(client_db):
    session = sessionmaker(bind=get_db_engine_connection(client_db))
    return session()


def get_master_db_name():
    return ITSRestAPISettings.get_setting('DBPREFIX') + 'Master'


def get_db_engine_connection(db_name="", create_db_if_it_does_not_exist = True):
    global database_version_checked
    global last_database_version_checked
    global orm_session

    if db_name == "" or db_name == "Master":
        db_name = 'Master'
    else:
        db_name = '{' + str(db_name) + '}'
    if db_name not in version_checked_databases:
        database_version_checked = False
    else:
        database_version_checked = True

    # gets a connection to the master database
    db_prefix = ITSRestAPISettings.get_setting('DBPREFIX')
    db_base_connect_string = ITSRestAPISettings.get_setting('DBCONNECTSTRING')
    db_connect_string = db_base_connect_string + db_prefix + db_name
    db_engine = ITSRestAPISettings.get_setting('DBENGINE')
    db_connectionpoolsize = int(ITSRestAPISettings.get_setting('CONNECTIONPOOLSIZE', '0'))
    db_connectionlogging = ITSRestAPISettings.get_setting('CONNECTIONLOGGING', 'N')
    db_full_connect_string = ""

    if db_connect_string is None:
        raise Exception('Database connection setting not present in the application.cfg file')

    # connect to the database
    if len(db_engine) > 0:
        params = db_connect_string  # urllib.parse.quote_plus(db_connect_string)
        db_full_connect_string = "%s%s" % (db_engine, params)
    else:
        db_full_connect_string = db_connect_string
    if db_full_connect_string not in db_engines_created:
        if db_connectionpoolsize <= 0:
            db_engine_object = sqlalchemy.create_engine(db_full_connect_string, poolclass=NullPool)
        else:
            # pool_pre_ping: a pooled connection that was broken (for example by a database restart) is replaced
            # before use instead of failing the request
            db_engine_object = sqlalchemy.create_engine(db_full_connect_string, max_overflow=db_connectionpoolsize, pool_size=db_connectionpoolsize, pool_pre_ping=True)
        db_engines_created[db_full_connect_string] = db_engine_object
        # enable sql alchemy query logging
        if db_connectionlogging == "INFO":
            logging.basicConfig()
            logging.getLogger('sqlalchemy.engine').setLevel(logging.INFO)
        if db_connectionlogging == "WARNING":
            logging.basicConfig()
            logging.getLogger('sqlalchemy.engine').setLevel(logging.WARNING)
        if db_connectionlogging == "ERROR":
            logging.basicConfig()
            logging.getLogger('sqlalchemy.engine').setLevel(logging.ERROR)
    else:
        db_engine_object = db_engines_created[db_full_connect_string]

    # check for correct database version
    if not database_version_checked:
        # CHG-005 §4.3c: only one process or thread at a time checks and migrates this database. Without the
        # lock the internal API, the public API (and with CHG-005 several API processes) could run the same
        # migration script at the same time. The lock is a PostgreSQL advisory lock in this database, held on
        # a connection of its own; whoever waited reads DBVersion again below and finds nothing left to do.
        # If the database does not exist yet the connect fails and the code below creates it as before.
        # The lock connection comes from an engine without a pool (NullPool): threads that wait for the lock
        # must not hold connections of the normal pool, which the migrating thread needs.
        migration_lock_conn = None
        try:
            if db_full_connect_string not in migration_lock_engines:
                migration_lock_engines[db_full_connect_string] = sqlalchemy.create_engine(db_full_connect_string, poolclass=NullPool)
            migration_lock_conn = migration_lock_engines[db_full_connect_string].connect()
            migration_lock_conn.exec_driver_sql("select pg_advisory_lock(hashtext('ITR database migration'))")
            migration_lock_conn.rollback()
        except Exception:
            if migration_lock_conn is not None:
                try:
                    migration_lock_conn.invalidate()
                    migration_lock_conn.close()
                except Exception:
                    pass
            migration_lock_conn = None
        try:
            with db_engine_object.engine.begin() as conn:
                useTableSpace = ITSRestAPISettings.get_setting("USETABLESPACE")
                if useTableSpace == "Y":
                    conn.exec_driver_sql("SET default_tablespace = ITR" + ITSRestAPISettings.get_setting("USETABLESPACEPOSTFIX")).all()
                db_version_check = conn.exec_driver_sql(
                    'select "SystemParam"."ParValue" from "SystemParam" where "ParameterName" = \'DBVersion\' ').all()
                db_version = 1
                for row in db_version_check:
                    db_version = row[0] # row['ParValue']
                    #print(f"db_version {db_version}")

                # database is there so do not create it any more
                create_db_if_it_does_not_exist = False

                migrate_db(db_engine_object, db_prefix + db_name, db_version, db_name)

                version_checked_databases.append(db_name)
        except Exception as e:
            # database is not there, create it
            #sem.acquire()
            try:
                if create_db_if_it_does_not_exist:
                    # sqlalchemy_utils.create_database(db_full_connect_string)
                    create_db(db_prefix + db_name)
                    #ITSRestAPIORM.metadata.create_all(db_engine_object)
                    migrate_db(db_engine_object, db_prefix + db_name, 1, db_name)
            except:
                exc_type, exc_value, exc_traceback = sys.exc_info()
                lines = traceback.format_exception(exc_type, exc_value, exc_traceback)
                app_log.info('Exception on db version check %s', ''.join(' ' + line for line in lines))
            #sem.release()
        finally:
            if migration_lock_conn is not None:
                try:
                    migration_lock_conn.exec_driver_sql("select pg_advisory_unlock(hashtext('ITR database migration'))")
                    migration_lock_conn.rollback()
                    migration_lock_conn.close()
                except Exception:
                    # never give a connection that may still hold the lock back to the pool
                    try:
                        migration_lock_conn.invalidate()
                        migration_lock_conn.close()
                    except Exception:
                        pass

    # The engine is cached in db_engines_created and shared by all requests, so its connection pool must stay.
    # Do not call dispose() here: in SQLAlchemy 2.0 it replaces the pool on every call, which made
    # CONNECTIONPOOLSIZE ineffective and left connections open in abandoned pools until PostgreSQL
    # refused new clients (CHG-004 item 16).
    return db_engine_object


def create_db(db_name):
    # create connect string to the master database
    app_log.info('Database not found, will create the db %s', db_name)
    db_base_connect_string = ITSRestAPISettings.get_setting('DBCONNECTSTRING')
    db_connect_string = db_base_connect_string + 'postgres'
    db_engine = ITSRestAPISettings.get_setting('DBENGINE')
    db_folder = ITSRestAPISettings.get_setting('DBFOLDER')
    if db_folder == "":
        db_folder = os.path.join(app.instance_path, 'db')
    else:
        if db_folder.find('/') == 0 or db_folder.find('\\') == 0:
            pass
        else:
            db_folder = os.path.join(app.instance_path, db_folder)
    db_full_connect_string = ""
    if len(db_engine) > 0:
        params = db_connect_string  # urllib.parse.quote_plus(db_connect_string)
        db_full_connect_string = "%s%s" % (db_engine, params)
        #app_log.info('Opening db connection for creation to %s', db_full_connect_string)
        db_engine_object = sqlalchemy.create_engine(db_full_connect_string, poolclass=NullPool)
    else:
        db_full_connect_string = db_connect_string
        #app_log.info('Opening db connection for creation to %s', db_connect_string)
        db_engine_object = sqlalchemy.create_engine(db_connect_string, poolclass=NullPool)

    # create the tablespace
    try:
        tempStr = "create tablespace ITR location '" + db_folder + "'"
        useTableSpace =  ITSRestAPISettings.get_setting("USETABLESPACE")
        if useTableSpace == "Y" :
            with db_engine_object.engine.begin() as conn:
                conn.exec_driver_sql(tempStr)
    except:
        exc_type, exc_value, exc_traceback = sys.exc_info()
        lines = traceback.format_exception(exc_type, exc_value, exc_traceback)
        app_log.info('Exception on db tablespace create %s', ''.join(' ' + line for line in lines))
    # create the database by opening the script and firing off the script commands one by one
    sql_path = ITSRestAPISettings.get_setting("SQLPATH")
    if sql_path == "":
        sql_path = os.path.join(app.root_path, 'database')
    sql_command = ""
    file_name = os.sep + "CREATEDB.SQL"

    run_db_script(db_engine_object, db_name, file_name, sql_path)

new_company_id = uuid.uuid4()
admin_user_id = uuid.uuid4()

# Historic fixed initial password of the Admin account and of cloned logins.
# Kept for backwards compatibility: it is used when ITR_ADMIN_PASSWORD is not set or empty.
DEFAULT_INITIAL_PASSWORD = '22CentigradeInArequipaToday'

def get_initial_password(user_guid):
    # Initial password for a new login (the Admin account of a new database, or a login cloned
    # to another organisation). ITR_ADMIN_PASSWORD comes from the environment (.env of the Docker
    # stack) or application.cfg. When it is set, the password is stored hashed for this user,
    # exactly as ITSRestAPILogin.generate_hashed_password does; login accepts both forms.
    # Not set, empty or only spaces: the historic fixed value, in plain text as before.
    new_password = ITSRestAPISettings.get_setting('ITR_ADMIN_PASSWORD')
    if new_password is None or str(new_password).strip() == "":
        return DEFAULT_INITIAL_PASSWORD
    return hashlib.sha512((str(new_password) + str(user_guid)).encode('utf-8')).hexdigest()

def run_db_script(db_engine_object, db_name, file_name, sql_path):
    sql_command = ""
    db_tablespace =  ""
    useTableSpace = ITSRestAPISettings.get_setting("USETABLESPACE")
    db_tablespace = "pg_default"
    if useTableSpace == "Y":
        db_tablespace = "ITR" + ITSRestAPISettings.get_setting("USETABLESPACEPOSTFIX")

    global new_company_id, admin_user_id

    app_log.info('Running db script %s on %s' % (file_name, db_name))
    try:
        with db_engine_object.connect() as connection: # in case of failure rollback the entire file so that recovering from migration errors in scripts is easier
            using_transaction = True
            if file_name.find("CREATEDB.SQL") != -1:
                connection.execution_options(isolation_level="AUTOCOMMIT")
                using_transaction = False
            else:
                connection.begin()
            with open(sql_path + file_name, 'r') as f:
                for line in f:
                    if line.strip() == "":
                        # now execute the command if any, dont care what the result is, let exceptions bubble up
                        if sql_command != "":
                            sql_command_subst = sql_command.replace('%DBNAME%', db_name)
                            sql_command_subst = sql_command_subst.replace('%TABLESPACE%', db_tablespace )
                            sql_command_subst = sql_command_subst.replace('%NEWCOMPANYID%', str(new_company_id))
                            sql_command_subst = sql_command_subst.replace('%ADMINUSERID%', str(admin_user_id))
                            if '%ADMINPASSWORD%' in sql_command_subst:
                                # hex digest or the historic fixed value: never contains a quote
                                sql_command_subst = sql_command_subst.replace('%ADMINPASSWORD%', get_initial_password(admin_user_id))
                            #app_log.info(' %s > %s' % (db_name, sql_command_subst))
                            #db_engine_object.execution_options(isolation_level="AUTOCOMMIT").execute(sql_command_subst)
                            connection.exec_driver_sql(sql_command_subst)
                            #connection.commit()
                        sql_command = ""
                    else:
                        # add to the command to be executed
                        if line.find('--') == 0 or line.find('//') == 0 :
                            pass
                        else:
                            sql_command = sql_command + line + "\r\n"
            if using_transaction:
                connection.commit()
    except Exception as e:
        app_log.error('Unexpected and unhandled exception: %s', e, exc_info=True)

def migrate_db(db_engine, db_name, current_version, db_id):
    global new_company_id, admin_user_id
    if db_id != 'Master':
        new_company_id = db_id
        #mc = sessionmaker(bind=get_db_engine_connection_master())()
        with session_scope("") as mc:
            admin_user = mc.query(ITSRestAPIORMExtensions.SecurityUser ).filter( ITSRestAPIORMExtensions.SecurityUser.Email == "Admin").first()
            if admin_user is not None:
                admin_user_id = admin_user.ID

    # migrate the database if a migration is known
    sql_path = ITSRestAPISettings.get_setting("SQLPATH")
    if sql_path == "":
        sql_path = os.path.join(app.root_path, 'database')
    # check if there is a migration file, if not abort
    file_name = os.sep + "MIGRATEDB" + str(current_version) + ".SQL"
    if os.path.isfile(sql_path + file_name):
        run_db_script(db_engine, db_name, file_name, sql_path)
        migrate_db(db_engine, db_name, current_version + 1, db_id)


def query_array_to_jsonify(qry_result):
    qry_array = []
    for result_row in qry_result:
        qry_array.append(dict(result_row))
    return jsonify(qry_array)

def drop_database(company_id):
    mconnect = get_db_engine_connection_master()
    database_name = ITSRestAPISettings.get_setting('DBPREFIX') + "{" + str(company_id) + "}"

    with mconnect.connect() as connection:
        connection.execution_options(isolation_level="AUTOCOMMIT")
        connection.exec_driver_sql("""SELECT pg_terminate_backend(pg_stat_activity.pid)
                    FROM pg_stat_activity
                    WHERE pg_stat_activity.datname = %(database_name)s
                    AND pid <> pg_backend_pid();""", dict(database_name=database_name) );
        connection.exec_driver_sql("DROP DATABASE \"" +  database_name + "\"");
