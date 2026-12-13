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

-- CHG-001: user types, organisation rights, external API credentials (also used by CHG-002).
-- Additive only. Statements are separated by an empty line. No % signs in statements.

ALTER TABLE "SecurityUsers" ADD COLUMN IF NOT EXISTS "UserType" smallint NOT NULL DEFAULT 1

ALTER TABLE "SecurityUsers" ADD COLUMN IF NOT EXISTS "ApiSecretHash" text NOT NULL DEFAULT ''::text

ALTER TABLE "SecurityUsers" ADD COLUMN IF NOT EXISTS "ApiSecretCreated" timestamp without time zone NULL

ALTER TABLE "SecurityUsers" ADD COLUMN IF NOT EXISTS "ApiSecretHash2" text NOT NULL DEFAULT ''::text

ALTER TABLE "SecurityUsers" ADD COLUMN IF NOT EXISTS "ApiSecretCreated2" timestamp without time zone NULL

CREATE INDEX IF NOT EXISTS "IX_SU_UserType" ON "SecurityUsers" USING btree ("UserType")

ALTER TABLE "SecurityCompanies" ADD COLUMN IF NOT EXISTS "AllowPublicSessions" boolean NOT NULL DEFAULT false

ALTER TABLE "SecurityCompanies" ADD COLUMN IF NOT EXISTS "AllowExternalAPI" boolean NOT NULL DEFAULT false

ALTER TABLE "SecurityCompanies" ADD COLUMN IF NOT EXISTS "MaxOpenSessions" integer NOT NULL DEFAULT 100

ALTER TABLE "SecurityCompanies" ADD COLUMN IF NOT EXISTS "CallbackURL" text NOT NULL DEFAULT ''::text

update "SecurityCompanies" set "AllowPublicSessions" = true where position('"EnablePublicSessions":true' in replace("PluginData", ' ', '')) > 0

ALTER TABLE "ClientSessions" ADD COLUMN IF NOT EXISTS "CallbackResult" text NOT NULL DEFAULT ''::text

ALTER TABLE "ClientSessions" ADD COLUMN IF NOT EXISTS "RetrievedAt" timestamp without time zone NULL

ALTER TABLE "ClientSessions" ADD COLUMN IF NOT EXISTS "RetrievedHtmlAt" timestamp without time zone NULL

update "SecurityUsers" set "APIKey" = '' where "APIKey" <> ''

update "SecurityUsers" set "PluginData" = regexp_replace("PluginData", '"ExternalAPIKey"\s*:\s*"[^"]*"', '"ExternalAPIKey":""', 'g') where position('"ExternalAPIKey"' in "PluginData") > 0

insert into "SecurityUsers" ("ID", "CompanyID", "UserName", "Email", "UserType", "Active") select md5('ITR default API user ' || C."ID"::text)::uuid, C."ID", 'Default API user', md5('ITR default API user ' || C."ID"::text)::uuid::text, 2, true from "SecurityCompanies" C where right(current_database(), 6) <> 'Master' and not exists (select 1 from "SecurityUsers" U where U."CompanyID" = C."ID" and U."UserType" = 2)

insert into "SecurityUsers" ("ID", "CompanyID", "UserName", "Email", "UserType", "Active") select md5('ITR example notification address ' || C."ID"::text)::uuid, C."ID", 'Example notification address', 'notifications@example.com', 3, true from "SecurityCompanies" C where right(current_database(), 6) <> 'Master' and not exists (select 1 from "SecurityUsers" U where U."CompanyID" = C."ID" and (U."UserType" = 3 or U."Email" = 'notifications@example.com'))

-- CHG-002: the web client serves its fonts itself, so Google Fonts is no longer needed in the content security policy.
-- Only a value that is still the default of MIGRATEDB34 is changed (spaces and line breaks ignored); a value an administrator changed is left alone.
update "SystemParam" set "ParValue" = replace(replace("ParValue", ' https://fonts.gstatic.com', ''), ' https://fonts.googleapis.com http://fonts.googleapis.com', '') where "ParameterName" = 'CONTENT_SECURITY_POLICY' and regexp_replace("ParValue", '\s', '', 'g') = 'default-src''self'';connect-src''self''localhost:443;worker-src''self''blob:;font-src''self''https://fonts.gstatic.com;script-src''self''''unsafe-inline''''unsafe-eval'';img-src''self''''unsafe-inline''data:;style-src''self''''unsafe-inline'';style-src-elem''self''''unsafe-inline''https://fonts.googleapis.comhttp://fonts.googleapis.com'

update "SystemParam"
set "ParValue" = '36'
where "ParameterName" = 'DBVersion'

// end of file