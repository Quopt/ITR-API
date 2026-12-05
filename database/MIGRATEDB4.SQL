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

CREATE OR REPLACE VIEW viewclientgroupsessioncandidates AS
select
 C."ID", A."ID" as parentsessionid, B."ID" as sessionid, B."Status" as sessionstatus, B."SessionType" as sessiontype, C."EMail", C."FirstName", C."Initials", C."LastName", C."TitlesBefore", C."TitlesAfter", C."EducationID", C."OrganisationID", C."NationalityID", C."PreferredLanguage", C."Sex", C."DateOfLastTest", C."BirthDate", C."Active", C."CompanyID", C."ManagedByUserID"
 from "ClientSessions" A inner join "ClientSessions" B on A."ID" = B."GroupSessionID"
   inner join "ClientPersons" C on B."PersonID" = C."ID"
 where A."SessionType" = 100;

update "SystemParam"
set "ParValue" = '5'
where "ParameterName" = 'DBVersion'

// end of file