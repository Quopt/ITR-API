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

DROP INDEX "IX_SU_SecurityUsers";

CREATE INDEX "IX_SU_SecurityUsers"
    ON public."SecurityUsers" USING btree
    ("CompanyID", "Email" COLLATE pg_catalog."default")
    TABLESPACE %TABLESPACE%;

update "SystemParam"
set "ParValue" = '3'
where "ParameterName" = 'DBVersion'

// end of file