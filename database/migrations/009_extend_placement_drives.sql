ALTER TABLE placement_drive
  ADD COLUMN eligible_branches_json TEXT NULL,
  ADD COLUMN employment_type VARCHAR(30) NOT NULL DEFAULT 'full_time',
  ADD COLUMN monthly_stipend FLOAT NULL,
  ADD COLUMN salary_type VARCHAR(20) NULL,
  ADD COLUMN work_mode VARCHAR(20) NOT NULL DEFAULT 'on_campus',
  ADD COLUMN vacancies INTEGER NOT NULL DEFAULT 1,
  ADD COLUMN selection_process_json TEXT NULL,
  ADD COLUMN company_jd_pdf_filename VARCHAR(255) NULL,
  ADD COLUMN company_website VARCHAR(500) NULL,
  ADD COLUMN additional_instructions TEXT NULL;
