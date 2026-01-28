###############################################################################
-- 1. DB 초기화 (mamma-mia)
SET FOREIGN_KEY_CHECKS = 0;
DROP DATABASE IF EXISTS `mamma-mia`;
CREATE DATABASE `mamma-mia` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE `mamma-mia`;

###############################################################################
-- 2. users: 사용자 정보
CREATE TABLE IF NOT EXISTS `users` (
  `id` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `username` VARCHAR(150) NOT NULL UNIQUE,
  `password_hash` VARCHAR(255) NOT NULL,
  `roles` VARCHAR(255),
  `is_active` TINYINT(1) DEFAULT 1,
  `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

###############################################################################
-- 3. search_sessions: 검색 세션 및 로그
CREATE TABLE IF NOT EXISTS `search_sessions` (
  `id` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `search_id` VARCHAR(100) NOT NULL UNIQUE,
  `user_id` INT,
  `prompt` TEXT,
  `cameras` JSON,                         -- 전용 JSON 처리 로직 적용 대상
  `search_start_time` DATETIME,           -- 탐색 시작 범위
  `search_end_time` DATETIME,             -- 탐색 종료 범위
  `status` VARCHAR(50),
  `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT `fk_search_user` FOREIGN KEY (`user_id`) REFERENCES `users`(`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

###############################################################################
-- 4. cameras: CCTV 단말 정보 (위경도 + 지도 % 위치 모두 포함)
CREATE TABLE IF NOT EXISTS `cameras` (
  `id` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `camera_id` VARCHAR(100) NOT NULL UNIQUE,
  `label` VARCHAR(255),
  `location` VARCHAR(255),
  -- 실제 지도(Google Maps 등)용 좌표
  `latitude` DECIMAL(10, 8),              -- latitude (lat)
  `longitude` DECIMAL(11, 8),             -- longitude (lng)
  -- 평면 지도 이미지 상의 % 위치 (프론트엔드 마커 배치용)
  `x_pos` DECIMAL(5, 2),                  -- 지도 상의 x축 % 위치
  `y_pos` DECIMAL(5, 2),                  -- 지도 상의 y축 % 위치
  `rtsp_url` TEXT,
  `is_active` TINYINT(1) DEFAULT 1
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

###############################################################################
-- 5. audit_logs: 감사 로그 (CCTV CRUD 로그 등)
CREATE TABLE IF NOT EXISTS `audit_logs` (
  `id` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `user_id` INT NULL,
  `user_name` VARCHAR(150) NULL,
  `action_type` VARCHAR(100),             -- 'CREATE', 'UPDATE', 'DELETE'
  `resource` VARCHAR(255),                -- 'CCTV'
  `resource_id` VARCHAR(255),             -- CCTV ID 등
  `details` TEXT,                         -- 수정 내역 JSON
  `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT `fk_audit_user` FOREIGN KEY (`user_id`) REFERENCES `users`(`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

SET FOREIGN_KEY_CHECKS = 1;