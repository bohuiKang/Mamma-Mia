-- backend/flask/schema.sql
-- Mia Search DB schema (recommended)
-- WARNING: This file WILL DROP the existing 'mia_search_db' database.
-- Backup before running:
--   mysqldump -u root -p mia_search_db > mia_search_db_backup.sql
--
-- Run:
--   mysql -u root -p < backend/flask/schema.sql

###############################################################################
-- 안전: 외래키 검사 잠시 해제 (테이블 생성 순서 문제 예방)
SET FOREIGN_KEY_CHECKS = 0;
###############################################################################

-- 기존 DB 삭제 (주의: 데이터 모두 삭제)
DROP DATABASE IF EXISTS `mia_search_db`;

-- DB 생성
CREATE DATABASE `mia_search_db`
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE `mia_search_db`;

###############################################################################
-- users: 시스템 사용자 정보 (기본 테이블)
CREATE TABLE IF NOT EXISTS `users` (
  `id` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `username` VARCHAR(150) NOT NULL UNIQUE,
  `password_hash` VARCHAR(255) NOT NULL,
  `roles` VARCHAR(255),
  `is_active` TINYINT(1) DEFAULT 1,
  `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
###############################################################################

-- search_sessions: 하나의 탐색 시도(세션)
CREATE TABLE IF NOT EXISTS `search_sessions` (
  `id` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `search_id` VARCHAR(100) NOT NULL UNIQUE,
  `user_id` INT,
  `prompt` TEXT,
  `filters` JSON,
  `status` VARCHAR(50),
  `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP,
  INDEX `idx_search_user` (`user_id`, `created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
###############################################################################

-- cameras: 카메라 메타
CREATE TABLE IF NOT EXISTS `cameras` (
  `id` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `camera_id` VARCHAR(100) NOT NULL UNIQUE,
  `label` VARCHAR(255),
  `location` VARCHAR(255),
  `rtsp_url` TEXT,
  `is_active` TINYINT(1) DEFAULT 1
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
###############################################################################

-- candidates: 탐지된 후보(검색 결과)
CREATE TABLE IF NOT EXISTS `candidates` (
  `id` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `candidate_id` VARCHAR(100),
  `camera_id` VARCHAR(100),
  `score` FLOAT,
  `timestamp` DATETIME,
  `meta` JSON,
  `search_session_id` INT,
  INDEX `idx_candidates_camera` (`camera_id`),
  INDEX `idx_candidates_cid` (`candidate_id`),
  CONSTRAINT `fk_candidate_session` FOREIGN KEY (`search_session_id`) REFERENCES `search_sessions`(`id`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
###############################################################################

-- media: 이미지/비디오 메타 (polymorphic)
CREATE TABLE IF NOT EXISTS `media` (
  `id` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `object_id` INT,
  `object_type` VARCHAR(50),
  `url` TEXT,
  `storage_path` VARCHAR(500),
  `mime` VARCHAR(100),
  `width` INT,
  `height` INT,
  `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP,
  INDEX `idx_media_obj` (`object_id`, `object_type`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
###############################################################################

-- favorites: 사용자의 즐겨찾기 (user_id와 candidate_id는 정수 FK)
CREATE TABLE IF NOT EXISTS `favorites` (
  `id` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `user_id` INT NOT NULL,
  `candidate_id` INT NOT NULL,
  `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY `uni_user_candidate` (`user_id`, `candidate_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
###############################################################################

-- audit_logs: 감사/보안 로그
-- user_id is INT and references users.id (preferred design).
-- user_name is a denormalized snapshot for easy human reading.
CREATE TABLE IF NOT EXISTS `audit_logs` (
  `id` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `user_id` INT NULL,                           -- FK -> users.id (nullable)
  `user_name` VARCHAR(150) NULL,                -- snapshot of username for readability
  `role` VARCHAR(100),
  `action` VARCHAR(255),
  `action_type` VARCHAR(100),
  `resource` VARCHAR(255),
  `resource_id` VARCHAR(255),
  `status` VARCHAR(50),
  `details` TEXT,
  `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP,
  INDEX `idx_audit_user` (`user_id`),
  INDEX `idx_audit_res_id` (`resource`, `resource_id`),
  INDEX `idx_audit_time` (`created_at`),
  CONSTRAINT `fk_audit_user` FOREIGN KEY (`user_id`) REFERENCES `users`(`id`) ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
###############################################################################

-- 외래키 설정 (users PK가 있어야 참조 가능)
-- favorites.user_id -> users.id
ALTER TABLE `favorites`
  ADD CONSTRAINT `fk_fav_user` FOREIGN KEY (`user_id`) REFERENCES `users`(`id`) ON DELETE CASCADE ON UPDATE CASCADE;

-- favorites.candidate_id -> candidates.id
ALTER TABLE `favorites`
  ADD CONSTRAINT `fk_fav_candidate` FOREIGN KEY (`candidate_id`) REFERENCES `candidates`(`id`) ON DELETE CASCADE ON UPDATE CASCADE;

-- search_sessions.user_id -> users.id
ALTER TABLE `search_sessions`
  ADD CONSTRAINT `fk_search_user` FOREIGN KEY (`user_id`) REFERENCES `users`(`id`) ON DELETE SET NULL ON UPDATE CASCADE;

-- (주의) audit_logs의 FK는 이미 CREATE TABLE에서 정의했으므로 여기선 다시 추가하지 않습니다.

###############################################################################
-- 외래키 검사 다시 활성화
SET FOREIGN_KEY_CHECKS = 1;
###############################################################################

-- Optional: 애플리케이션 전용 사용자 생성 (주석해제 후 비밀번호 변경)
-- NOTE: generate password
