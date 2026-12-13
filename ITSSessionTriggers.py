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
import json
from flask import Flask, jsonify, request, url_for, render_template
from datetime import datetime, timezone, timedelta, date

import ITSRestAPILogin
import ITSMailer
import ITSRestAPIORMExtensions
import ITSRestAPIORM
import ITSRestAPIDB
import ITSRestAPISettings
import ITSJsonify
from ITSRestAPIORMExtendedFunctions import *
import ITSTranslate
import ITSHelpers

def sessionTestPostTrigger(company_id, id_of_user, identity, langcode, app_instance_path, known_state=None, credit_usage_source=""):
    # CHG-001: credit_usage_source (for example "External API ScoreTest") is put in front of the session name of the
    # credit usage records, so the credit usage list shows that the credits were used by an external API call
    # known_state: optional dict with Status, CurrentPage, SessionID and TestID of the session test as it was
    # just saved by the caller. For a test that is not finished (Status < 30) only these four fields are used
    # (for the audit trail), so the record does not have to be read again on every saved screen.
    # In all other cases the record is read from the database, as before.
    json_obj = None
    if known_state is not None:
        try:
            if int(known_state["Status"]) < 30:
                json_obj = known_state
        except:
            json_obj = None
    if json_obj is None:
        temp_test = ITSRestAPIORMExtensions.ClientSessionTest().return_single_object(request,
                                                                                     ITR_minimum_access_levels.for_all,
                                                                                     identity)
        json_obj = json.loads(temp_test.data)

    if int(json_obj["Status"]) >= 30:
        # save as anonymous data
        temp_dict = json_obj["Results"]
        for toplevelitem in temp_dict:
            try:
                for secondlevelitem in temp_dict[toplevelitem]:
                    for thirdlevelitem in temp_dict[toplevelitem][secondlevelitem]:
                        if thirdlevelitem == "Anonimise":
                            try:
                                if temp_dict[toplevelitem][secondlevelitem][thirdlevelitem]:
                                    json_obj["Results"][toplevelitem][secondlevelitem]["Value"] = "*ANONIMISED*"
                            except:
                                pass
            except:
                pass

        # save to the central server system
        # get the person, session, group and test data
        temp_person = ITSRestAPIORMExtensions.ClientPerson().return_single_object(request,
                                                                                  ITR_minimum_access_levels.for_all,
                                                                                  json_obj['PersID'])
        temp_session = ITSRestAPIORMExtensions.ClientSession().return_single_object(request,
                                                                                    ITR_minimum_access_levels.for_all,
                                                                                    json_obj['SessionID'])
        json_person_obj = json.loads(temp_person.data)
        json_session_obj = json.loads(temp_session.data)

        with ITSRestAPIDB.session_scope(company_id) as qry_session:
            with ITSRestAPIDB.session_scope("") as qry_session_master:
                # first save an audit trail record
                new_audit_trail = ITSRestAPIORMExtensions.ClientAuditLog()
                new_audit_trail.ID = uuid.uuid4()
                new_audit_trail.ObjectID = identity
                new_audit_trail.SessionID = str(json_obj["SessionID"])
                new_audit_trail.CompanyID = company_id
                new_audit_trail.UserID = id_of_user
                new_audit_trail.ObjectType = 2  # 2 = sessiontest
                new_audit_trail.OldData = str(json_obj["Results"])
                new_audit_trail.NewData = '{ "CurrentPage": ' + str(json_obj["CurrentPage"]) + ', "TestID" : "' + str(
                    json_obj["TestID"]) + '" }'
                new_audit_trail.AuditMessage = "Session test finished or viewed for test %%TestID%% at page %%CurrentPage%%"
                new_audit_trail.MessageID = 3  # 3 = sessiontest finished
                new_audit_trail.CreateDate = datetime.now(timezone.utc)
                qry_session.add(new_audit_trail)

                # get the test definition
                temp_testdef = qry_session.query(ITSRestAPIORMExtensions.Test).filter(
                    ITSRestAPIORMExtensions.Test.ID == json_obj['TestID']).first()
                if temp_testdef is None:
                    temp_testdef = qry_session_master.query(ITSRestAPIORMExtensions.Test).filter(
                        ITSRestAPIORMExtensions.Test.ID == json_obj['TestID']).first()
                temp_company = qry_session_master.query(ITSRestAPIORMExtensions.SecurityCompany).filter(
                    ITSRestAPIORMExtensions.SecurityCompany.ID == company_id).first()

                json_group_obj = ""
                temp_group = {}
                tempPersonData = {}

                # console test program to get to for example the anonimise flag
                # app = Flask(__name__, instance_relative_config=True)
                # app.app_context()
                # qry_session = sessionmaker(bind=ITSRestAPIDB.get_db_engine_connection_client('015e1e32-4377-4a10-8312-4d4be357cc3c', False))()
                # temp_object = qry_session.query(ITSRestAPIORMExtensions.ClientSessionTest).filter(ITSRestAPIORMExtensions.ClientSessionTest.SessionID == '5834452d-c4e8-4d53-a701-c9cc6bca96c5').first()
                # temp_dict = json.loads(temp_object.Results) # of json_obj["Results"]
                # temp_dict['Question1']['Antwoord']['Anonimise']
                # for toplevelitem in temp_dict:
                #    for secondlevelitem in temp_dict[toplevelitem]:
                #        for thirdlevelitem in temp_dict[toplevelitem][secondlevelitem]:
                #            if thirdlevelitem == "Anonimise":
                #                try:
                #                    print(temp_dict[toplevelitem][secondlevelitem][thirdlevelitem])
                #                    if temp_dict[toplevelitem][secondlevelitem][thirdlevelitem]:
                #                     print(toplevelitem, secondlevelitem, thirdlevelitem,
                #                          temp_dict[toplevelitem][secondlevelitem]["Value"])
                #                     temp_dict[toplevelitem][secondlevelitem]["Value"] = "*ANONIMISED*"
                #                except:
                #                    pass

                if json_session_obj['GroupSessionID'] != '00000000-0000-0000-0000-000000000000':
                    try:
                        temp_group = ITSRestAPIORMExtensions.ClientSession().return_single_object(request,
                                                                                                  ITR_minimum_access_levels.for_all,
                                                                                                  json_session_obj[
                                                                                                      'GroupSessionID'])
                        json_group_obj = json.loads(temp_group.data)
                        json_group_obj['PluginData'] = ""
                    except:
                        pass

                # check if a data gathering id for this test is already present
                with ITSRestAPIDB.session_scope("") as qry_session:
                    # save to the local master database
                    data_gathering = qry_session.query(ITSRestAPIORMExtensions.SecurityDataGathering).filter(
                        ITSRestAPIORMExtensions.SecurityDataGathering.SessionID == json_obj['SessionID']).filter(
                        ITSRestAPIORMExtensions.SecurityDataGathering.TestID == json_obj['TestID']).first()
                    if data_gathering == None:
                        data_gathering = ITSRestAPIORMExtensions.SecurityDataGathering()
                        data_gathering.ID = uuid.uuid4()
                    data_gathering.CompanyID = company_id
                    data_gathering.SessionID = json_obj['SessionID']
                    data_gathering.TestID = json_obj['TestID']
                    tempPersonData['Sex'] = json_person_obj['Sex']
                    tempPersonData['DateOfLastTest'] = json_person_obj['DateOfLastTest']
                    tempPersonData['BirthDate'] = json_person_obj['BirthDate']
                    tempPersonData['Age'] = json_person_obj['Age']
                    tempPersonData['UserDefinedFields'] = json_person_obj['UserDefinedFields']
                    data_gathering.PersonData = json.dumps(tempPersonData)
                    data_gathering.PluginData = "{}"
                    data_gathering.GroupData = json.dumps(json_group_obj)
                    data_gathering.SessionData = json.dumps(json_session_obj)
                    data_gathering.TestData = json.dumps(json_obj)

                    data_gathering.SessionDescription = json_session_obj['Description']
                    data_gathering.TestDescription = temp_testdef.Description
                    data_gathering.CompanyDescription = temp_company.CompanyName
                    try:
                        data_gathering.GroupDescription = json_group_obj['Description']
                    except:
                        pass
                    data_gathering.SessionEndData = json_session_obj['EndedAt']

                    qry_session.add(data_gathering)

                with ITSRestAPIDB.session_scope(company_id) as qry_session:
                    # save to the local master database
                    data_gathering = qry_session.query(ITSRestAPIORMExtensions.SecurityDataGathering).filter(
                        ITSRestAPIORMExtensions.SecurityDataGathering.SessionID == json_obj['SessionID']).filter(
                        ITSRestAPIORMExtensions.SecurityDataGathering.TestID == json_obj['TestID']).first()
                    if data_gathering == None:
                        data_gathering = ITSRestAPIORMExtensions.SecurityDataGathering()
                        data_gathering.ID = uuid.uuid4()
                    data_gathering.CompanyID = company_id
                    data_gathering.SessionID = json_obj['SessionID']
                    data_gathering.TestID = json_obj['TestID']
                    tempPersonData['Sex'] = json_person_obj['Sex']
                    tempPersonData['DateOfLastTest'] = json_person_obj['DateOfLastTest']
                    tempPersonData['BirthDate'] = json_person_obj['BirthDate']
                    tempPersonData['Age'] = json_person_obj['Age']
                    tempPersonData['UserDefinedFields'] = json_person_obj['UserDefinedFields']
                    data_gathering.PersonData = json.dumps(tempPersonData)
                    data_gathering.PluginData = "{}"
                    data_gathering.GroupData = json.dumps(json_group_obj)
                    data_gathering.SessionData = json.dumps(json_session_obj)
                    data_gathering.TestData = json.dumps(json_obj)

                    data_gathering.SessionDescription = json_session_obj['Description']
                    data_gathering.TestDescription = temp_testdef.Description
                    data_gathering.CompanyDescription = temp_company.CompanyName
                    try:
                        data_gathering.GroupDescription = json_group_obj['Description']
                    except:
                        pass
                    data_gathering.SessionEndData = json_session_obj['EndedAt']

                    qry_session.add(data_gathering)

                # now save to the central server using a json call
                tempPersonData['UserDefinedFields'] = ""
                data_gathering.PersonData = json.dumps(tempPersonData)
                # to do

        # invoice the test
        if int(json_obj["Status"]) == 30:
            billed_now = False
            with ITSRestAPIDB.session_scope("") as mastersession:
                with ITSRestAPIDB.session_scope(company_id) as clientsession:
                    # loop through all tests
                    invoicing_ok = False
                    creditunits_low = False
                    totalCosts = 0
                    clientsessiontest = clientsession.query(ITSRestAPIORMExtensions.ClientSessionTest).filter(
                        ITSRestAPIORMExtensions.ClientSessionTest.ID == json_obj["ID"]).first()

                    if not clientsessiontest.Billed:
                        # if this is a system local test then invoice the test in credit units
                        localtest = clientsession.query(ITSRestAPIORMExtensions.Test).filter(
                            ITSRestAPIORMExtensions.Test.ID == clientsessiontest.TestID).first()
                        if localtest == None:
                            localtest = mastersession.query(ITSRestAPIORMExtensions.Test).filter(
                                ITSRestAPIORMExtensions.Test.ID == clientsessiontest.TestID).first()
                        if localtest != None:
                            # start with the default costs for this test
                            totalCosts = localtest.Costs
                            localcompany = mastersession.query(ITSRestAPIORMExtensions.SecurityCompany).filter(
                                ITSRestAPIORMExtensions.SecurityCompany.ID == company_id).first()

                            # check if this company has an alternative cost for this test
                            try:
                                invoice_data = json.loads(localcompany.PluginData)
                                if invoice_data['Invoicing'][localtest.InvoiceCode].strip() != "":
                                    totalCosts = int(invoice_data['Invoicing'][localtest.InvoiceCode].strip())
                            except:
                                pass

                            # take the company discount and costs per test into account
                            if localcompany.CostsPerTestInUnits > 0:
                                totalCosts = totalCosts + localcompany.CostsPerTestInUnits
                            if localcompany.TestTakingDiscount > 0:
                                if localcompany.TestTakingDiscount > 100:
                                    localcompany.TestTakingDiscount = 100
                                totalCosts = int(totalCosts * (localcompany.TestTakingDiscount / 100))
                            if totalCosts < 0:
                                totalCosts = 0

                            # check if the current user has a personal credit pool
                            consultant = clientsession.query(ITSRestAPIORMExtensions.SecurityUser).filter(
                                ITSRestAPIORMExtensions.SecurityUser.ID == json_session_obj['ManagedByUserID']).first()

                            # check if we need invoicing
                            invoicing_ok = localtest.Costs == 0
                            if not invoicing_ok:
                                invoicing_ok = localcompany.TestTakingDiscount == 100
                            consultantHasPersonalCreditPool = False
                            if not invoicing_ok:
                                invoicing_ok = localcompany.CurrentCreditLevel > 0
                                # in principle this should be >= TotalCosts. But we give the customer a little headroom to view the last test
                                try:
                                    consultantHasPersonalCreditPool = consultant.HasPersonalCreditPool
                                    if consultant.HasPersonalCreditPool:
                                        invoicing_ok = consultant.CurrentPersonalCreditLevel > 0
                                except:
                                    pass
                            if not invoicing_ok and not consultantHasPersonalCreditPool:
                                invoicing_ok = localcompany.AllowNegativeCredits
                            if invoicing_ok and totalCosts > 0:
                                # create the records for invoice logging
                                if localtest.InvoiceCode == "" or localtest.InvoiceCode is None:
                                    localtest.InvoiceCode = localtest.TestName
                                newinvoicelog = ITSRestAPIORMExtensions.SecurityCreditUsage()
                                newinvoicelog.ID = uuid.uuid4()
                                newinvoicelog.UserID = id_of_user
                                newinvoicelog.CompanyID = company_id
                                newinvoicelog.InvoiceCode = localtest.InvoiceCode
                                newinvoicelog.OriginalTicks = localtest.Costs
                                newinvoicelog.DiscountedTicks = localtest.Costs - totalCosts
                                newinvoicelog.TotalTicks = totalCosts
                                newinvoicelog.UsageDateTime = datetime.now(timezone.utc)
                                newinvoicelog.SessionID = json_session_obj["ID"]
                                credit_usage_session_name = str(json_session_obj["Description"] or "")
                                if credit_usage_source != "":
                                    credit_usage_session_name = (credit_usage_source + ": " + credit_usage_session_name)[:200]
                                newinvoicelog.SessionName = credit_usage_session_name
                                newinvoicelog.UserName = json_person_obj["EMail"]
                                newinvoicelogM = ITSRestAPIORMExtensions.SecurityCreditUsage()
                                newinvoicelogM.ID = uuid.uuid4()
                                newinvoicelogM.UserID = id_of_user
                                newinvoicelogM.CompanyID = company_id
                                newinvoicelogM.InvoiceCode = localtest.InvoiceCode
                                newinvoicelogM.OriginalTicks = localtest.Costs
                                newinvoicelogM.DiscountedTicks = localtest.Costs - totalCosts
                                newinvoicelogM.TotalTicks = totalCosts
                                newinvoicelogM.UsageDateTime = datetime.now(timezone.utc)
                                newinvoicelogM.SessionID = json_session_obj["ID"]
                                newinvoicelogM.SessionName = credit_usage_session_name
                                newinvoicelogM.UserName = "*ANONIMISED*"

                                # store in master and client db in case client messes it up by hand
                                clientsession.add(newinvoicelog)
                                mastersession.add(newinvoicelogM)

                                # now execute the query to deduct the CurrentCreditLevel directly in the database (avoiding concurrency issues)
                                with ITSRestAPIDB.get_db_engine_connection_master().engine.begin() as masterengine:
                                    qryCredit = 'UPDATE "SecurityCompanies" SET "CurrentCreditLevel" = "CurrentCreditLevel" - ' + str(
                                        totalCosts) + ' where "ID" = \'' + str(company_id) + '\' '
                                    masterengine.exec_driver_sql(qryCredit)
                                app_log.info('Invoicing credits %s', qryCredit)
                                # and deduct if from the personal credit pool
                                try:
                                    if consultant.HasPersonalCreditPool:
                                        consultant.CurrentPersonalCreditLevel = consultant.CurrentPersonalCreditLevel - totalCosts
                                        app_log.info('Invoicing credits %s from personal credit pool of %s', qryCredit,
                                                     consultant.Email)
                                except:
                                    pass

                                # check if we need to send a credits low email later
                                if not creditunits_low:
                                    creditunits_low = localcompany.CurrentCreditLevel > localcompany.LowCreditWarningLevel and (
                                                localcompany.CurrentCreditLevel - totalCosts <= localcompany.LowCreditWarningLevel)

                            if invoicing_ok:
                                clientsessiontest.Billed = True
                                billed_now = True

                    # if this is a commercial test then invoice in currency using the invoice server
                    # TO DO

                # score and norm the test if invoicing was successfull
                # this is done on the client. For commercial tests the complete definition is downloaded from the suppliers server.
                # please note that during test taking this information is NOT available as an option to prevent disclosing test details to the candidates
                # this means that tests and reports CANNOT be included in the session ready mail.

                # if credit units are low send the out of credits mail
                if creditunits_low:
                    this_company = mastersession.query(ITSRestAPIORMExtensions.SecurityCompany).filter(
                        ITSRestAPIORMExtensions.SecurityCompany.ID == company_id).first()

                    translatedSubject = ITSTranslate.get_translation_if_needed_from_file(langcode,
                                                                                         'OutOfCreditsMail.Subject',
                                                                                         'You are almost out of credits (%s left)',
                                                                                         app_instance_path, True)
                    translatedMail = ITSTranslate.get_translation_if_needed_from_file(langcode,
                                                                                      'OutOfCreditsMail.Body',
                                                                                      'The credit level has gone below the credit warning level that you have indicated. Please add more credits to your system.',
                                                                                      app_instance_path, True)

                    ITSMailer.send_mail(company_id, translatedSubject % this_company.CurrentCreditLevel,
                                        translatedMail,
                                        this_company.ContactEMail, consultant_id=id_of_user)

            # CHG-001: a later billing (office or RetrieveSession) can make a finished session complete
            if billed_now:
                session_callback_if_due(company_id, json_obj["SessionID"])
    else:
        with ITSRestAPIDB.session_scope(company_id) as qry_session:
            # always save an audit trail record
            new_audit_trail = ITSRestAPIORMExtensions.ClientAuditLog()
            new_audit_trail.ID = uuid.uuid4()
            new_audit_trail.ObjectID = identity
            new_audit_trail.SessionID = str(json_obj["SessionID"])
            new_audit_trail.CompanyID = company_id
            new_audit_trail.UserID = id_of_user
            new_audit_trail.ObjectType = 2  # 2 = sessiontest
            new_audit_trail.OldData = ""
            new_audit_trail.NewData = '{ "CurrentPage": ' + str(json_obj["CurrentPage"]) + ', "TestID" : "' + str(
                json_obj["TestID"]) + '" }'
            new_audit_trail.AuditMessage = "Session test updated for test %%TestID%% for page %%CurrentPage%%"
            new_audit_trail.MessageID = 2  # 2 = sessiontest updated
            new_audit_trail.CreateDate = datetime.now(timezone.utc)
            qry_session.add(new_audit_trail)

def sessionPostTrigger(company_id, id_of_user, identity, data_dict, request, langcode, app_instance_path):
    # send the end session e-mail
    if int(data_dict["Status"]) == 30:
        with ITSRestAPIDB.session_scope(company_id) as clientsession:
            temp_session = clientsession.query(ITSRestAPIORMExtensions.ClientSession).filter(
                ITSRestAPIORMExtensions.ClientSession.ID == data_dict["ID"]).first()

            temp_session.Status = 31

            url_to_click = request.url_root
            url_to_click = url_to_click.split("api/")[0] + "default.htm"

            translatedSubject = ITSTranslate.get_translation_if_needed_from_file(langcode,
                                                                                 'SessionReadyMail.Subject',
                                                                                 'Session %s is ready for reporting',
                                                                                 app_instance_path, True)
            translatedMail = ITSTranslate.get_translation_if_needed_from_file(langcode, 'SessionReadyMail.Body',
                                                                              "The following session has completed : \r\n%s" + "\r\n\r\n",
                                                                              app_instance_path, True)
            if translatedSubject is None:
                translatedSubject = "Session %s is ready for reporting"
            if translatedMail is None:
                translatedMail = "The following session has completed : \r\n\r\n%s"

            if (temp_session.SessionType != 1 or temp_session.EMailNotificationAdresses != '') and temp_session.Active:
                ITSMailer.send_mail(company_id, translatedSubject % temp_session.Description,
                                translatedMail % temp_session.Description +
                                "\r\n\r\n%s" % url_to_click,
                                temp_session.EMailNotificationAdresses, session_id=data_dict["ID"], consultant_id=id_of_user)

            # CHG-001 (decision 72): the candidate just finished; the login goes at logout, after the end report
            ORMExtendedFunctions.remove_unnecessary_user_logins(company_id, temp_session.PersonID,
                                                                keep_login_while_active=True)

            # Save an audit trail record
            new_audit_trail = ITSRestAPIORMExtensions.ClientAuditLog()
            new_audit_trail.ID = uuid.uuid4()
            new_audit_trail.ObjectID = identity
            new_audit_trail.SessionID = identity
            new_audit_trail.CompanyID = company_id
            new_audit_trail.UserID = id_of_user
            new_audit_trail.ObjectType = 1  # 1 = session
            new_audit_trail.OldData = ""
            new_audit_trail.NewData = '{ "SessionStatus": ' + str(temp_session.Status) + '}'
            new_audit_trail.AuditMessage = "Session updated to status %%SessionStatus%%"
            new_audit_trail.MessageID = 1  # 1 = session updated
            new_audit_trail.CreateDate = datetime.now(timezone.utc)
            clientsession.add(new_audit_trail)

        # CHG-001: after the transaction above is committed (status 31), so the callback sees the saved session
        session_callback_if_due(company_id, identity)

    else:
        with ITSRestAPIDB.session_scope(company_id) as qry_session:
            sess = qry_session.query(ITSRestAPIORMExtensions.ClientSession).filter(
                ITSRestAPIORMExtensions.ClientSession.ID == identity).first()

            # Save an audit trail record
            new_audit_trail = ITSRestAPIORMExtensions.ClientAuditLog()
            new_audit_trail.ID = uuid.uuid4()
            new_audit_trail.ObjectID = identity
            new_audit_trail.SessionID = identity
            new_audit_trail.CompanyID = company_id
            new_audit_trail.UserID = id_of_user
            new_audit_trail.ObjectType = 1  # 1 = session
            new_audit_trail.OldData = ""
            new_audit_trail.NewData = '{ "SessionStatus": ' + str(sess.Status) + '}'
            new_audit_trail.AuditMessage = "Session updated to status %%SessionStatus%%"
            new_audit_trail.MessageID = 1  # 1 = session updated
            new_audit_trail.CreateDate = datetime.now(timezone.utc)
            qry_session.add(new_audit_trail)

            session_person = sess.PersonID if sess else None
            session_open = bool(sess) and sess.Active and int(sess.Status) < 30

        # CHG-001 (decision 62): a session that is open again (restart, new session) gets its candidate login back;
        # otherwise the clean-up as before. Outside the transaction above, which still holds the session row.
        if session_person is not None:
            if session_open:
                ORMExtendedFunctions.reactivate_archived_user_logins(company_id, session_person)
            else:
                ORMExtendedFunctions.remove_unnecessary_user_logins(company_id, session_person)

        # CHG-001: a later save of a finished session; sends the callback again after CallbackResult was emptied
        session_callback_if_due(company_id, identity)

# CHG-001 (§4.4c, decisions 38-44, 60, 64, 65): one HTTP GET on the CallbackURL of the organisation when a session is
# finished and every session test is billed. Inline, no thread or timer, at most 3 seconds in total, no retry.
CALLBACK_TIMEOUT_SECONDS = 3
CALLBACK_CONTAINER_SESSION_TYPES = (100, 1000, 200, 1200)

def session_callback_if_due(company_id, session_id):
    try:
        with ITSRestAPIDB.session_scope("") as mastersession:
            company = mastersession.query(ITSRestAPIORMExtensions.SecurityCompany).filter(
                ITSRestAPIORMExtensions.SecurityCompany.ID == company_id).first()
            callback_url = "" if company is None else str(company.CallbackURL or "").strip()
        if callback_url == "":
            return

        # claim the callback: CallbackResult is written before the request is sent, so it is never sent twice;
        # RetrievedAt and RetrievedHtmlAt are emptied in the same save, so the results can be fetched right after the callback
        started = datetime.now()
        engine = ITSRestAPIDB.get_db_engine_connection_client(company_id, False)
        with engine.begin() as conn:
            claimed = conn.exec_driver_sql(
                'update "ClientSessions" set "CallbackResult" = %(result)s, "RetrievedAt" = null, "RetrievedHtmlAt" = null '
                'where "ID" = %(id)s and "CallbackResult" = \'\' and "Status" >= 30 '
                'and "SessionType" not in (100, 1000, 200, 1200) '
                'and not exists (select 1 from "ClientSessionTests" where "SessionID" = %(id)s and not "Billed") '
                'returning "ID"',
                dict(id=str(session_id), result=started.isoformat(timespec='seconds') + " calling")).first()
        if claimed is None:
            return

        result = call_callback_url(callback_url, str(session_id), started)
        with engine.begin() as conn:
            conn.exec_driver_sql('update "ClientSessions" set "CallbackResult" = %(result)s where "ID" = %(id)s',
                                 dict(id=str(session_id), result=started.isoformat(timespec='seconds') + " " + result))
        app_log.info('Callback for session %s of company %s: %s', session_id, company_id, result)
    except Exception as e:
        app_log.error('Callback for session %s of company %s could not be made: %s', session_id, company_id, str(e))

def call_callback_url(callback_url, session_id, started):
    import http.client
    import socket
    import time
    import urllib.parse
    deadline = time.monotonic() + CALLBACK_TIMEOUT_SECONDS
    connected = False
    conn = None
    try:
        parts = urllib.parse.urlsplit(callback_url)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            return "failed: not a valid http or https URL"
        path = parts.path if parts.path != "" else "/"
        query = parts.query + ("&" if parts.query != "" else "") + "SessionID=" + urllib.parse.quote(session_id)
        connection_class = http.client.HTTPSConnection if parts.scheme == "https" else http.client.HTTPConnection
        conn = connection_class(parts.hostname, parts.port, timeout=CALLBACK_TIMEOUT_SECONDS)
        conn.connect()
        connected = True
        conn.sock.settimeout(max(0.1, deadline - time.monotonic()))
        conn.request("GET", path + "?" + query, headers={"User-Agent": "ITR callback"})
        conn.sock.settimeout(max(0.1, deadline - time.monotonic()))
        # redirects are not followed: the status of the first answer is stored
        response = conn.getresponse()
        return "HTTP " + str(response.status)
    except (socket.timeout, TimeoutError):
        if connected:
            return "delivered, no answer within " + str(CALLBACK_TIMEOUT_SECONDS) + " s"
        return "failed: no connection within " + str(CALLBACK_TIMEOUT_SECONDS) + " s"
    except Exception as e:
        return "failed: " + (type(e).__name__ + " " + str(e))[:150]
    finally:
        try:
            if conn is not None:
                conn.close()
        except Exception:
            pass
