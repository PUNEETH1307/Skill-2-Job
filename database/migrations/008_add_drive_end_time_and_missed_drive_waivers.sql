ALTER TABLE placement_drive
  ADD COLUMN drive_end_time TIME NULL;

CREATE TABLE missed_drive_waiver (
  id INT AUTO_INCREMENT PRIMARY KEY,
  profile_id INT NOT NULL,
  drive_id INT NULL,
  approved_by_user_id INT NULL,
  reason VARCHAR(500) NOT NULL,
  waived_blocks INT NOT NULL,
  approved_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  KEY idx_missed_drive_waiver_profile (profile_id),
  KEY idx_missed_drive_waiver_drive (drive_id),
  CONSTRAINT fk_missed_drive_waiver_profile
    FOREIGN KEY (profile_id) REFERENCES student_profile(id) ON DELETE CASCADE,
  CONSTRAINT fk_missed_drive_waiver_drive
    FOREIGN KEY (drive_id) REFERENCES placement_drive(id) ON DELETE SET NULL,
  CONSTRAINT fk_missed_drive_waiver_approver
    FOREIGN KEY (approved_by_user_id) REFERENCES `user`(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
