-- Run this SQL against your OceanBase MySQL-compatible endpoint
CREATE TABLE IF NOT EXISTS code_embeddings (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  source VARCHAR(512) NOT NULL,
  snippet TEXT,
  embedding TEXT NOT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uq_source (source(255))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
