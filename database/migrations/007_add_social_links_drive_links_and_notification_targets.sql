ALTER TABLE student_profile ADD COLUMN github_url VARCHAR(500) NULL;
ALTER TABLE student_profile ADD COLUMN linkedin_url VARCHAR(500) NULL;

ALTER TABLE placement_drive ADD COLUMN drive_link VARCHAR(500) NULL;

ALTER TABLE notification ADD COLUMN drive_id INTEGER NULL;
ALTER TABLE notification ADD COLUMN target_profile_ids_json TEXT NULL;
