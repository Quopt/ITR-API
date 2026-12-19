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

-- CHG-005: ordered screen saves. Save counter of the candidate's web client per session test.
-- Additive only. Statements are separated by an empty line. No % signs in statements.

ALTER TABLE "ClientSessionTests" ADD COLUMN IF NOT EXISTS "Generation" bigint NOT NULL DEFAULT 1

update "SystemParam"
set "ParValue" = '37'
where "ParameterName" = 'DBVersion'

// end of file
