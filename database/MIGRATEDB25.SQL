-- Copyright (C) 2018-2026 Quopt IT Services B.V.
-- SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Quopt-Commercial
--
-- This file is part of ITR (ITR-API). It is dual licensed. You may use it
-- under the terms of:
--   - the GNU Affero General Public License, version 3, as published by the
--     Free Software Foundation (see the LICENSE file), or
--   - a commercial licence agreement with Quopt IT Services B.V. (see LICENSING.md).
--
-- This program is distributed in the hope that it will be useful, but WITHOUT
-- ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS
-- FOR A PARTICULAR PURPOSE. See the GNU Affero General Public License for details.

CREATE OR REPLACE VIEW viewclientgroupsessions AS
 SELECT a."ID",
    a."GroupSessionID",
    a."GroupID",
    a."SessionType",
    a."Description",
    a."Goal",
    a."UsedBatteryIDs",
    a."Remarks",
    a."SessionState",
    a."AllowedStartDateTime",
    a."AllowedEndDateTime",
    a."StartedAt",
    a."EndedAt",
    a."Status",
    a."Active" AS active,
    a."EMailNotificationAdresses",
    a."EnforceSessionEndDateTime",
    a."ManagedByUserID",
    a."EmailNotificationIncludeResults",
    count(*) FILTER (WHERE b."Status" <= 10) AS readycount,
    count(*) FILTER (WHERE b."Status" > 10 AND b."Status" < 30) AS inprogresscount,
    count(*) FILTER (WHERE b."Status" >= 30) AS donecount
   FROM "ClientSessions" a
     LEFT JOIN "ClientSessions" b ON a."ID" = b."GroupSessionID"
  WHERE a."SessionType" in (100,200,300,400,500,600,700,800,900,1000,1100,1200,1300,1400,1500,1600,1700,1800,1900)
  GROUP BY a."ID", a."GroupSessionID", a."GroupID", a."SessionType", a."Description", a."Goal", a."UsedBatteryIDs", a."Remarks", a."SessionState", a."AllowedStartDateTime", a."AllowedEndDateTime", a."StartedAt", a."EndedAt", a."Status", a."Active", a."EMailNotificationAdresses", a."EnforceSessionEndDateTime", a."ManagedByUserID", a."EmailNotificationIncludeResults";

CREATE OR REPLACE VIEW viewclientgroupsessioncandidates AS
 SELECT c."ID",
    a."ID" AS parentsessionid,
    b."ID" AS sessionid,
    b."Status" AS sessionstatus,
    b."SessionType" AS sessiontype,
    c."EMail",
    c."FirstName",
    c."Initials",
    c."LastName",
    c."TitlesBefore",
    c."TitlesAfter",
    c."EducationID",
    c."OrganisationID",
    c."NationalityID",
    c."PreferredLanguage",
    c."Sex",
    c."DateOfLastTest",
    c."BirthDate",
    c."Active",
    c."CompanyID",
    c."ManagedByUserID",
    a."CreateDate",
    c."Age"
   FROM "ClientSessions" a
     JOIN "ClientSessions" b ON a."ID" = b."GroupSessionID"
     JOIN "ClientPersons" c ON b."PersonID" = c."ID"
  WHERE a."SessionType" in (100,200,300,400,500,600,700,800,900,1000,1100,1200,1300,1400,1500,1600,1700,1800,1900);

update "SystemParam"
set "ParValue" = '26'
where "ParameterName" = 'DBVersion'

// end of file