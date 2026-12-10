-- SmartStudy AI - MySQL Database Schema
-- Database: smartstudy_ai

CREATE DATABASE IF NOT EXISTS smartstudy_ai
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE smartstudy_ai;

-- 1. users
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    username VARCHAR(60) NOT NULL UNIQUE,
    email VARCHAR(180) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('student', 'creator', 'admin') NOT NULL DEFAULT 'student',
    bio TEXT NULL,
    education_level VARCHAR(80) NULL,
    preferred_language VARCHAR(40) NOT NULL DEFAULT 'English',
    daily_learning_goal_mins INT NOT NULL DEFAULT 30,
    avatar_url VARCHAR(255) NULL,
    study_streak INT NOT NULL DEFAULT 0,
    last_active_date DATE NULL,
    reset_token VARCHAR(128) NULL,
    reset_token_expires_at DATETIME NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_users_email (email),
    INDEX idx_users_username (username)
) ENGINE=InnoDB;

-- 2. study_materials
CREATE TABLE IF NOT EXISTS study_materials (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    title VARCHAR(255) NOT NULL,
    original_filename VARCHAR(255) NOT NULL,
    stored_filename VARCHAR(255) NOT NULL,
    file_path VARCHAR(500) NOT NULL,
    file_type VARCHAR(20) NOT NULL,
    file_size BIGINT NOT NULL DEFAULT 0,
    subject VARCHAR(120) NULL,
    extracted_text LONGTEXT NULL,
    word_count INT NOT NULL DEFAULT 0,
    page_count INT NOT NULL DEFAULT 0,
    status VARCHAR(40) NOT NULL DEFAULT 'processed',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_materials_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_materials_user (user_id),
    INDEX idx_materials_subject (subject)
) ENGINE=InnoDB;

-- 3. notes
CREATE TABLE IF NOT EXISTS notes (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    material_id INT NULL,
    title VARCHAR(255) NOT NULL,
    note_type VARCHAR(50) NOT NULL DEFAULT 'short',
    subject VARCHAR(120) NULL,
    topic VARCHAR(180) NULL,
    language VARCHAR(40) NOT NULL DEFAULT 'English',
    content LONGTEXT NOT NULL,
    is_saved BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_notes_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_notes_material FOREIGN KEY (material_id) REFERENCES study_materials(id) ON DELETE SET NULL,
    INDEX idx_notes_user (user_id),
    INDEX idx_notes_type (note_type)
) ENGINE=InnoDB;

-- 4. flashcards
CREATE TABLE IF NOT EXISTS flashcards (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    material_id INT NULL,
    subject VARCHAR(120) NULL,
    topic VARCHAR(180) NOT NULL DEFAULT 'General',
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    status ENUM('new', 'understood', 'revision') NOT NULL DEFAULT 'new',
    review_count INT NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_flashcards_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_flashcards_material FOREIGN KEY (material_id) REFERENCES study_materials(id) ON DELETE SET NULL,
    INDEX idx_flashcards_user_topic (user_id, topic)
) ENGINE=InnoDB;

-- 5. quizzes
CREATE TABLE IF NOT EXISTS quizzes (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    material_id INT NULL,
    title VARCHAR(255) NOT NULL,
    subject VARCHAR(120) NULL,
    topic VARCHAR(180) NULL,
    difficulty ENUM('Easy', 'Medium', 'Hard') NOT NULL DEFAULT 'Medium',
    time_limit_seconds INT NOT NULL DEFAULT 600,
    question_count INT NOT NULL DEFAULT 5,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_quizzes_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_quizzes_material FOREIGN KEY (material_id) REFERENCES study_materials(id) ON DELETE SET NULL,
    INDEX idx_quizzes_user (user_id)
) ENGINE=InnoDB;

-- 6. quiz_questions
CREATE TABLE IF NOT EXISTS quiz_questions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    quiz_id INT NOT NULL,
    question_text TEXT NOT NULL,
    option_a VARCHAR(500) NOT NULL,
    option_b VARCHAR(500) NOT NULL,
    option_c VARCHAR(500) NOT NULL,
    option_d VARCHAR(500) NOT NULL,
    correct_option CHAR(1) NOT NULL,
    explanation TEXT NULL,
    topic VARCHAR(180) NULL,
    CONSTRAINT fk_quiz_questions_quiz FOREIGN KEY (quiz_id) REFERENCES quizzes(id) ON DELETE CASCADE,
    INDEX idx_quiz_questions_quiz (quiz_id)
) ENGINE=InnoDB;

-- 7. quiz_attempts
CREATE TABLE IF NOT EXISTS quiz_attempts (
    id INT AUTO_INCREMENT PRIMARY KEY,
    quiz_id INT NOT NULL,
    user_id INT NOT NULL,
    score INT NOT NULL DEFAULT 0,
    total_questions INT NOT NULL DEFAULT 0,
    percentage DECIMAL(5,2) NOT NULL DEFAULT 0.00,
    time_taken_seconds INT NOT NULL DEFAULT 0,
    answers_json JSON NULL,
    weak_topics_json JSON NULL,
    completed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_quiz_attempts_quiz FOREIGN KEY (quiz_id) REFERENCES quizzes(id) ON DELETE CASCADE,
    CONSTRAINT fk_quiz_attempts_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_quiz_attempts_user (user_id)
) ENGINE=InnoDB;

-- 8. study_plans
CREATE TABLE IF NOT EXISTS study_plans (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    title VARCHAR(255) NOT NULL,
    exam_date DATE NOT NULL,
    subjects_json JSON NOT NULL,
    topics_json JSON NOT NULL,
    daily_hours DECIMAL(4,2) NOT NULL DEFAULT 2.00,
    availability_notes VARCHAR(255) NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_study_plans_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_study_plans_user (user_id)
) ENGINE=InnoDB;

-- 9. study_tasks
CREATE TABLE IF NOT EXISTS study_tasks (
    id INT AUTO_INCREMENT PRIMARY KEY,
    plan_id INT NOT NULL,
    user_id INT NOT NULL,
    subject VARCHAR(120) NOT NULL,
    topic VARCHAR(180) NOT NULL,
    task_date DATE NOT NULL,
    time_slot VARCHAR(60) NULL,
    duration_minutes INT NOT NULL DEFAULT 45,
    task_type ENUM('study', 'revision', 'quiz', 'practice') NOT NULL DEFAULT 'study',
    goal_description TEXT NULL,
    is_completed BOOLEAN NOT NULL DEFAULT FALSE,
    completed_at DATETIME NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_study_tasks_plan FOREIGN KEY (plan_id) REFERENCES study_plans(id) ON DELETE CASCADE,
    CONSTRAINT fk_study_tasks_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_study_tasks_user_date (user_id, task_date)
) ENGINE=InnoDB;

-- 10. revision_topics
CREATE TABLE IF NOT EXISTS revision_topics (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    subject VARCHAR(120) NOT NULL,
    topic VARCHAR(180) NOT NULL,
    priority ENUM('high', 'medium', 'low') NOT NULL DEFAULT 'medium',
    mastery_score DECIMAL(5,2) NOT NULL DEFAULT 50.00,
    source VARCHAR(40) NOT NULL DEFAULT 'manual',
    status ENUM('pending', 'in_progress', 'completed') NOT NULL DEFAULT 'pending',
    next_revision_date DATE NULL,
    last_revised_at DATETIME NULL,
    notes TEXT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_revision_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_revision_user_status (user_id, status)
) ENGINE=InnoDB;

-- 11. chat_history
CREATE TABLE IF NOT EXISTS chat_history (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    material_id INT NULL,
    session_id VARCHAR(64) NOT NULL DEFAULT 'default',
    role ENUM('user', 'assistant') NOT NULL,
    language VARCHAR(40) NOT NULL DEFAULT 'English',
    message LONGTEXT NOT NULL,
    grounded_in_material BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_chat_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_chat_material FOREIGN KEY (material_id) REFERENCES study_materials(id) ON DELETE SET NULL,
    INDEX idx_chat_user_session (user_id, session_id)
) ENGINE=InnoDB;

-- 12. user_progress
CREATE TABLE IF NOT EXISTS user_progress (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    activity_date DATE NOT NULL,
    topics_completed INT NOT NULL DEFAULT 0,
    notes_generated INT NOT NULL DEFAULT 0,
    quizzes_completed INT NOT NULL DEFAULT 0,
    flashcards_reviewed INT NOT NULL DEFAULT 0,
    study_minutes INT NOT NULL DEFAULT 0,
    reels_watched INT NOT NULL DEFAULT 0,
    tasks_completed INT NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_progress_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    UNIQUE KEY uq_user_progress_day (user_id, activity_date)
) ENGINE=InnoDB;

-- 13. reel_categories
CREATE TABLE IF NOT EXISTS reel_categories (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(120) NOT NULL UNIQUE,
    slug VARCHAR(120) NOT NULL UNIQUE,
    description VARCHAR(255) NULL,
    icon VARCHAR(60) NULL,
    color VARCHAR(30) NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- 14. creator_profiles
CREATE TABLE IF NOT EXISTS creator_profiles (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL UNIQUE,
    display_name VARCHAR(120) NOT NULL,
    headline VARCHAR(200) NULL,
    bio TEXT NULL,
    expertise_subjects VARCHAR(255) NULL,
    is_verified BOOLEAN NOT NULL DEFAULT FALSE,
    followers_count INT NOT NULL DEFAULT 0,
    total_views INT NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_creator_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 15. reels
CREATE TABLE IF NOT EXISTS reels (
    id INT AUTO_INCREMENT PRIMARY KEY,
    creator_id INT NOT NULL,
    category_id INT NOT NULL,
    title VARCHAR(200) NOT NULL,
    description TEXT NULL,
    hashtags VARCHAR(255) NULL,
    video_url VARCHAR(500) NOT NULL,
    thumbnail_url VARCHAR(500) NULL,
    captions_text TEXT NULL,
    duration_seconds INT NOT NULL DEFAULT 60,
    difficulty VARCHAR(40) NOT NULL DEFAULT 'Beginner',
    language VARCHAR(40) NOT NULL DEFAULT 'English',
    is_published BOOLEAN NOT NULL DEFAULT TRUE,
    views_count INT NOT NULL DEFAULT 0,
    likes_count INT NOT NULL DEFAULT 0,
    saves_count INT NOT NULL DEFAULT 0,
    comments_count INT NOT NULL DEFAULT 0,
    reports_count INT NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_reels_creator FOREIGN KEY (creator_id) REFERENCES creator_profiles(id) ON DELETE CASCADE,
    CONSTRAINT fk_reels_category FOREIGN KEY (category_id) REFERENCES reel_categories(id) ON DELETE RESTRICT,
    INDEX idx_reels_category_pub (category_id, is_published),
    INDEX idx_reels_created (created_at)
) ENGINE=InnoDB;

-- 16. reel_likes
CREATE TABLE IF NOT EXISTS reel_likes (
    id INT AUTO_INCREMENT PRIMARY KEY,
    reel_id INT NOT NULL,
    user_id INT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_reel_likes_reel FOREIGN KEY (reel_id) REFERENCES reels(id) ON DELETE CASCADE,
    CONSTRAINT fk_reel_likes_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    UNIQUE KEY uq_reel_like (reel_id, user_id)
) ENGINE=InnoDB;

-- 17. reel_saves
CREATE TABLE IF NOT EXISTS reel_saves (
    id INT AUTO_INCREMENT PRIMARY KEY,
    reel_id INT NOT NULL,
    user_id INT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_reel_saves_reel FOREIGN KEY (reel_id) REFERENCES reels(id) ON DELETE CASCADE,
    CONSTRAINT fk_reel_saves_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    UNIQUE KEY uq_reel_save (reel_id, user_id)
) ENGINE=InnoDB;

-- 18. reel_comments
CREATE TABLE IF NOT EXISTS reel_comments (
    id INT AUTO_INCREMENT PRIMARY KEY,
    reel_id INT NOT NULL,
    user_id INT NOT NULL,
    comment_text TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_reel_comments_reel FOREIGN KEY (reel_id) REFERENCES reels(id) ON DELETE CASCADE,
    CONSTRAINT fk_reel_comments_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_reel_comments_reel (reel_id)
) ENGINE=InnoDB;

-- 19. reel_views
CREATE TABLE IF NOT EXISTS reel_views (
    id INT AUTO_INCREMENT PRIMARY KEY,
    reel_id INT NOT NULL,
    user_id INT NOT NULL,
    watch_duration_seconds INT NOT NULL DEFAULT 0,
    completed BOOLEAN NOT NULL DEFAULT FALSE,
    not_interested BOOLEAN NOT NULL DEFAULT FALSE,
    viewed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_reel_views_reel FOREIGN KEY (reel_id) REFERENCES reels(id) ON DELETE CASCADE,
    CONSTRAINT fk_reel_views_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_reel_views_user_reel (user_id, reel_id)
) ENGINE=InnoDB;

-- 20. user_interests
CREATE TABLE IF NOT EXISTS user_interests (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    category_id INT NULL,
    topic_keyword VARCHAR(120) NOT NULL,
    interest_score DECIMAL(6,2) NOT NULL DEFAULT 1.00,
    source VARCHAR(40) NOT NULL DEFAULT 'selected',
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_interests_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_interests_category FOREIGN KEY (category_id) REFERENCES reel_categories(id) ON DELETE SET NULL,
    INDEX idx_user_interests_user (user_id, interest_score)
) ENGINE=InnoDB;

-- 21. user_search_history
CREATE TABLE IF NOT EXISTS user_search_history (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    query_text VARCHAR(255) NOT NULL,
    category_name VARCHAR(120) NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_search_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_search_user (user_id, created_at)
) ENGINE=InnoDB;

-- 22. reel_quiz_questions
CREATE TABLE IF NOT EXISTS reel_quiz_questions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    reel_id INT NOT NULL,
    question_text TEXT NOT NULL,
    option_a VARCHAR(400) NOT NULL,
    option_b VARCHAR(400) NOT NULL,
    option_c VARCHAR(400) NOT NULL,
    option_d VARCHAR(400) NOT NULL,
    correct_option CHAR(1) NOT NULL,
    explanation TEXT NULL,
    CONSTRAINT fk_reel_quiz_reel FOREIGN KEY (reel_id) REFERENCES reels(id) ON DELETE CASCADE,
    INDEX idx_reel_quiz_reel (reel_id)
) ENGINE=InnoDB;

-- 23. reel_quiz_attempts
CREATE TABLE IF NOT EXISTS reel_quiz_attempts (
    id INT AUTO_INCREMENT PRIMARY KEY,
    reel_id INT NOT NULL,
    user_id INT NOT NULL,
    score INT NOT NULL DEFAULT 0,
    total_questions INT NOT NULL DEFAULT 0,
    answers_json JSON NULL,
    attempted_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_reel_quiz_att_reel FOREIGN KEY (reel_id) REFERENCES reels(id) ON DELETE CASCADE,
    CONSTRAINT fk_reel_quiz_att_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_reel_quiz_att_user (user_id, reel_id)
) ENGINE=InnoDB;

-- 24. user_follows
CREATE TABLE IF NOT EXISTS user_follows (
    id INT AUTO_INCREMENT PRIMARY KEY,
    follower_id INT NOT NULL,
    creator_id INT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_follows_follower FOREIGN KEY (follower_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_follows_creator FOREIGN KEY (creator_id) REFERENCES creator_profiles(id) ON DELETE CASCADE,
    UNIQUE KEY uq_user_follow (follower_id, creator_id)
) ENGINE=InnoDB;

-- 25. friend_requests
CREATE TABLE IF NOT EXISTS friend_requests (
    id INT AUTO_INCREMENT PRIMARY KEY,
    requester_id INT NOT NULL,
    recipient_id INT NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_friend_requests_requester FOREIGN KEY (requester_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_friend_requests_recipient FOREIGN KEY (recipient_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT ck_friend_requests_not_self CHECK (requester_id <> recipient_id),
    CONSTRAINT ck_friend_requests_status CHECK (status IN ('pending', 'accepted', 'declined')),
    UNIQUE KEY uq_friend_request_pair (requester_id, recipient_id),
    INDEX idx_friend_requests_incoming (recipient_id, status),
    INDEX idx_friend_requests_outgoing (requester_id, status)
) ENGINE=InnoDB;

-- 26. study_shares
CREATE TABLE IF NOT EXISTS study_shares (
    id INT AUTO_INCREMENT PRIMARY KEY,
    sender_id INT NOT NULL,
    recipient_id INT NOT NULL,
    item_type VARCHAR(10) NOT NULL,
    item_id INT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_study_shares_sender FOREIGN KEY (sender_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_study_shares_recipient FOREIGN KEY (recipient_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT ck_study_shares_item_type CHECK (item_type IN ('note', 'reel')),
    CONSTRAINT ck_study_shares_not_self CHECK (sender_id <> recipient_id),
    UNIQUE KEY uq_study_share_item (sender_id, recipient_id, item_type, item_id),
    INDEX idx_study_shares_inbox (recipient_id, created_at)
) ENGINE=InnoDB;
