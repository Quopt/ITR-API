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

ALTER TABLE public."SecurityDataGathering"
    add column "SessionDescription" character varying (200) COLLATE pg_catalog."default" NOT NULL DEFAULT ''::character varying,
    add column "TestDescription" character varying (200) COLLATE pg_catalog."default" NOT NULL DEFAULT ''::character varying,
    add column "CompanyDescription" character varying (200) COLLATE pg_catalog."default" NOT NULL DEFAULT ''::character varying,
    add column "GroupDescription" character varying (200) COLLATE pg_catalog."default" NOT NULL DEFAULT ''::character varying,
    add column "SessionEndData" timestamp with time zone NOT NULL DEFAULT '2000-01-01 06:00:00+01'::timestamp with time zone
;

CREATE INDEX IF NOT EXISTS "IX_SDG_SessionDescription"
    ON public."SecurityDataGathering" USING btree
    ("SessionDescription" COLLATE pg_catalog."default")
    TABLESPACE %TABLESPACE%;

CREATE INDEX IF NOT EXISTS "IX_SDG_TestDescription"
    ON public."SecurityDataGathering" USING btree
    ("TestDescription" COLLATE pg_catalog."default")
    TABLESPACE %TABLESPACE%;

CREATE INDEX IF NOT EXISTS "IX_SDG_CompanyDescription"
    ON public."SecurityDataGathering" USING btree
    ("CompanyDescription" COLLATE pg_catalog."default")
    TABLESPACE %TABLESPACE%;

CREATE INDEX IF NOT EXISTS "IX_SDG_GroupDescription"
    ON public."SecurityDataGathering" USING btree
    ("GroupDescription" COLLATE pg_catalog."default")
    TABLESPACE %TABLESPACE%;

CREATE INDEX IF NOT EXISTS "IX_SDG_SessionEndData"
    ON public."SecurityDataGathering" USING btree
    ("SessionEndData")
    TABLESPACE %TABLESPACE%;

update "SystemParam"
set "ParValue" = '10'
where "ParameterName" = 'DBVersion'

// end of file