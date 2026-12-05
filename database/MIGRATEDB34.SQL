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

insert into "SystemParam" values( 'CONTENT_SECURITY_POLICY', 'default-src ''self'';
         connect-src ''self'' localhost:443 ;
         worker-src ''self'' blob: ;
         font-src ''self'' https://fonts.gstatic.com;
         script-src ''self'' ''unsafe-inline'' ''unsafe-eval'';
         img-src ''self'' ''unsafe-inline'' data: ;
         style-src ''self'' ''unsafe-inline'' ;
         style-src-elem ''self'' ''unsafe-inline'' https://fonts.googleapis.com http://fonts.googleapis.com', TRUE )

update "SystemParam"
set "ParValue" = '35'
where "ParameterName" = 'DBVersion'

// end of file