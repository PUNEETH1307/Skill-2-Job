-- Synchronize profile tables with the current ORM models.
-- Apply only to databases created before these profile fields were introduced.

ALTER TABLE job_role ADD COLUMN minimum_graduation_year INTEGER NULL;

ALTER TABLE student_profile ADD COLUMN backlogs_count INTEGER NOT NULL DEFAULT 0;
ALTER TABLE student_profile ADD COLUMN missed_drive_blocks INTEGER NOT NULL DEFAULT 0;
