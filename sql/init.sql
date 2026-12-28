-- 文档在线管理系统（doc_platform）MySQL 8.4 初始化脚本
CREATE DATABASE IF NOT EXISTS `doc_platform`
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_unicode_ci;

USE `doc_platform`;

-- 1. 用户表
CREATE TABLE IF NOT EXISTS `users` (
  `id`            BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '用户主键',
  `username`      VARCHAR(50)     NOT NULL COMMENT '登录用户名（唯一）',
  `password_hash` VARCHAR(255)    NOT NULL COMMENT 'bcrypt 加盐密码哈希',
  `nickname`      VARCHAR(80)     NOT NULL DEFAULT '' COMMENT '用户昵称',
  `email`         VARCHAR(120)    NOT NULL DEFAULT '' COMMENT '电子邮箱',
  `department`    VARCHAR(80)     NOT NULL DEFAULT '默认团队' COMMENT '所属部门/小组',
  `role`          ENUM('admin', 'user') NOT NULL DEFAULT 'user' COMMENT '角色',
  `bio`           VARCHAR(255)    NOT NULL DEFAULT '' COMMENT '个人简介',
  `created_at`    DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '注册时间',
  `updated_at`    DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_users_username` (`username`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户表';

-- 2. 会话表（服务端持久化会话管理，支持登出立即吊销与过期校验）
CREATE TABLE IF NOT EXISTS `user_sessions` (
  `id`          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '会话主键',
  `session_id`  VARCHAR(128)    NOT NULL COMMENT '随机安全会话令牌',
  `user_id`     BIGINT UNSIGNED NOT NULL COMMENT '关联用户ID',
  `ip_address`  VARCHAR(64)     NOT NULL DEFAULT '' COMMENT '登录客户端IP',
  `user_agent`  VARCHAR(255)    NOT NULL DEFAULT '' COMMENT '客户端浏览器标识',
  `protocol`    VARCHAR(16)     NOT NULL DEFAULT 'http' COMMENT '登录协议(http/https)',
  `expires_at`  DATETIME        NOT NULL COMMENT '过期时间',
  `revoked`     TINYINT(1)      NOT NULL DEFAULT 0 COMMENT '是否已注销(0否/1是)',
  `created_at`  DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_sessions_sid` (`session_id`),
  KEY `idx_sessions_user` (`user_id`),
  CONSTRAINT `fk_sessions_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户会话表';

-- 3. 文档表（核心业务：在线编辑、Markdown 预览、上传下载、自定义元数据 HTML 预览）
CREATE TABLE IF NOT EXISTS `documents` (
  `id`                BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '文档主键',
  `owner_id`          BIGINT UNSIGNED NOT NULL COMMENT '文档作者ID',
  `title`             VARCHAR(200)    NOT NULL COMMENT '文档标题',
  `category`          VARCHAR(60)     NOT NULL DEFAULT '未分类' COMMENT '文档分类',
  `tags`              VARCHAR(200)    NOT NULL DEFAULT '' COMMENT '标签（逗号分隔）',
  `content`           LONGTEXT        NOT NULL COMMENT 'Markdown 正文内容',
  `custom_attributes` JSON            NULL COMMENT '自定义HTML导出元数据属性(JSON键值对象)',
  `original_filename` VARCHAR(255)    NOT NULL DEFAULT '' COMMENT '原始上传文件名',
  `is_public`         TINYINT(1)      NOT NULL DEFAULT 1 COMMENT '是否团队可见(1公开/0私有)',
  `created_at`        DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`        DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '最后修改时间',
  PRIMARY KEY (`id`),
  KEY `idx_docs_owner` (`owner_id`),
  KEY `idx_docs_category` (`category`),
  CONSTRAINT `fk_docs_owner` FOREIGN KEY (`owner_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='在线文档表';

-- 4. 用户操作记录表（安全审计）
CREATE TABLE IF NOT EXISTS `operation_logs` (
  `id`          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '日志主键',
  `user_id`     BIGINT UNSIGNED NULL COMMENT '操作用户ID（删除用户后保留记录）',
  `username`    VARCHAR(50)     NOT NULL DEFAULT 'anonymous' COMMENT '操作用户名快照',
  `action`      VARCHAR(64)     NOT NULL COMMENT '操作类型（LOGIN/CREATE_DOC等）',
  `method`      VARCHAR(12)     NOT NULL DEFAULT '' COMMENT 'HTTP方法',
  `uri`         VARCHAR(255)    NOT NULL DEFAULT '' COMMENT '请求URI',
  `protocol`    VARCHAR(16)     NOT NULL DEFAULT 'http' COMMENT '访问协议(http/https)',
  `ip_address`  VARCHAR(64)     NOT NULL DEFAULT '' COMMENT '客户端IP',
  `status_code` INT             NOT NULL DEFAULT 200 COMMENT '响应状态码',
  `detail`      VARCHAR(500)    NOT NULL DEFAULT '' COMMENT '操作详情摘要',
  `created_at`  DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '操作时间',
  PRIMARY KEY (`id`),
  KEY `idx_logs_user` (`user_id`),
  KEY `idx_logs_created` (`created_at`),
  CONSTRAINT `fk_logs_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户操作审计日志表';
