###############################################################################
-- DB 초기화 (mamma-mia)
SET FOREIGN_KEY_CHECKS = 0;

DROP DATABASE IF EXISTS `mamma-mia`;
CREATE DATABASE `mamma-mia` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE `mamma-mia`;

###############################################################################
-- 1. users: 사용자 정보
-- 설명: 시스템 사용자 계정(로그인용)
CREATE TABLE IF NOT EXISTS `users` (
  `id` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `username` VARCHAR(150) NOT NULL UNIQUE,
  `password_hash` VARCHAR(255) NOT NULL,
  `roles` VARCHAR(255),
  `is_active` TINYINT(1) DEFAULT 1,
  `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

###############################################################################
-- 2. search_sessions: 검색 세션 및 로그
-- 설명:
--    - 검색 요청 단위(세션) 정보를 저장
--    - prompt -> raw_text로 컬럼명 변경 반영
--    - request_time 추가: 사용자가 '실시간' 검색으로 요청한 시각
--    - status 컬럼은 요청에 따라 제거됨
CREATE TABLE IF NOT EXISTS `search_sessions` (
  `id` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `search_id` VARCHAR(100) NOT NULL UNIQUE,   -- 외부/서비스 식별자 (예: UUID)
  `user_id` INT NULL,
  `raw_text` TEXT,                             -- 이전의 `prompt` 컬럼 (이름 변경)
  `cctvs` JSON,                                 -- 관련 CCTV 목록 등 JSON
  `search_start_time` DATETIME NULL,           -- 탐색 시작 시간
  `search_end_time` DATETIME NULL,             -- 탐색 종료 시간
  `request_time` DATETIME NULL,                 -- 사용자가 요청한 시각 (실시간 검색 시 전달)
  `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT `fk_search_user` FOREIGN KEY (`user_id`) REFERENCES `users`(`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

###############################################################################
-- 3. cctvs: CCTV 단말 정보 (지도상의 % 위치 포함)
-- 설명:
--    - cctv_id: 장비 고유 ID
--    - rtsp_url 컬럼은 정책상 삭제함
CREATE TABLE IF NOT EXISTS `cctvs` (
  `id` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `cctv_id` VARCHAR(100) NOT NULL UNIQUE,
  `label` VARCHAR(255),                  -- 사용자 표시명
  `location` VARCHAR(255),               -- 위치 설명(문자열)
  `x_pos` DECIMAL(5,2),                  -- 지도 상의 x축 퍼센트 위치
  `y_pos` DECIMAL(5,2),                  -- 지도 상의 y축 퍼센트 위치
  -- `rtsp_url` 컬럼은 삭제됨 (보관 정책 변경)
  `is_active` TINYINT(1) DEFAULT 1,
  `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

###############################################################################
-- 4. candidates: 과거(히스토리) 후보 메타 (한 탐색에서 나온 한 후보)
-- 설명:
--    - candidate_uuid -> event_uid로 이름 변경
--    - seen_at 컬럼 제거 (클립/이미지에서 시간 관리 권장)
--    - top_score -> siglip_score로 이름 변경
CREATE TABLE IF NOT EXISTS `candidates` (
  `id` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `event_uid` VARCHAR(100) NOT NULL UNIQUE,   -- 외부 식별자 (was candidate_uuid)
  `search_session_id` INT NULL,                 -- 어느 탐색의 결과인지 (search_sessions.id)
  `cctv_id` VARCHAR(100) NULL,                  -- 어떤 CCTV에서 발견되었는지 (cctvs.cctv_id)
  -- `seen_at` 컬럼은 제거됨 (발견 시간은 클립/이미지에 위임)
  `siglip_score` FLOAT NULL,                    -- 메인 AI의 신뢰도 (was top_score)
  `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT `fk_candidate_session` FOREIGN KEY (`search_session_id`) REFERENCES `search_sessions`(`id`) ON DELETE SET NULL,
  INDEX (`search_session_id`),
  INDEX (`cctv_id`),
  INDEX (`created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

###############################################################################
-- 5. realtime_candidates: 실시간 탐색 결과 (즉시 알림/대시보드용)
-- 설명:
--    - instance_id -> event_uid로 이름 통일
--    - clip_score, seen_at 삭제 (클립에서 시간/점수 관리)
--    - [최적화] candidate_clip_id 삭제 (candidate_clips에서 이 테이블을 참조하도록 변경)
CREATE TABLE IF NOT EXISTS `realtime_candidates` (
  `id` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `event_uid` VARCHAR(100) NOT NULL UNIQUE,   -- 외부/AI에서 주는 id (was instance_id)
  `search_session_id` INT NULL,                 -- 연관된 검색 세션 (search_sessions.id)
  `cctv_id` VARCHAR(100) NULL,                  -- 발생한 CCTV id (cctvs.cctv_id)
  -- `seen_at` 제거됨 (클립의 timestamp로 대체)
  -- `clip_score` 제거됨 (신뢰도는 candidates.siglip_score 등으로 관리 권장)
  `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT `fk_realtime_session` FOREIGN KEY (`search_session_id`) REFERENCES `search_sessions`(`id`) ON DELETE CASCADE,
  INDEX (`search_session_id`),
  INDEX (`cctv_id`),
  INDEX (`created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

###############################################################################
-- 6. candidate_images: 후보에 연결된 이미지 (썸네일 등)
-- 설명:
--    - image_path -> web_image_path로 이름 변경
--    - person_uid 제거
--    - similarity_score 컬럼 제거 (요청 반영)
CREATE TABLE IF NOT EXISTS `candidate_images` (
  `id` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `candidate_id` INT NULL,                      -- 연관된 후보(candidates.id)
  `realtime_candidate_id` INT NULL,             -- 연관된 실시간 후보(realtime_candidates.id) (nullable)
  -- `person_uid` 컬럼은 제거됨
  `web_image_path` VARCHAR(1024) NOT NULL,      -- 저장된 이미지 경로(URL 또는 FS 경로)
  -- `similarity_score` 컬럼은 요청에 따라 제거됨
  `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT `fk_img_candidate` FOREIGN KEY (`candidate_id`) REFERENCES `candidates`(`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_img_realtime` FOREIGN KEY (`realtime_candidate_id`) REFERENCES `realtime_candidates`(`id`) ON DELETE CASCADE,
  INDEX (`candidate_id`),
  INDEX (`realtime_candidate_id`),
  INDEX (`created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

###############################################################################
-- 7. candidate_clips: 후보 관련 클립(동영상) 메타
-- 설명:
--    - clip_path -> web_clip_path로 이름 변경
--    - origin(enum) 대신 priority(TINYINT) 사용: 1=실시간, 2=과거 (정수로 외부에서 들어옴)
CREATE TABLE IF NOT EXISTS `candidate_clips` (
  `id` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `candidate_id` INT NULL,                     -- [수정] 실시간 후보 지원을 위해 NOT NULL 제거
  `realtime_candidate_id` INT NULL,            -- [추가] 실시간 후보군(realtime_candidates.id) 연결용 외래키
  `web_clip_path` VARCHAR(1024) NOT NULL,      -- 클립 파일 경로 (웹 접근용)
  `clip_start_time` DATETIME NULL,              -- 클립 내 시작 타임스탬프(원본 기준)
  `clip_end_time` DATETIME NULL,
  `duration_sec` FLOAT NULL,                    -- 클립 영상 길이(초 단위)
  `thumbnail_image_id` INT NULL,                -- candidate_images.id를 참조하는 썸네일
  `priority` TINYINT NOT NULL DEFAULT 2,        -- 1=실시간, 2=과거 
  `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT `fk_clip_candidate` FOREIGN KEY (`candidate_id`) REFERENCES `candidates`(`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_clip_realtime` FOREIGN KEY (`realtime_candidate_id`) REFERENCES `realtime_candidates`(`id`) ON DELETE CASCADE, -- [추가] 실시간 외래키 제약
  CONSTRAINT `fk_clip_thumbnail_image` FOREIGN KEY (`thumbnail_image_id`) REFERENCES `candidate_images`(`id`) ON DELETE SET NULL,
  INDEX (`candidate_id`),
  INDEX (`realtime_candidate_id`),             -- [추가] 실시간 후보 인덱스
  INDEX (`thumbnail_image_id`),
  INDEX (`priority`),
  INDEX (`created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

###############################################################################
-- 8. audit_logs: 감사 로그 (CCTV CRUD 등)
-- 설명: 감사 추적(로그 보존 목적)
CREATE TABLE IF NOT EXISTS `audit_logs` (
  `id` INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `user_id` INT NULL,
  `user_name` VARCHAR(150) NULL,
  `action_type` VARCHAR(100),               -- 'CREATE', 'UPDATE', 'DELETE' 등
  `resource` VARCHAR(255),                  -- 리소스명(e.g., 'CCTV')
  `resource_id` VARCHAR(255),               -- 리소스 식별자
  `details` TEXT,                           -- 변경 내용(필요 시 JSON)
  `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT `fk_audit_user` FOREIGN KEY (`user_id`) REFERENCES `users`(`id`) ON DELETE SET NULL,
  INDEX (`user_id`),
  INDEX (`created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

###############################################################################
-- [최적화] 순환 참조 제거에 따라 하단 ALTER TABLE `realtime_candidates` 구문은 삭제되었습니다.
###############################################################################


SET FOREIGN_KEY_CHECKS = 1;