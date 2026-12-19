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

import ITSRestAPIDB
import ITSRestAPILogin
import ITSRestAPIORMExtensions
from ITSLogging import *
import ITSEncrypt
from ITSCache import ITRMemCache

from sqlalchemy import *
from sqlalchemy.orm import *
from flask import *
import traceback
import uuid


class SaveIgnored(Exception):
    # Raised by an object's before_post to skip a post without an error (CHG-005, ordered screen saves).
    pass

class ITR_minimum_access_levels(Enum):
    for_all = 0
    test_taking_user = 1
    regular_office_user = 2
    organisation_supervisor = 3
    test_author = 4
    master_user = 5
    translator = 6
    report_author = 7
    test_screen_template_author = 8
    password_manager = 9
    data_researcher = 10
    office_for_testing = 11
    office_for_education = 12


class ORMExtendedFunctions:
    # CHG-001: fields that the generic save (change_single_object) never changes. Empty by
    # default, so only the classes that set it are affected.
    fields_not_changeable = set()

    def paginated_query_no_orm(self, client_database_id="", start_page=1, page_size=25, filter_expression="",
                               record_filter=[],
                               sort_fields=[],
                               include_archived=None, include_master=False, limit_by_user_id="",
                               additional_unchecked_where_clause="", include_client = True):
        filter_expression = filter_expression.strip()
        # print("X1")

        if start_page < -1:  # first page is 0, -1 means return all
            start_page = 0
        # print("X3")

        start_nr = (start_page) * page_size
        end_nr = (start_page + 1) * page_size
        start_nr = str(start_nr)
        end_nr = str(end_nr)
        # print("X4")

        # start building the where clauses
        where_clause = ""
        # archived or not
        if (include_archived is True) and len(self.archive_field) > 0:
            where_clause = "A.\"" + self.archive_field + "\" = False "
        if (include_archived is False) and len(self.archive_field) > 0:
            where_clause = "A.\"" + self.archive_field + "\" = True "
        # filter_expression for all indicated filter fields
        filter_where = ""
        if filter_expression != "":
            if len(self.unified_search_fields) > 0:
                for c in self.unified_search_fields:
                    if filter_where == "":
                        filter_where = filter_where + "(A.\"" + c + "\" "
                    else:
                        filter_where = filter_where + " || A.\"" + c + "\" "
            else:
                for c in inspect(self).mapper.column_attrs:
                    if filter_where == "":
                        filter_where = filter_where + "(A.\"" + c.key + "\" "
                    else:
                        filter_where = filter_where + " || A.\"" + c.key + "\" "
            filter_where = filter_where + ") ilike \'%%" + filter_expression.replace("'", "'+char(39)+'") + "%%\' "
        # print("X5")

        # single field filter expression.
        filter_where_single = ""
        if len(record_filter) > 0:
            last_field_in_filter_line = ""
            for filter_line in record_filter:
                field_in_filter_line = filter_line.split('=')[0]
                value_in_filter_line = filter_line.split('=')[1]
                field_in_filter_line = field_in_filter_line.strip()
                value_in_filter_line = value_in_filter_line.strip()
                # now strip the first and last char of the value_in_filterline
                if value_in_filter_line[0] == "'":
                    value_in_filter_line = value_in_filter_line[1:]
                if value_in_filter_line[len(value_in_filter_line) - 1] == "'":
                    value_in_filter_line = value_in_filter_line[:len(value_in_filter_line) - 1]

                separator = "="
                if field_in_filter_line.endswith(">") or field_in_filter_line.endswith("<"):
                    separator = field_in_filter_line[-1:] + separator
                    field_in_filter_line = field_in_filter_line[:-1]
                if field_in_filter_line.endswith("%"):
                    separator = "like"
                    field_in_filter_line = field_in_filter_line[:-1]
                if field_in_filter_line.endswith("!"):
                    separator = "<>"
                    field_in_filter_line = field_in_filter_line[:-1]
                if field_in_filter_line in inspect(self).mapper.column_attrs:
                    if filter_where_single == "":
                        filter_where_single = "A.\"" + field_in_filter_line + "\" "+separator+" '" + value_in_filter_line.replace(
                            "'", "''") + "' "
                    else:
                        if last_field_in_filter_line == field_in_filter_line :
                            filter_where_single = "(" +  filter_where_single + " or A.\"" + field_in_filter_line + "\" "+separator+" '" + value_in_filter_line.replace(
                                "'", "''") + "' )"
                        else:
                            filter_where_single = filter_where_single + " and A.\"" + field_in_filter_line + "\" "+separator+" '" + value_in_filter_line.replace("'", "''") + "' "
                    last_field_in_filter_line = field_in_filter_line
        # print("X6")
        if limit_by_user_id != "":
            if filter_where_single == "":
                filter_where_single = "A.\"" + self.may_work_with_own_objects_field + "\" = '" + limit_by_user_id + "'"
            else:
                filter_where_single = filter_where_single + " and A.\"" + self.may_work_with_own_objects_field + "\" = '" + limit_by_user_id + "'"

        # construct order by
        order_by = ""
        if len(sort_fields) > 0:
            for sort_line in sort_fields:
                sort_line = sort_line.strip()
                if sort_line != "":
                    if len(sort_line.split(' ')) > 1:
                        sort_line_field_only = sort_line.split(' ')[0]
                    else:
                        sort_line_field_only = sort_line
                    if order_by == "":
                        order_by = "A.\"" + sort_line_field_only + "\""
                    else:
                        order_by = order_by + ", A.\"" + sort_line_field_only + "\""
                    if len(sort_line.split(' ')) > 1:
                        order_by = order_by + " DESC "
        if order_by == "":
            if self.default_order_by_field != "":
                for line in self.default_order_by_field.split(','):
                    if order_by != "":
                        order_by = order_by + ","
                    order_by = order_by + "A.\"" + line.strip() + "\""
        # print("X7")

        # construct select
        select_fields_text = ""
        if len(self.select_fields) > 0:
            for line in self.select_fields:
                if select_fields_text == "":
                    select_fields_text = "\"" + line + "\""
                else:
                    select_fields_text = select_fields_text + ", \"" + line + "\""
        else:
            select_fields_text = "*"
        # print("X8")

        if self.identity_field != "":
            select_fields_text = "\"" + self.identity_field + "\" as ID, " + select_fields_text
        # print("X9 ")

        temp_orderby = ""
        if order_by != "":
            temp_orderby = "OVER ( ORDER BY " + order_by + ") "
        # print("X9A " + temp_orderby)
        # print("X9A " + filter_where)
        # print("X9A " + select_fields_text)
        # print("X9A " + start_nr)
        # print("X9A " + end_nr)
        # print("X9A " + filter_where_single)

        # determine if paging is needed
        row_selector = ""
        if start_page >= 0:
            row_selector = "where (RowNumber BETWEEN " + str(int(start_nr) + 1) + " AND " + end_nr + ") "

        # filter where total construction
        filter_where_total = ""
        if filter_where_single != "":
            if filter_where != "":
                filter_where_total = "where " + filter_where + " and " + filter_where_single
            else:
                filter_where_total = "where " + filter_where_single
        else:
            if filter_where != "":
                filter_where_total = "where " + filter_where

        if additional_unchecked_where_clause != "":
            if filter_where_total != "":
                filter_where_total = filter_where_total + " and (" + additional_unchecked_where_clause + ")"
            else:
                filter_where_total = "where (" + additional_unchecked_where_clause + ")"
        if filter_where_total == "":
            if where_clause != "":
                filter_where_total =  " where " + where_clause
        else:
            if where_clause != "" :
                filter_where_total = filter_where_total + " and " + where_clause

        # construct the final query
        temp_table_name = self.__tablename__
        final_select = "with TempTable as  ( select ROW_NUMBER() " + temp_orderby + " AS RowNumber, A.* from \"" + temp_table_name + "\" as A " + filter_where_total + ")  select " + \
                       select_fields_text + ", 0 as dbsource from TempTable " + row_selector
        # print("X10")
        # this string is a copy of final_select but with the master database name included
        final_select_master = "with TempTable as  ( select ROW_NUMBER() " + temp_orderby + " AS RowNumber, A.* from \"" + temp_table_name + "\" as A " + filter_where_total + ")  select " + \
                              select_fields_text + ", 1 as dbsource from TempTable " + row_selector
        # print("X11")
        app_log.info(final_select)
        # now construct the total query
        if client_database_id == "":
            qry_session = ITSRestAPIDB.get_db_engine_connection_master()
        else:
            qry_session = ITSRestAPIDB.get_db_engine_connection_client(client_database_id)

        a = []
        if include_master:
            try:
                if include_client:
                    try:
                        stmt = text(final_select)
                        with qry_session.connect() as conn:
                            qry = conn.execute(stmt)
                            a = qry.mappings().fetchall()
                    finally:
                        pass  # shared cached engine: no dispose() (CHG-004 item 16)
            except:
                exc_type, exc_value, exc_traceback = sys.exc_info()
                lines = traceback.format_exception(exc_type, exc_value, exc_traceback)
                app_log.error('Query on client failed :  %s', ''.join(' ' + line for line in lines))
            qry_session_master = ITSRestAPIDB.get_db_engine_connection_master()
            try:
                b = []
                stmt = text(final_select_master)
                with qry_session_master.connect() as conn:
                    qry = conn.execute(stmt)
                    b = qry.mappings().fetchall()
            except:
                exc_type, exc_value, exc_traceback = sys.exc_info()
                lines = traceback.format_exception(exc_type, exc_value, exc_traceback)
                app_log.error('Query on master failed :  %s', ''.join(' ' + line for line in lines))
            pass  # shared cached engine: no dispose() (CHG-004 item 16)
            c = a + b
            return c
        else:
            try:
                stmt = text(final_select)
                with qry_session.connect() as conn:
                    qry = conn.execute(stmt)
                    a = qry.mappings().fetchall()
            except:
                app_log.error("Query could not be executed : %s", final_select)
            finally:
                pass  # shared cached engine: no dispose() (CHG-004 item 16)
            return a

    def common_paginated_read_request(self, request, required_minimum_access_level, additional_filter="",
                                      additional_unchecked_where_clause="", force_masterdb=False):
        # Other supported parameters as host headers are :
        # MASTER -  Set to Y if this is a master database call.
        # SessionID - a unique number that identifies the session. This is the only number stored server side, together with the user id and company id.
        #             the rest of the information is completely transparent. If someone logs in twice with different users this means that data for example
        #             can be copied between customers and so forth. The Session ID is required and must be issued
        # UserID - the user name of this user
        # CompanyID - the id of the company this user is linked to
        # IncludeArchived - set to Y to include archived information when requesting data
        # IncludeMaster - set to Y to include information from the master database (if supported on that specific path)
        # StartPage - pagination support - the first page to return information for
        # PageSize - the size (number of records) to return
        # Filter - the filter that needs to be applied to the returned records (SQL style so field=value. This will be converted to a sql LIKE search)
        # Sort - the sort order (SQL style, so field names seperated by commas and DESC when you need to sort the other way around)
        # SearchField - if you want to search but not on a specific field then set this string. It will be applied as generic search term (not on all paths)

        # get the settings from the request header
        object_to_query = self

        company_id, filter_expression, include_archived, include_master, limit_by_user_id, master_only, page_size, proceed, record_filter, sort_fields, start_page, include_client, is_test_taking_user, user_id = self.check_and_parse_request_parameters(
            additional_filter, object_to_query, request, required_minimum_access_level, force_masterdb)

        # and now take action
        if proceed and company_id != "":
            # and now execute the query
            if master_only or force_masterdb:
                company_id = ""
                include_master = True

            qry_result = object_to_query.paginated_query_no_orm(company_id, start_page, page_size, filter_expression,
                                                                record_filter, sort_fields, include_archived,
                                                                include_master, limit_by_user_id,
                                                                additional_unchecked_where_clause, include_client)
            return ITSRestAPIDB.query_array_to_jsonify(qry_result)
        else:
            return "Invalid or expired token", 404

    def check_and_parse_request_parameters(self, additional_filter, object_to_query, request,
                                           required_minimum_access_level, force_master_db = False):
        start_page = 0
        page_size = 20
        filter_expression = ""
        record_filter = []
        sort_fields = []
        include_archived = False
        include_master = False
        include_client = True
        master_only = False
        try:
            start_page = int(request.headers['StartPage'])
        except:
            pass
        try:
            page_size = int(request.headers['PageSize'])
        except:
            pass
        try:
            filter_expression = request.headers['SearchField']
        except:
            pass
        try:
            record_filter = str(request.headers['Filter']).split(',')
        except:
            pass
        try:
            sort_fields = str(request.headers['Sort']).split(',')
        except:
            pass
        try:
            include_archived = None
            if request.headers['IncludeArchived'] == "Y":
                include_archived = True
            if request.headers['IncludeArchived'] == "N":
                include_archived = False
        except:
            pass
        try:
            include_master = request.headers['IncludeMaster'] == "Y"
        except:
            pass
        try:
            include_client = request.headers['IncludeClient'] != "N"
        except:
            pass
        try:
            if include_master and not include_client:
                master_only = True
            master_only = request.headers['MASTER'] == "Y"
        except:
            pass
        if additional_filter != "":
            if additional_filter.find(',') > 0:
                record_filter = record_filter + additional_filter.split(',')
            else:
                record_filter.append(additional_filter)

        # find out the user settings and if they may work with own objects only
        if required_minimum_access_level != ITR_minimum_access_levels.for_all:
            try:
              token = request.headers['SessionID']
              company_id, user_id, token_validated, token_session_id = ITSRestAPILogin.get_info_with_session_token(token)
              company_id = ITSRestAPILogin.get_company_with_session_token(token)
              # load the user via the ORM
              user_object = ITSRestAPIORMExtensions.SecurityUser()
              # qry_session = sessionmaker(bind=ITSRestAPIDB.get_db_engine_connection_master())()
              if company_id != "":
                  user_object = ITRMemCache.check_in_cache("check_and_parse_request_parameters."+str(user_id) + str(company_id))
                  if user_object is None:
                      with ITSRestAPIDB.session_scope("") as qry_session:
                          user_object = qry_session.query(ITSRestAPIORMExtensions.SecurityUser).filter(
                              ITSRestAPIORMExtensions.SecurityUser.Email == user_id).filter(
                              ITSRestAPIORMExtensions.SecurityUser.CompanyID == company_id).order_by(
                              ITSRestAPIORMExtensions.SecurityUser.IsTestTakingUser).first()
                          qry_session.expunge(user_object)
                          ITRMemCache.add_to_cache("check_and_parse_request_parameters."+str(user_id) + str(company_id), user_object)

                  # now check if this call can proceed
                  proceed = True
                  if required_minimum_access_level == ITR_minimum_access_levels.master_user:
                      proceed = user_object.IsMasterUser == True
                  if required_minimum_access_level == ITR_minimum_access_levels.test_taking_user:
                      pass  # accessible to any logged in user
                  if required_minimum_access_level == ITR_minimum_access_levels.regular_office_user:
                      proceed = not user_object.IsTestTakingUser == True  # accessible to anybody that is no test taking user
                  if required_minimum_access_level == ITR_minimum_access_levels.organisation_supervisor:
                      proceed = user_object.IsOrganisationSupervisor == True
                  if required_minimum_access_level == ITR_minimum_access_levels.test_author:
                      proceed = user_object.IsTestAuthor == True
                  if required_minimum_access_level == ITR_minimum_access_levels.password_manager:
                      proceed = user_object.IsPasswordManager == True
                  if required_minimum_access_level == ITR_minimum_access_levels.report_author:
                      proceed = user_object.IsReportAuthor == True
                  if required_minimum_access_level == ITR_minimum_access_levels.data_researcher:
                      proceed = user_object.IsResearcher == True
                  if required_minimum_access_level == ITR_minimum_access_levels.test_screen_template_author:
                      proceed = user_object.IsTestScreenTemplateAuthor == True
                  if required_minimum_access_level == ITR_minimum_access_levels.translator:
                      proceed = user_object.IsTranslator == True
                  if master_only:
                      master_only = user_object.IsMasterUser == True  # master database can only be queried directly by master users
                  limit_by_user_id = ""
                  if user_object.MayWorkWithOwnObjectsOnly == True and object_to_query.may_work_with_own_objects_field != "":
                      limit_by_user_id = str(user_object.ID)

                  # and now check if the master of client db is requested and if this is actually allowed
                  if proceed:
                      if include_master:
                          if self.master_db_accessible == ITSRestAPIORMExtensions.ITR_master_db_accessible.for_nobody :
                              include_master = false
                              if not force_master_db:
                                  app_log.error("MASTER database requested but revoked from security point of view. No rights.")
                          if self.master_db_accessible == ITSRestAPIORMExtensions.ITR_master_db_accessible.for_master_users :
                              include_master = user_object.IsMasterUser
                              if not include_master and not force_master_db:
                                app_log.error("MASTER database requested but revoked from security point of view. No rights.")
                          if self.master_db_accessible == ITSRestAPIORMExtensions.ITR_master_db_accessible.for_all_regular_office_users :
                              include_master = user_object.IsOfficeUser
                              if not include_master and not force_master_db:
                                app_log.error("MASTER database requested but revoked from security point of view. No rights.")

                  return company_id, filter_expression, include_archived, include_master, limit_by_user_id, master_only, \
                         page_size, proceed, record_filter, sort_fields, start_page, include_client, \
                         user_object.IsTestTakingUser and not user_object.IsOfficeUser, user_object.ID
              else:
                      pass
                      # invalid session token. Just ignore and return.
            except:
                pass # invalid token, ignore
        else:
            company_id = uuid.UUID(request.headers['CompanyID'])
            limit_by_user_id = ""
            proceed=True
            return company_id, filter_expression, include_archived, include_master, limit_by_user_id, master_only, \
                   page_size, proceed, record_filter, sort_fields, start_page, include_client, \
                   True, ""


    def return_single_object(self, request, required_minimum_access_level, id_to_find, master_database_query = False):
        # get the settings from the request header
        object_to_query = self

        company_id, filter_expression, include_archived, include_master, limit_by_user_id, master_only, page_size, proceed, record_filter, sort_fields, start_page, include_client, is_test_taking_user, user_id = self.check_and_parse_request_parameters(
            "", object_to_query, request, required_minimum_access_level, master_database_query)

        # and now take action
        if proceed and company_id != "":
            # and now execute the query
            if master_only or master_database_query:
                company_id = ""

            with ITSRestAPIDB.session_scope(company_id) as qry_session:
                temp_object = object_to_query.__class__
                temp_column = temp_object.__table__._columns[object_to_query.identity_field]
                located_object = qry_session.query(temp_object).filter(temp_column == id_to_find).first()

                if limit_by_user_id != "" and located_object is not None:
                    if str(eval("located_object." + object_to_query.may_work_with_own_objects_field)) != limit_by_user_id:
                        located_object = None
                if located_object is None:
                    return "Object not found or not accessible with user's rights (%s)" % id_to_find, 404
                else:
                    try:
                        located_object.before_get()
                    except:
                        pass

                    temp_dict = located_object.__dict__
                    for line in object_to_query.fields_to_be_removed:
                        try:
                            if line in temp_dict:
                                del temp_dict[line]
                        except:
                            pass

                    # process pass through fields
                    temp_json = {}
                    try:
                        for line in object_to_query.pass_through_fields:
                            try:
                                temp_json[line] = eval("located_object." + line)
                            except:
                                pass
                    except:
                        pass

                    fields_with_additional_info = {
                        "_sa_instance_state",
                        "identity_field",
                        "default_order_by_field",
                        "select_fields",
                        "sort_fields",
                        "order_fields",
                        "unified_search_fields",
                        "archive_field",
                        "user_limit_select_field",
                        "may_work_with_own_objects_field",
                        "fields_to_be_removed",
                        "pass_through_fields"
                    }
                    for line in fields_with_additional_info:
                        try:
                            if line in temp_dict:
                                del temp_dict[line]
                        except:
                            pass

                    try:
                        located_object.after_get()
                    except:
                        pass

                    for line in temp_json:
                        try:
                            temp_dict[line] = json.loads( temp_json[line] )
                        except:
                            pass


                    return jsonify(temp_dict)
        else:
            return "This action is not allowed", 403

    def object_to_dict(self):
        located_object = self
        temp_dict = located_object.__dict__
        for line in located_object.fields_to_be_removed:
            try:
                if line in temp_dict:
                    del temp_dict[line]
            except:
                pass

        # process pass through fields
        temp_json = {}
        try:
            for line in located_object.pass_through_fields:
                try:
                    temp_json[line] = eval("located_object." + line)
                except:
                    pass
        except:
            pass

        fields_with_additional_info = {
            "_sa_instance_state",
            "identity_field",
            "default_order_by_field",
            "select_fields",
            "sort_fields",
            "order_fields",
            "unified_search_fields",
            "archive_field",
            "user_limit_select_field",
            "may_work_with_own_objects_field",
            "fields_to_be_removed",
            "pass_through_fields"
        }
        for line in fields_with_additional_info:
            try:
                if line in temp_dict:
                    del temp_dict[line]
            except:
                pass

        for line in temp_json:
            try:
                temp_dict[line] = json.loads(temp_json[line])
            except:
                pass

        return temp_dict

    def change_single_object(self, request, required_minimum_access_level, id_to_find, allowed_fields_to_change = "", force_master = False):
        # get the settings from the request header
        object_to_query = self

        company_id, filter_expression, include_archived, include_master, limit_by_user_id, master_only, page_size, proceed, record_filter, sort_fields, start_page, include_client, is_test_taking_user, user_id = self.check_and_parse_request_parameters(
            "", object_to_query, request, required_minimum_access_level, force_master)

        # and now take action
        if proceed and company_id != "":
            # and now execute the query
            if master_only or force_master:
                company_id = ""

            #qry_session = sessionmaker(bind=ITSRestAPIDB.get_db_engine_connection_client(company_id))()
            with ITSRestAPIDB.session_scope(company_id) as qry_session:
                temp_object = object_to_query.__class__
                temp_column = temp_object.__table__._columns[object_to_query.identity_field]
                located_object = qry_session.query(temp_object).filter(temp_column == id_to_find).first()

                if located_object is None:
                    located_object = object_to_query.__class__() # create new object
                    qry_session.add(located_object)

                if located_object is not None and limit_by_user_id != "" and object_to_query.may_work_with_own_objects_field != "":
                    if str(getattr(located_object,object_to_query.may_work_with_own_objects_field)) != limit_by_user_id and getattr(located_object,object_to_query.may_work_with_own_objects_field) != None:
                        located_object = None
                if located_object is None:
                    return "Object not found or not accessible with user's rights (%s)" % id_to_find, 404
                else:
                    try:
                        located_object.before_post(request, required_minimum_access_level, id_to_find)
                    except AttributeError:
                        pass
                    except SaveIgnored:
                        # CHG-005: the object decided this post is older than what is stored; nothing is written
                        qry_session.rollback()
                        return "IGNORED", 200
                    except Exception as error:
                        # log the message
                        app_log.error("Internal server error 500 test could not be saved before post : %s", error)
                        return "Test could not be saved : " + str(error), 500

                    request.get_data()
                    data = request.data
                    data_dict = json.loads(data)

                    # process the pass through fields and convert those objects back to strings
                    try:
                        for line in object_to_query.pass_through_fields:
                            try:
                                data_dict[line] = json.dumps(data_dict[line])
                            except:
                                pass
                    except:
                        pass

                    #check for fields that we are allowed to change and remove the rest
                    if allowed_fields_to_change != "":
                        allowed_fields_to_change = allowed_fields_to_change.upper()
                        allowed_fields = allowed_fields_to_change.split(',')
                        new_dict = {}
                        for data_line in data_dict:
                            try :
                                index = allowed_fields.index(data_line.upper())
                                new_dict[data_line] = data_dict[data_line]
                            except:
                                pass
                        data_dict = new_dict

                    # CHG-001: fields that may never be changed through the generic save
                    if len(object_to_query.fields_not_changeable) > 0:
                        not_changeable = [f.upper() for f in object_to_query.fields_not_changeable]
                        data_dict = {k: v for k, v in data_dict.items() if str(k).upper() not in not_changeable}

                    for data_line in data_dict:
                        try:
                            setattr(located_object,data_line,data_dict[data_line])
                        except:
                            pass

                    try:
                        qry_session.commit()
                    except Exception as error:
                        # log the message
                        app_log.error("Internal server error 500 test could not be saved : %s", error)
                        return "Test could not be saved : " + str(error), 500
                    qry_session.close()

                    try:
                        located_object.after_post(request, required_minimum_access_level, id_to_find)
                    except AttributeError:
                        pass
                    except Exception as error:
                        # log the message
                        app_log.error("Internal server error 500 test could not be saved after post : %s", error)
                        return "Test could not be saved : " + str(error), 500

                    return "OK", 200
        else:
            return "This action is not allowed", 403

    def delete_single_object(self, request, required_minimum_access_level, id_to_find, force_master = False):
        # get the settings from the request header
        object_to_query = self

        company_id, filter_expression, include_archived, include_master, limit_by_user_id, master_only, page_size, proceed, record_filter, sort_fields, start_page, include_client, is_test_taking_user, user_id  = self.check_and_parse_request_parameters(
            "", object_to_query, request, required_minimum_access_level, force_master)

        # and now take action
        if proceed and company_id != "":
            # and now execute the query
            if master_only or force_master:
                company_id = ""

            #qry_session = sessionmaker(bind=ITSRestAPIDB.get_db_engine_connection_client(company_id))()
            with ITSRestAPIDB.session_scope(company_id) as qry_session:
                temp_object = object_to_query.__class__
                temp_column = temp_object.__table__._columns[object_to_query.identity_field]
                located_object = qry_session.query(temp_object).filter(temp_column == id_to_find).first()

                if located_object is not None and limit_by_user_id != "":
                    if str(getattr(located_object,object_to_query.may_work_with_own_objects_field)) != limit_by_user_id and getattr(located_object,object_to_query.may_work_with_own_objects_field) != None:
                        located_object = None
                if located_object is None:
                    return "Object not found or not accessible with user's rights (%s)" % id_to_find, 404
                else:
                    try:
                        located_object.before_delete(request, required_minimum_access_level, id_to_find)
                    except:
                        pass

                    # delete the object
                    try:
                        qry_session.delete(located_object)
                        qry_session.commit()
                    finally:
                        qry_session.close()

                    try:
                        located_object.after_delete(request, required_minimum_access_level, id_to_find)
                    except:
                        pass

                    return "OK", 200
        else:
            return "This action is not allowed", 403

    @staticmethod
    def clone_sqlalchemy_object(old, new):
        for key in old.__table__.columns.keys():
            setattr(new, key, getattr(old, key))

    @staticmethod
    def clone_session(company_id, oldid, newid, newsessiontype, add_stamp):
        oldid = uuid.UUID(str(oldid))
        newid = uuid.UUID(str(newid))
        with ITSRestAPIDB.session_scope(company_id) as qry_session:
            located_session = qry_session.query(ITSRestAPIORMExtensions.ClientSession).filter(
                ITSRestAPIORMExtensions.ClientSession.ID == oldid).first()

            new_session = ITSRestAPIORMExtensions.ClientSession()
            ORMExtendedFunctions.clone_sqlalchemy_object(located_session,new_session)
            new_session.ID = newid
            new_session.SessionType = newsessiontype
            if located_session.GroupSessionID != uuid.UUID('00000000-0000-0000-0000-000000000000'):
                new_session.GroupSessionID = located_session.GroupSessionID
            else:
                new_session.GroupSessionID = oldid
            if add_stamp:
                new_session.Description = new_session.Description + add_stamp
            qry_session.add(new_session)

            located_tests = qry_session.query(ITSRestAPIORMExtensions.ClientSessionTest).filter(
                ITSRestAPIORMExtensions.ClientSessionTest.SessionID == oldid)
            for test in located_tests:
                new_test = ITSRestAPIORMExtensions.ClientSessionTest()
                ORMExtendedFunctions.clone_sqlalchemy_object(test, new_test)
                new_test.ID = uuid.uuid4()
                new_test.SessionID = newid
                qry_session.add(new_test)

    @staticmethod
    def delete_session(request, company_id, sessionid, excluded_status_filter = [], included_session_types = []):
        # get the person id for this session first
        with ITSRestAPIDB.session_scope(company_id) as qry_session:
            sess = qry_session.query(ITSRestAPIORMExtensions.ClientSession).filter(
                ITSRestAPIORMExtensions.ClientSession.ID == sessionid).first()

            if sess is not None:
                if (excluded_status_filter.__len__() == 0) or ((sess.Status not in excluded_status_filter) and (sess.SessionType in included_session_types)):
                    # then delete it
                    if (request is not None):
                        to_return = ITSRestAPIORMExtensions.ClientSession().delete_single_object(request,
                                                                                             ITR_minimum_access_levels.regular_office_user,
                                                                                             sessionid)
                    else:
                        to_return = []
                        qry_session.delete(sess)
                        app_log.info('Public session deleted %s %s', str(sess.ID), sess.Description)

                    ORMExtendedFunctions.session_post_trigger_delete(sessionid, company_id, sess.PersonID)

                    return to_return
                else:
                    return "[]"
            else:
                return "[]"

    @staticmethod
    def session_post_trigger_delete(session_id, company_id, id_of_user):
        ORMExtendedFunctions.remove_unnecessary_user_logins(company_id, id_of_user, session_deleted=True)
        # remove linked stored reports
        with ITSRestAPIDB.session_scope(company_id) as clientsession:
            clientsession.query(ITSRestAPIORMExtensions.ClientGeneratedReport).filter(
                ITSRestAPIORMExtensions.ClientGeneratedReport.LinkedObjectID == session_id
            ).delete()
            clientsession.query(ITSRestAPIORMExtensions.ClientAuditLog).filter(
                ITSRestAPIORMExtensions.ClientAuditLog.SessionID == session_id
            ).delete()


    @staticmethod
    def person_session_counts(clientsession, id_of_user):
        # CHG-001 (decision 62, §4.3d): (open, active, all) sessions of a person. Open = active and Status < 30.
        base = clientsession.query(ITSRestAPIORMExtensions.ClientSession).filter(
            ITSRestAPIORMExtensions.ClientSession.PersonID == id_of_user)
        open_sessions = base.filter(ITSRestAPIORMExtensions.ClientSession.Active).filter(
            ITSRestAPIORMExtensions.ClientSession.Status < 30).count()
        active_sessions = base.filter(ITSRestAPIORMExtensions.ClientSession.Active).count()
        return open_sessions, active_sessions, base.count()

    @staticmethod
    def remove_unnecessary_user_logins(company_id, id_of_user, session_deleted=False, keep_login_while_active=False):
        # CHG-001 (decision 62, §4.3d), three tiers:
        # - an open session: the login is kept;
        # - no open session, but an active (finished) session: the login is removed, the person stays active;
        # - no active session: the login is removed and the person is archived (as before);
        # - session_deleted and no session left at all: the person is deleted, unless still a group member.
        # CHG-001 (decision 72): keep_login_while_active keeps the login of the second tier. Used when the candidate
        # finishes a session: the test screen still needs the login for the end report and the MailTo mail; the
        # login is removed at the candidate's logout (/logout) instead.
        delete_person = False
        with ITSRestAPIDB.session_scope(company_id) as clientsession:
            with ITSRestAPIDB.session_scope("") as mastersession:
                open_sessions, active_sessions, all_sessions = ORMExtendedFunctions.person_session_counts(clientsession, id_of_user)
                if open_sessions == 0 and (active_sessions == 0 or not keep_login_while_active):
                    # no tests to take for this person any more, remove the login (never the login of a consultant)
                    mastersession.query(ITSRestAPIORMExtensions.SecurityUser).filter(
                        ITSRestAPIORMExtensions.SecurityUser.ID == id_of_user).filter(
                        ITSRestAPIORMExtensions.SecurityUser.IsOfficeUser == False).delete()

                    if active_sessions == 0:
                        person = clientsession.query(ITSRestAPIORMExtensions.ClientPerson).filter(
                            ITSRestAPIORMExtensions.ClientPerson.ID == id_of_user).first()
                        if person is not None:
                            person.Active = False
                            group_member = clientsession.query(ITSRestAPIORMExtensions.ClientGroupMember).filter(
                                ITSRestAPIORMExtensions.ClientGroupMember.PersonID == id_of_user).count() > 0
                            delete_person = session_deleted and all_sessions == 0 and not group_member
        if delete_person:
            # the same as /persons/<id> DELETE for a person without sessions
            with ITSRestAPIDB.session_scope(company_id) as clientsession:
                clientsession.query(ITSRestAPIORMExtensions.ClientSessionTest).filter(
                    ITSRestAPIORMExtensions.ClientSessionTest.PersID == id_of_user).delete()
                clientsession.query(ITSRestAPIORMExtensions.ClientPerson).filter(
                    ITSRestAPIORMExtensions.ClientPerson.ID == id_of_user).delete()
            app_log.info('Person %s of company %s deleted with its last session', id_of_user, company_id)

    @staticmethod
    def company_allows_public_sessions(company_id):
        # CHG-001 (decision 23): the organisation's right to public sessions, read from the master database
        with ITSRestAPIDB.session_scope("") as mastersession:
            company = mastersession.query(ITSRestAPIORMExtensions.SecurityCompany).filter(
                ITSRestAPIORMExtensions.SecurityCompany.ID == company_id).first()
            return company is not None and bool(company.AllowPublicSessions)

    # CHG-001 (decision 61, §4.3c): session types a candidate takes; group records and public sessions are not counted
    open_session_counted_types = [0, 3, 1001, 1002, 1003]

    @staticmethod
    def open_sessions_limit_reached(company_id):
        """Returns (limit_reached, max_open_sessions). MaxOpenSessions 0 or less means no limit."""
        with ITSRestAPIDB.session_scope("") as mastersession:
            company = mastersession.query(ITSRestAPIORMExtensions.SecurityCompany).filter(
                ITSRestAPIORMExtensions.SecurityCompany.ID == company_id).first()
            max_open = 0 if company is None else int(company.MaxOpenSessions or 0)
        if max_open <= 0:
            return False, max_open
        with ITSRestAPIDB.session_scope(company_id) as clientsession:
            open_count = clientsession.query(ITSRestAPIORMExtensions.ClientSession).filter(
                ITSRestAPIORMExtensions.ClientSession.Active == True).filter(
                ITSRestAPIORMExtensions.ClientSession.Status < 30).filter(
                ITSRestAPIORMExtensions.ClientSession.SessionType.in_(ORMExtendedFunctions.open_session_counted_types)).count()
        return open_count >= max_open, max_open

    @staticmethod
    def remove_unused_user_logins(company_id):
        with ITSRestAPIDB.session_scope(company_id) as clientsession:
            with ITSRestAPIDB.session_scope("") as mastersession:
                # loop through all candidate users
                all_users = clientsession.query(ITSRestAPIORMExtensions.ClientPerson).all()
                for user in all_users:
                    id_of_user = user.ID
                    temp_sessions = clientsession.query(ITSRestAPIORMExtensions.ClientSession).filter(
                        ITSRestAPIORMExtensions.ClientSession.PersonID == id_of_user).count()
                    temp_session_tests = clientsession.query(ITSRestAPIORMExtensions.ClientSessionTest).filter(
                        ITSRestAPIORMExtensions.ClientSessionTest.PersID == id_of_user).count()
                    if temp_session_tests == 0 and temp_sessions == 0:
                        # no tests to take for this person any more, remove the login
                        mastersession.query(ITSRestAPIORMExtensions.SecurityUser).filter(
                            ITSRestAPIORMExtensions.SecurityUser.ID == id_of_user).delete()

                        person = clientsession.query(ITSRestAPIORMExtensions.ClientPerson).filter(
                            ITSRestAPIORMExtensions.ClientPerson.ID == id_of_user).delete()

    # reactivate archived login ITSEncrypt.decrypt_string(user_found.Password)
    def reactivate_archived_user_logins(company_id, id_of_user):
        # CHG-001 (decision 62, §4.3d): the same tiers as remove_unnecessary_user_logins. An active session makes the
        # person active again; only an open session (active, Status < 30) brings the login back when it is gone.
        with ITSRestAPIDB.session_scope(company_id) as clientsession:
            open_sessions, active_sessions, all_sessions = ORMExtendedFunctions.person_session_counts(clientsession, id_of_user)
            if active_sessions > 0:
                person = clientsession.query(ITSRestAPIORMExtensions.ClientPerson).filter(
                    ITSRestAPIORMExtensions.ClientPerson.ID == id_of_user).first()
                if person is not None:
                    person.Active = True

                    if open_sessions > 0:
                        with ITSRestAPIDB.session_scope("") as mastersession:
                            login_exists = mastersession.query(ITSRestAPIORMExtensions.SecurityUser).filter(
                                ITSRestAPIORMExtensions.SecurityUser.ID == id_of_user).count() > 0
                        if not login_exists:
                            try:
                                password = ITSEncrypt.decrypt_string(person.Password)
                            except Exception:
                                password = ""
                            ITSRestAPILogin.create_or_update_testrun_user(id_of_user, company_id, person.EMail, password,
                                                          True, False)
