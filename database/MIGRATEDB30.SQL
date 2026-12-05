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

insert into "SystemParam" values( 'MAX_RESULTS_LIMIT', '1000000', TRUE )

insert into "SystemParam" values( 'MAX_SCORES_LIMIT', '100000', TRUE )

insert into "SystemParam" values( 'MAX_PLUGINDATA_LIMIT', '10000', TRUE )

insert into "SystemParam" values( 'MAX_CALL_LIMIT', '20', TRUE )

update "SystemParam"
set "ParValue" = '31'
where "ParameterName" = 'DBVersion'

// end of file