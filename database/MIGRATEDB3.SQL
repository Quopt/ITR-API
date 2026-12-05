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
 select
  A."ID", A."GroupSessionID", A."GroupID", A."SessionType", A."Description", A."Goal", A."UsedBatteryIDs", A."Remarks", A."SessionState", A."AllowedStartDateTime", A."AllowedEndDateTime", A."StartedAt", A."EndedAt", A."Status", A."Active" as Active, A."EMailNotificationAdresses", A."EnforceSessionEndDateTime", A."ManagedByUserID", A."EmailNotificationIncludeResults",
  count(*) FILTER (WHERE b."Status" <= 10) AS ReadyCount,
  count(*) FILTER (WHERE b."Status" > 10 and b."Status" < 30) AS InProgressCount,
  count(*) FILTER (WHERE b."Status" >= 30) AS DoneCount
 from "ClientSessions" A left outer join "ClientSessions" B on A."ID" = B."GroupSessionID" where A."SessionType" = 100
 group by A."ID", A."GroupSessionID", A."GroupID", A."SessionType", A."Description", A."Goal", A."UsedBatteryIDs", A."Remarks", A."SessionState", A."AllowedStartDateTime", A."AllowedEndDateTime", A."StartedAt", A."EndedAt", A."Status", A."Active", A."EMailNotificationAdresses", A."EnforceSessionEndDateTime", A."ManagedByUserID", A."EmailNotificationIncludeResults"
 ;

update "SystemParam"
set "ParValue" = '4'
where "ParameterName" = 'DBVersion'

// end of file