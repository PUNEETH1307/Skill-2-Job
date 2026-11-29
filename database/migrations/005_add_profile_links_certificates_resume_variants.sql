ALTER TABLE project ADD COLUMN project_url VARCHAR(1000) NULL;

ALTER TABLE certification ADD COLUMN certificate_original_filename VARCHAR(255) NULL;
ALTER TABLE certification ADD COLUMN certificate_stored_filename VARCHAR(255) NULL;
ALTER TABLE certification ADD COLUMN certificate_content_type VARCHAR(100) NULL;
ALTER TABLE certification ADD COLUMN certificate_uploaded_at DATETIME NULL;

ALTER TABLE resume_upload ADD COLUMN resume_variant VARCHAR(20) NOT NULL DEFAULT 'no_photo';
ALTER TABLE resume_upload ADD COLUMN source VARCHAR(20) NOT NULL DEFAULT 'uploaded';
