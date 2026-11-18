-- Uploaded files live here, not on disk: the host wipes its disk on every deploy.
-- name is what resume_path, win_files.path and post image URLs already hold.
CREATE TABLE files (
  name         VARCHAR(64)  NOT NULL PRIMARY KEY,
  content_type VARCHAR(100) NOT NULL,
  is_public    BOOLEAN      NOT NULL DEFAULT FALSE, -- only post images: served at /uploads
  data         LONGBLOB     NOT NULL,
  created_at   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
);
