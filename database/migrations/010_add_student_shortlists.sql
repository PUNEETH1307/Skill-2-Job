CREATE TABLE student_shortlist (
    id INTEGER PRIMARY KEY AUTO_INCREMENT,
    name VARCHAR(150) NOT NULL UNIQUE,
    created_by_user_id INTEGER NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    CONSTRAINT fk_student_shortlist_creator
        FOREIGN KEY (created_by_user_id) REFERENCES `user`(id) ON DELETE CASCADE
);

CREATE TABLE student_shortlist_member (
    id INTEGER PRIMARY KEY AUTO_INCREMENT,
    shortlist_id INTEGER NOT NULL,
    profile_id INTEGER NOT NULL,
    CONSTRAINT uq_student_shortlist_member UNIQUE (shortlist_id, profile_id),
    INDEX idx_student_shortlist_member_profile (profile_id),
    CONSTRAINT fk_student_shortlist_member_list
        FOREIGN KEY (shortlist_id) REFERENCES student_shortlist(id) ON DELETE CASCADE,
    CONSTRAINT fk_student_shortlist_member_profile
        FOREIGN KEY (profile_id) REFERENCES student_profile(id) ON DELETE CASCADE
);
