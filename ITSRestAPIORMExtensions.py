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

# if you want to extend the ITSRestAPIORM classes please do so here ...
# for all ORM objects the concurrency strategy is 'last write wins!'
import ITSRestAPIORM
import ITSRestAPIDB
import ITSRestAPILogin
import ITSRestAPIORMExtendedFunctions
import ITSXMLConversionSupport
from flask import jsonify
from enum import Enum

from sqlalchemy import *
from sqlalchemy.orm import *
import json
from xml.etree import ElementTree
import optparse

class ITR_master_db_accessible(Enum):
    for_all_users = 1
    for_all_regular_office_users = 2
    for_master_users = 3
    for_nobody = 4

class ClientAuditLog(ITSRestAPIORM.ClientAuditLog, ITSRestAPIORMExtendedFunctions.ORMExtendedFunctions):
    # add additional fields
    identity_field = "ID"
    default_order_by_field = "CreateDate"
    select_fields = {"ID"
        , "ObjectID"
        , "CompanyID"
        , "UserID"
        , "ObjectType"
        , "AuditMessage"
        , "MessageID"
        , "CreateDate"
        , "SessionID"
        , "NewData"}
    sort_fields = {}
    order_fields = {}
    unified_search_fields = {"ObjectType", "OldData", "NewData", "AuditMessage"}
    archive_field = {}
    user_limit_select_field = {}
    may_work_with_own_objects_field = ""
    fields_to_be_removed = {}

    # setting for access rights to master db
    master_db_accessible = ITR_master_db_accessible.for_master_users

class ClientBatteries(ITSRestAPIORM.ClientBattery, ITSRestAPIORMExtendedFunctions.ORMExtendedFunctions):
    # add additional fields
    identity_field = "ID"
    default_order_by_field = "BatteryName"
    select_fields = {"ID"
        , "BatteryName"
        , "InvoiceCode"
        , "ReportMailAdress"
        , "BatteryCosts"
        , "Active"
        , "NotifyAfterBatteryCompletes"
        , "MailReportsWhenBatteryCompletes"
        , "MailReportToCandidate"
        , "BatteryType"
        , "ManagedByUserID"}
    sort_fields = {}
    order_fields = {}
    unified_search_fields = {"BatteryName", "Description", "InvoiceCode", "ReportMailAdress", "Remarks"}
    archive_field = "Active"
    user_limit_select_field = {}
    may_work_with_own_objects_field = ""
    fields_to_be_removed = {}
    pass_through_fields = {"BatteryTests", "BatteryReports", "PluginData"}
    fields_to_be_removed = {}

    # setting for access rights to master db
    master_db_accessible = ITR_master_db_accessible.for_all_regular_office_users

class ClientEducation(ITSRestAPIORM.ClientEducation, ITSRestAPIORMExtendedFunctions.ORMExtendedFunctions):
    # add additional fields
    identity_field = "ID"
    default_order_by_field = "Name"
    select_fields = {"ID"
        , "Name"
        , "EducationGroup"
        , "Active"
        , "EducationType" }
    sort_fields = {}
    order_fields = {}
    unified_search_fields = {"Name", "EducationGroup", "Remarks"}
    archive_field = {}
    user_limit_select_field = {}
    may_work_with_own_objects_field = ""
    fields_to_be_removed = {}

    # setting for access rights to master db
    master_db_accessible = ITR_master_db_accessible.for_all_regular_office_users

class ClientGeneratedReport(ITSRestAPIORM.ClientGeneratedReport, ITSRestAPIORMExtendedFunctions.ORMExtendedFunctions):
    # add additional fields
    identity_field = "ID"
    default_order_by_field = "ReportTitle"
    select_fields = {"ID"
        , "ReportID"
        , "LinkedObjectID"
        , "ReportTitle"}
    sort_fields = {}
    order_fields = {}
    unified_search_fields = {"ReportTitle", "ReportText"}
    archive_field = {}
    user_limit_select_field = {}
    may_work_with_own_objects_field = ""
    pass_through_fields = {"PluginData"}
    fields_to_be_removed = {}

    # setting for access rights to master db
    master_db_accessible = ITR_master_db_accessible.for_nobody

class ClientGroupMember(ITSRestAPIORM.ClientGroupMember, ITSRestAPIORMExtendedFunctions.ORMExtendedFunctions):
    # add additional fields
    identity_field = "ID"
    default_order_by_field = "EMail"
    select_fields = {"ID"
        , "PersonID"
        , "Name"
        , "EMail"
        , "BirthDate"
        , "Age"}
    sort_fields = {}
    order_fields = {}
    unified_search_fields = {"Name", "EMail"}
    archive_field = {}
    user_limit_select_field = {}
    may_work_with_own_objects_field = ""
    pass_through_fields = {"PluginData"}
    fields_to_be_removed = {}

    # setting for access rights to master db
    master_db_accessible = ITR_master_db_accessible.for_nobody

class ClientGroup(ITSRestAPIORM.ClientGroup, ITSRestAPIORMExtendedFunctions.ORMExtendedFunctions):
    # add additional fields
    identity_field = "ID"
    default_order_by_field = "Description"
    select_fields = {"ID"
        , "Description"
        , "UserDefinedFields"
        , "Active"
        , "ManagedByUserID"
        , "GroupType"}
    sort_fields = {}
    order_fields = {}
    unified_search_fields = {"Description", "UserDefinedFields", "Remarks"}
    archive_field = {}
    user_limit_select_field = {}
    may_work_with_own_objects_field = "ManagedByUserID"
    pass_through_fields = {"PluginData"}
    fields_to_be_removed = {}

    # setting for access rights to master db
    master_db_accessible = ITR_master_db_accessible.for_nobody

class ClientNationality(ITSRestAPIORM.ClientNationality, ITSRestAPIORMExtendedFunctions.ORMExtendedFunctions):
    # add additional fields
    identity_field = "ID"
    default_order_by_field = "NationalityName"
    select_fields = {"ID"
        , "NationalityName"
        , "NationalityCode"
        , "Translations"
        , "NationalityType"}
    sort_fields = {}
    order_fields = {}
    unified_search_fields = {"NationalityName", "NationalityCode", "Translations", "Remarks"}
    archive_field = {}
    user_limit_select_field = {}
    may_work_with_own_objects_field = ""
    fields_to_be_removed = {}

    # setting for access rights to master db
    master_db_accessible = ITR_master_db_accessible.for_all_regular_office_users

class ClientOrganisation(ITSRestAPIORM.ClientOrganisation, ITSRestAPIORMExtendedFunctions.ORMExtendedFunctions):
    # add additional fields
    identity_field = "ID"
    default_order_by_field = "Name"
    select_fields = {"ID"
        , "Name"
        , "Address"
        , "Logo"
        , "ContactPerson"
        , "ContactPhone"
        , "ContactEMail"
        , "Active"
        , "OrganisationType"}
    sort_fields = {}
    order_fields = {}
    unified_search_fields = {"Name", "Address", "Logo", "ContactPerson", "ContactPhone", "ContactEMail", "Remarks"}
    archive_field = {}
    user_limit_select_field = {}
    may_work_with_own_objects_field = ""
    pass_through_fields = {"PluginData"}
    fields_to_be_removed = {}

    # setting for access rights to master db
    master_db_accessible = ITR_master_db_accessible.for_master_users

class ClientPerson(ITSRestAPIORM.ClientPerson, ITSRestAPIORMExtendedFunctions.ORMExtendedFunctions):
    # add additional fields
    identity_field = "ID"
    default_order_by_field = "EMail"
    select_fields = {"ID"
        , "EMail"
                     #        , "Password"  passwords can only be stored, not retrieved for reasons of safety
        , "FirstName"
        , "Initials"
        , "LastName"
        , "TitlesBefore"
        , "TitlesAfter"
        , "EducationID"
        , "UserDefinedFields"
        , "OrganisationID"
        , "NationalityID"
        , "PreferredLanguage"
        , "Sex"
        , "DateOfLastTest"
        , "BirthDate"
        , "Age"
        , "CompanyID"
        , "Active"
        , "ManagedByUserID"
        , "PersonType"}
    sort_fields = {}
    order_fields = {}
    unified_search_fields = {"EMail", "FirstName"
        , "Initials"
        , "LastName"
        , "TitlesBefore"
        , "TitlesAfter"
        , "EducationID"
        , "UserDefinedFields"
        , "PreferredLanguage"
        , "Sex"
        , "Remarks"}
    archive_field = "Active"
    user_limit_select_field = {}
    may_work_with_own_objects_field = "ManagedByUserID"

    pass_through_fields = {"PluginData"}

    fields_to_be_removed = {"Password"}

    # setting for access rights to master db
    master_db_accessible = ITR_master_db_accessible.for_nobody

class ClientSessionTest(ITSRestAPIORM.ClientSessionTest, ITSRestAPIORMExtendedFunctions.ORMExtendedFunctions):
    def before_post(self, request, required_minimum_access_level, id_to_find):
        # CHG-005 (CHG-004 item 28): ordered screen saves, only for the candidate's save
        # (POST sessionteststaking sets the flag). The row is locked with SELECT ... FOR UPDATE in the same
        # transaction that writes the post, so a second post for the same session test waits until this one
        # is committed and then compares against its result. No extra database connection is used.
        #   - a post with a Generation that is not higher than the stored one is ignored;
        #   - a finished test (Status 30 or higher) is never set back to a lower status, also for a post
        #     without Generation (an older cached web client).
        try:
            if not request.environ.get('ITR_ORDERED_SESSIONTEST_SAVE', False):
                return
        except Exception:
            return
        sess = object_session(self)
        if sess is None:
            return
        stored = sess.query(ITSRestAPIORM.ClientSessionTest.Generation, ITSRestAPIORM.ClientSessionTest.Status).filter(
            ITSRestAPIORM.ClientSessionTest.ID == id_to_find).with_for_update().first()
        if stored is None:
            return
        data_dict = json.loads(request.data)
        posted_generation = data_dict.get("Generation", None)
        try:
            posted_generation = int(posted_generation) if posted_generation is not None else None
        except (TypeError, ValueError):
            posted_generation = None
        if posted_generation is not None and stored[0] is not None and posted_generation <= int(stored[0]):
            raise ITSRestAPIORMExtendedFunctions.SaveIgnored()
        try:
            posted_status = data_dict.get("Status", None)
            if posted_status is not None and int(stored[1]) >= 30 and int(posted_status) < 30:
                raise ITSRestAPIORMExtendedFunctions.SaveIgnored()
        except (TypeError, ValueError):
            pass

    # add additional fields
    identity_field = "ID"
    default_order_by_field = "SessionID, Sequence"
    select_fields = {"ID"
        , "SessionID"
        , "TestID"
        , "PersID"
        , "Sequence"
        , "TestLanguage"
        , "NormID1"
        , "NormID2"
        , "NormID3"
        , "TestStart"
        , "TestEnd"
        , "PercentageOfQuestionsAnswered"
        , "TotalTestTime"
        , "Status"
        , "HowTheTestIsTaken"
        , "WarningMessage"
        , "WarningTime"
        , "CurrentPage"
        , "TotalPages"
                     }
    sort_fields = {}
    order_fields = {}
    unified_search_fields = { "HowTheTestIsTaken", "WarningMessage"}
    archive_field = {}
    user_limit_select_field = {}
    may_work_with_own_objects_field = ""
    fields_to_be_removed = {}
    pass_through_fields = {"Results", "Scores", "PluginData"}

    # setting for access rights to master db
    master_db_accessible = ITR_master_db_accessible.for_nobody

class ClientSession(ITSRestAPIORM.ClientSession, ITSRestAPIORMExtendedFunctions.ORMExtendedFunctions):
    # add additional fields
    identity_field = "ID"
    default_order_by_field = "Description"
    select_fields = {"ID"
        , "GroupSessionID"
        , "GroupID"
        , "PersonID"
        , "SessionType"
        , "Description"
        , "Goal"
        , "UsedBatteryIDs"
        , "UserDefinedFields"
        , "SessionState"
        , "AllowedStartDateTime"
        , "AllowedEndDateTime"
        , "StartedAt"
        , "EndedAt"
        , "Status"
        , "Active"
        , "EMailNotificationAdresses"
        , "EnforceSessionEndDateTime"
        , "EmailNotificationIncludeResults"
        , "ManagedByUserID"
        , "CreateDate"
        , "CallbackResult"}
    sort_fields = {}
    order_fields = {}
    unified_search_fields = {"Description"
        , "Goal"
        , "SessionState"
        , "Status"
        , "EMailNotificationAdresses"
        , "Remarks"}
    archive_field = "Active"
    user_limit_select_field = {}
    may_work_with_own_objects_field = "ManagedByUserID"
    pass_through_fields = {"PluginData"}
    # CHG-001: RetrievedAt and RetrievedHtmlAt are only for the external API (decision 60)
    fields_to_be_removed = {"RetrievedAt", "RetrievedHtmlAt"}
    fields_not_changeable = {"RetrievedAt", "RetrievedHtmlAt"}

    # setting for access rights to master db
    master_db_accessible = ITR_master_db_accessible.for_nobody

class Report(ITSRestAPIORM.Report, ITSRestAPIORMExtendedFunctions.ORMExtendedFunctions):
    # add additional fields
    identity_field = "ID"
    default_order_by_field = "Description"
    select_fields = {"ID"
        , "ReportType"
        , "Description"
        , "InvoiceCode", "CostsInTicks", "ReportLanguage", "DefaultReport", "Active", "TestID", "TestIDs"}
    sort_fields = {}
    order_fields = {}
    unified_search_fields = {"ReportType", "Description", "InvoiceCode", "CostsInTicks", "ReportLanguage", "Remarks", "Explanation"}
    archive_field = {}
    user_limit_select_field = {}
    may_work_with_own_objects_field = ""
    pass_through_fields = {"PluginData", "ReportGraphs"}
    fields_to_be_removed = {}

    # setting for access rights to master db
    master_db_accessible = ITR_master_db_accessible.for_all_regular_office_users

class SecurityCompany(ITSRestAPIORM.SecurityCompany, ITSRestAPIORMExtendedFunctions.ORMExtendedFunctions):
    # add additional fields
    identity_field = "ID"
    default_order_by_field = "CompanyName"
    select_fields = {"ID", "CompanyName", "CompanyCountry", "InternationalVATNr", "VATPercentage", "MailAddress", "VisitingAddress", "InvoiceAddress"
        , "VATPercentage", "CompanyLogo", "ContactPerson", "ContactPhone", "ContactEMail"
        , "TestTakingDiscount", "CostsPerTestInUnits", "YearlyLicenseDiscount", "YearlyLicenseFee", "InvoiceCurrency"
        , "CurrentCreditLevel", "ConcurrentOpenSessions", "AllowNegativeCredits", "Active", "LicenseStartDate"
        , "LicenseEndDate", "NoPublicTests", "ExitURL", "PricePerCreditUnit"
        , "AllowPublicSessions", "AllowExternalAPI", "MaxOpenSessions", "CallbackURL"}
    sort_fields = {}
    order_fields = {}
    unified_search_fields = {"CompanyName"
        , "CompanyCountry"
        , "InternationalVATNr", "MailAddress", "VisitingAddress", "InvoiceAddress"
        , "ContactPerson", "ContactPhone", "ContactEMail" }
    archive_field = {}
    user_limit_select_field = {}
    may_work_with_own_objects_field = ""

    fields_to_be_removed = {}
    pass_through_fields = {"AdditionalPersonFields", "AdditionalGroupFields", "AdditionalSessionFields", "PluginData"}

    # setting for access rights to master db
    master_db_accessible = ITR_master_db_accessible.for_master_users

class SecurityCreditGrant(ITSRestAPIORM.SecurityCreditGrant, ITSRestAPIORMExtendedFunctions.ORMExtendedFunctions):
    # add additional fields
    identity_field = "ID"
    default_order_by_field = "GrantedWhen"
    select_fields = {"ID", "UserID", "CompanyID", "GrantedWhen", "UserDescription", "Paid", "CreditsGranted", "Remarks"}
    sort_fields = {}
    order_fields = {}
    unified_search_fields = {"UserDescription", "CreditsGranted", "Remarks"}
    archive_field = {}
    user_limit_select_field = {}
    may_work_with_own_objects_field = ""
    fields_to_be_removed = {}

    # setting for access rights to master db
    master_db_accessible = ITR_master_db_accessible.for_master_users

class SecurityCreditUsage(ITSRestAPIORM.SecurityCreditUsage, ITSRestAPIORMExtendedFunctions.ORMExtendedFunctions):
    # add additional fields
    identity_field = "ID"
    default_order_by_field = "UsageDateTime"
    select_fields = {"ID"
        , "UserID"
        , "CompanyID"
        , "InvoiceCode", "OriginalTicks", "DiscountedTicks", "TotalTicks", "UsageDateTime", "SessionID",
                     "SessionName", "UserName"}
    sort_fields = {}
    order_fields = {}
    unified_search_fields = {"InvoiceCode", "OriginalTicks", "DiscountedTicks", "TotalTicks", "SessionName", "UserName"}
    archive_field = {}
    user_limit_select_field = {}
    may_work_with_own_objects_field = ""
    fields_to_be_removed = {}

    # setting for access rights to master db
    master_db_accessible = ITR_master_db_accessible.for_master_users

class SecurityDataGathering(ITSRestAPIORM.SecurityDataGathering, ITSRestAPIORMExtendedFunctions.ORMExtendedFunctions):
    # add additional fields
    identity_field = "ID"
    default_order_by_field = "ID"
    select_fields = {"ID"
         , "CompanyID"
         , "SessionID"
         ,"TestID"
         ,"PersonData"
         ,"GroupData"
         ,"SessionData"
         ,"TestData"
         ,"PluginData"
         ,"TestDescription"
         ,"SessionDescription"
         ,"CompanyDescription"
         ,"GroupDescription"
         ,"SessionEndData"}
    sort_fields = {}
    order_fields = {}
    unified_search_fields = {"ID"}
    archive_field = {}
    user_limit_select_field = {}
    may_work_with_own_objects_field = ""
    pass_through_fields = {"PluginData"}
    fields_to_be_removed = {}

    # setting for access rights to master db
    master_db_accessible = ITR_master_db_accessible.for_master_users

class SecurityTemplate(ITSRestAPIORM.SecurityTemplate, ITSRestAPIORMExtendedFunctions.ORMExtendedFunctions):
    # add additional fields
    identity_field = "ID"
    default_order_by_field = "Description"
    select_fields = {"ID"
        , "Description"}
    sort_fields = {}
    order_fields = {}
    unified_search_fields = {"Description", "Comments", "Contents"}
    archive_field = {}
    user_limit_select_field = {}
    may_work_with_own_objects_field = ""
    pass_through_fields = {"PluginData"}
    fields_to_be_removed = {}

    # setting for access rights to master db
    master_db_accessible = ITR_master_db_accessible.for_all_regular_office_users

class SecurityUser(ITSRestAPIORM.SecurityUser, ITSRestAPIORMExtendedFunctions.ORMExtendedFunctions):
    # add additional fields
    identity_field = "ID"
    default_order_by_field = "Email"
    select_fields = {"ID", "CompanyID", "Email", "UserName", "MailAddress", "VisitingAddress", "InvoiceAddress",
                     "InformationAddress", "LastLoginDateTime", "EndDateLicense", "StartDateLicense",
                     "UserOpeningsScreen", "PreferredLanguage", "PasswordExpirationDate", "LastLoginDateTime",
                     "IsMasterUser", "IsTestTakingUser", "IsOrganisationSupervisor", "IsTestAuthor", "IsReportAuthor",
                     "IsTestScreenTemplateAuthor", "IsResearcher",
                     "IsTranslator", "IsPasswordManager", "MayOrderCredits", "MayWorkWithBatteriesOnly", "DoNotRenewLicense",
                     "Active", "UserCulture", "SessionPool", "MayWorkWithOwnObjectsOnly",
                     "SecurityTemplateID", "HasPersonalCreditPool", "HasTestingOfficeAccess","HasEducationalOfficeAccess", "CurrentPersonalCreditLevel",
                     "UserType", "ApiSecretCreated", "ApiSecretCreated2"}
    sort_fields = {}
    order_fields = {}
    unified_search_fields = {"Email", "UserName", "MailAddress", "VisitingAddress", "InvoiceAddress",
                             "InformationAddress", "Remarks",
                             "CurrentPersonalCreditLevel"}
    archive_field = {}
    user_limit_select_field = {}
    may_work_with_own_objects_field = ""
    # CHG-001: the API secret is stored hashed and never returned or changed by the generic save
    fields_to_be_removed = {"Password", "ApiSecretHash", "ApiSecretHash2", "APIKey"}
    fields_not_changeable = {"ApiSecretHash", "ApiSecretCreated", "ApiSecretHash2", "ApiSecretCreated2", "APIKey"}
    pass_through_fields = {"PluginData"}

    # setting for access rights to master db
    master_db_accessible = ITR_master_db_accessible.for_master_users

class SecurityWebSessionToken(ITSRestAPIORM.SecurityWebSessionToken,
                              ITSRestAPIORMExtendedFunctions.ORMExtendedFunctions):
    # add additional fields
    identity_field = "Token"
    default_order_by_field = "Token"
    select_fields = { # "Token", do not include the token. Never send this back to the client for security reasons
        "UserID", "CompanyID", "TokenValidated", "IsTestTakingUser"}
    sort_fields = {}
    order_fields = {}
    unified_search_fields = {"Token"}
    archive_field = {}
    user_limit_select_field = {}
    may_work_with_own_objects_field = ""
    fields_to_be_removed = {}

    # setting for access rights to master db
    master_db_accessible = ITR_master_db_accessible.for_master_users

class SystemParam(ITSRestAPIORM.SystemParam, ITSRestAPIORMExtendedFunctions.ORMExtendedFunctions):
    # add additional fields
    identity_field = "ParameterName"
    default_order_by_field = "ParameterName"
    select_fields = {"ParameterName"
        , "ParValue"}
    sort_fields = {}
    order_fields = {}
    unified_search_fields = {"ParameterName", "ParValue"}
    archive_field = {}
    user_limit_select_field = {}
    may_work_with_own_objects_field = ""
    fields_to_be_removed = {}

    # setting for access rights to master db
    master_db_accessible = ITR_master_db_accessible.for_master_users

class TestScreenTemplate(ITSRestAPIORM.TestScreenTemplate, ITSRestAPIORMExtendedFunctions.ORMExtendedFunctions):
    # add additional fields
    identity_field = "ID"
    default_order_by_field = "Description"
    select_fields = {"ID"
        , "Description"
        , "Explanation"
        , 'Remarks'
        , 'TemplateVariables'
        , 'HTMLContent', 'HTMLContentPnP', 'HTMLContentSummary', 'get_value_snippet', 'set_value_snippet', 'TemplateType'
        , 'init_value_snippet', 'generator_snippet', 'generator_pnp_snippet', 'generator_summary_snippet','get_value_as_html_snippet'
        , 'validation_snippet', 'isanswered_snippet', 'custom_template_actions_snippet', 'PluginData'
                     }
    sort_fields = {}
    order_fields = {}
    unified_search_fields = {"Description", "Explanation", "Remarks"}
    archive_field = {}
    user_limit_select_field = {}
    may_work_with_own_objects_field = ""

    fields_to_be_removed = {}
    pass_through_fields = {"TemplateVariables", "PluginData"}

    # extra properties for Json supported fields
    TemplateVariablesJson = ""
    GeneratorScriptJson = ""
    ValidationScriptJson = ""

    # setting for access rights to master db
    master_db_accessible = ITR_master_db_accessible.for_all_users

class Test(ITSRestAPIORM.Test, ITSRestAPIORMExtendedFunctions.ORMExtendedFunctions):
    # add additional fields
    identity_field = "ID"
    default_order_by_field = "TestName"
    select_fields = {"ID"
        , "TestName"
        , "Description"
        , "Costs"
        , "InvoiceCode"
        , "Active"
        , "TestType"
        , "SupportsTestTaking"
        , "SupportsTestScoring"
        , "SupportsOnlyRenorming"
        , "IsRestartable"
        , "Supports360Degrees"
        , "CandidateCanDo360Too"
        , "ShowTestClosureScreen"
        , "TotalTimeAvailableForThisTest"
        , "MinPercentageOfAnswersRequired"
        , "TotalNumberOfExperiments"
        , "LanguageSupport"
        , "Generation"}
    sort_fields = {}
    order_fields = {}
    unified_search_fields = {"TestName", "Description", "Costs", "TestType", "Generation", "CatalogInformation", "Remarks"}
    archive_field = {}
    user_limit_select_field = {}
    may_work_with_own_objects_field = ""

    fields_to_be_removed = {}
    pass_through_fields = {"screens", "scales", "norms", "documents", "scoreRules", "graphs", "media", "files",
                           "PluginData", "RequiredParsPerson", "RequiredParsSession", "RequiredParsGroup",
                           "RequiredParsOrganisation"}

    # setting for access rights to master db
    master_db_accessible = ITR_master_db_accessible.for_all_users

class ViewClientSessionTestsWithPerson(ITSRestAPIORM.ViewClientSessionTestsWithPerson,
                                       ITSRestAPIORMExtendedFunctions.ORMExtendedFunctions):
    identity_field = "ID"
    archive_field = "Active"
    default_order_by_field = "Description"
    unified_search_fields = {"Description"
        , "EMail"
        , "FirstName"
        , "Initials"
        , "LastName"
                             }
    select_fields = {"ID"
        , "Description"
        , "EMail"
        , "FirstName"
        , "Initials"
        , "active"
        , "AllowedStartDateTime", "AllowedEndDateTime", "StartedAt", "EndedAt", "CreateDate"}
    may_work_with_own_objects_field = ""


    # setting for access rights to master db
    master_db_accessible = ITR_master_db_accessible.for_nobody

class ViewClientSessionsWithPerson(ITSRestAPIORM.ViewClientSessionsWithPerson,
                                   ITSRestAPIORMExtendedFunctions.ORMExtendedFunctions):
    identity_field = "ID"
    default_order_by_field = "Description"
    archive_field = "active"
    select_fields = {"ID"
        , "Description"
        , "EMail"
        , "FirstName"
        , "LastName"
        , "Initials"
        , "active"
        , "AllowedStartDateTime"
        , "AllowedEndDateTime"
        , "StartedAt"
        , "EndedAt"
        , "CreateDate"
        , "Status"}

    unified_search_fields = {"Description", "EMail", "FirstName", "LastName", "Initials"}
    may_work_with_own_objects_field = "ManagedByUserID"

    # setting for access rights to master db
    master_db_accessible = ITR_master_db_accessible.for_nobody

class ViewClientGroupSessions(ITSRestAPIORM.ViewClientGroupSessions,
                              ITSRestAPIORMExtendedFunctions.ORMExtendedFunctions):
    identity_field = "ID"
    default_order_by_field = "Description"
    archive_field = "active"
    select_fields = {"ID"
        , "Description"
        , "active"
        , "AllowedStartDateTime", "AllowedEndDateTime"
        , "readycount"
        , "inprogresscount"
        , "donecount"
    }

    unified_search_fields = {"Description"}
    may_work_with_own_objects_field = "ManagedByUserID"

    # setting for access rights to master db
    master_db_accessible = ITR_master_db_accessible.for_nobody

class ViewClientGroupSessionCandidates(ITSRestAPIORM.ViewClientGroupSessionCandidates,
                                       ITSRestAPIORMExtendedFunctions.ORMExtendedFunctions):
    identity_field = "ID"
    default_order_by_field = "EMail"
    select_fields = {"ID"
        , "EMail"
        , "FirstName"
        , "Initials"
        , "LastName"
        , "TitlesBefore"
        , "TitlesAfter"
        , "EducationID"
        , "OrganisationID"
        , "NationalityID"
        , "PreferredLanguage"
        , "Sex"
        , "DateOfLastTest"
        , "BirthDate"
        , "Age"
        , "CompanyID"
        , "Active"
        , "ManagedByUserID"
        , "sessionid"
        , "sessiontype"
        , "sessionstatus"
        , "CreateDate"}
    sort_fields = {}
    order_fields = {}
    unified_search_fields = {"EMail", "FirstName"
        , "Initials"
        , "LastName"
        , "TitlesBefore"
        , "TitlesAfter"
        , "PreferredLanguage"
        , "Sex"
        , "Remarks"}
    archive_field = "Active"
    user_limit_select_field = {}
    may_work_with_own_objects_field = "ManagedByUserID"

    # setting for access rights to master db
    master_db_accessible = ITR_master_db_accessible.for_nobody