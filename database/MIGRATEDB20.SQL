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

CREATE INDEX IF NOT EXISTS "IX_CAL_ObjectID"
    ON public."ClientAuditLog"  ("ObjectID")
    TABLESPACE %TABLESPACE%;

CREATE INDEX IF NOT EXISTS "IX_CAL_CompanyID"
    ON public."ClientAuditLog"  ("CompanyID")
    TABLESPACE %TABLESPACE%;

CREATE INDEX IF NOT EXISTS "IX_CAL_UserID"
    ON public."ClientAuditLog"  ("UserID")
    TABLESPACE %TABLESPACE%;

CREATE INDEX IF NOT EXISTS "IX_CAL_AuditMessage"
    ON public."ClientAuditLog"  ("AuditMessage")
    TABLESPACE %TABLESPACE%;

CREATE INDEX IF NOT EXISTS "IX_CAL_MessageID"
    ON public."ClientAuditLog"  ("MessageID")
    TABLESPACE %TABLESPACE%;

CREATE INDEX IF NOT EXISTS "IX_CAL_SessionID"
    ON public."ClientAuditLog"  ("SessionID")
    TABLESPACE %TABLESPACE%;

update "SystemParam"
set "ParValue" = '21'
where "ParameterName" = 'DBVersion'

// end of file

