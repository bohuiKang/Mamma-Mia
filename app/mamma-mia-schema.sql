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
  `cctvs` JSON,                          -- 전용 JSON 처리 로직 적용 대상
  `search_start_time` DATETIME,            -- 탐색 시작 범위
  `search_end_time` DATETIME,              -- 탐색 종료 범위
  `status` VARCHAR(50),
  `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT `fk_search_user` FOREIGN KEY (`user_id`) REFERENCES `users`(`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

###############################################################################
-- 4. cctv: CCTV 단말 정보 ( 지도 % 위치 포함)
CREATE TABLE IF NOT EXISTS `cctvs` (
  `id` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `cctv_id` VARCHAR(100) NOT NULL UNIQUE,
  `label` VARCHAR(255),                  -- 사용자 표기명
  `location` VARCHAR(255),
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
  `action_type` VARCHAR(100),              -- 'CREATE', 'UPDATE', 'DELETE'
  `resource` VARCHAR(255),                -- 'CCTV'
  `resource_id` VARCHAR(255),              -- CCTV ID 등
  `details` TEXT,                          -- 수정 내역 JSON
  `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT `fk_audit_user` FOREIGN KEY (`user_id`) REFERENCES `users`(`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

###############################################################################
-- 6. candidates: 과거(히스토리) 후보군 메타 정보 (한 탐색에서 나온 한 후보)
CREATE TABLE IF NOT EXISTS `candidates` (
  `id` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `candidate_uuid` VARCHAR(100) NOT NULL UNIQUE, -- 외부에서 참조할 식별자
  `search_session_id` INT NULL,                    -- 어느 탐색(세션)의 결과인지
  `cctv_id` VARCHAR(100) NULL,                    -- 어떤 CCTV에서 발견되었는지 (cctv.cctv_id)
  `seen_at` DATETIME NULL,                        -- 발견 시간(이미지의 타임스탬프)
  `top_score` FLOAT NULL,                         -- 메인 AI가 준 신뢰도(최고값)
  `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT `fk_candidate_session` FOREIGN KEY (`search_session_id`) REFERENCES `search_sessions`(`id`) ON DELETE SET NULL,
  INDEX (`search_session_id`),
  INDEX (`cctv_id`),
  INDEX (`seen_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

###############################################################################
-- 9. realtime_candidates: 실시간 탐색 결과 (즉시 알람용)
-- (candidate_images에서 참조하기 위해 위치를 7번 앞으로 당겼습니다)
CREATE TABLE IF NOT EXISTS `realtime_candidates` (
  `id` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `instance_id` VARCHAR(100) NOT NULL UNIQUE, -- AI 규격의 instance_id 매핑
  `search_session_id` INT NULL,
  `cctv_id` VARCHAR(100) NULL,
  `seen_at` DATETIME NULL,                    -- timestamp 매핑
  `top_score` FLOAT NULL,                     -- clip_score 매핑
  `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT `fk_realtime_session` FOREIGN KEY (`search_session_id`) REFERENCES `search_sessions`(`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

###############################################################################
-- 7. candidate_images: 후보군에 연결된 이미지
CREATE TABLE IF NOT EXISTS `candidate_images` (
  `id` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `candidate_id` INT NULL,                        -- 과거 후보군 참조 (NULL 허용으로 변경)
  `realtime_candidate_id` INT NULL,               -- 실시간 후보군 참조용 추가
  `person_uid` VARCHAR(100) NULL,                 -- 동일 인물 식별 UID (유사도 검색/그룹핑용)
  `image_path` VARCHAR(1024) NOT NULL,            -- 저장된 이미지 URL / FS 경로 / S3 경로
  `similarity_score` FLOAT NULL,                  -- (선택) 메인AI가 준 유사도(리스트 정렬 후보)
  `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT `fk_img_candidate` FOREIGN KEY (`candidate_id`) REFERENCES `candidates`(`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_img_realtime` FOREIGN KEY (`realtime_candidate_id`) REFERENCES `realtime_candidates`(`id`) ON DELETE CASCADE,
  INDEX (`candidate_id`),
  INDEX (`realtime_candidate_id`),
  INDEX (`person_uid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

###############################################################################
-- 8. candidate_clips: 후보군 관련 클립(동영상) 메타
CREATE TABLE IF NOT EXISTS `candidate_clips` (
  `id` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `candidate_id` INT NOT NULL,
  `clip_path` VARCHAR(1024) NOT NULL,             -- 클립 파일 경로
  `clip_start_time` DATETIME NULL,                -- 클립 내 시작 타임스탬프(원본 대비)
  `clip_end_time` DATETIME NULL,
  `duration_sec` FLOAT NULL,                        -- 클립 길이(초)를 나타내는 실수형
  `thumbnail_image_id` INT NULL,                  -- candidate_images.id 를 참조하는 썸네일 이미지(재활용)
  `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT `fk_clip_candidate` FOREIGN KEY (`candidate_id`) REFERENCES `candidates`(`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_clip_thumbnail_image` FOREIGN KEY (`thumbnail_image_id`) REFERENCES `candidate_images`(`id`) ON DELETE SET NULL,
  INDEX (`candidate_id`),
  INDEX (`thumbnail_image_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

SET FOREIGN_KEY_CHECKS = 1;