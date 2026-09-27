-- A file that was deleted must not stop the owner from uploading it again.
DROP INDEX idx_files_dedupe;
CREATE UNIQUE INDEX idx_files_dedupe
    ON files (owner_id, file_unique_id) WHERE file_unique_id IS NOT NULL AND deleted_at IS NULL;

-- purge_at:  when the janitor removes a deleted file from the channel as well.
-- purged_at: when it did. Until then a deleted file can be brought back.
-- lost_at:   the message in the channel is gone, although nobody deleted the file here.
ALTER TABLE files ADD COLUMN purge_at  TIMESTAMPTZ,
                  ADD COLUMN purged_at TIMESTAMPTZ,
                  ADD COLUMN lost_at   TIMESTAMPTZ;
UPDATE files SET purge_at = now() + interval '7 days' WHERE deleted_at IS NOT NULL;
CREATE INDEX idx_files_purge ON files (purge_at) WHERE purge_at IS NOT NULL AND purged_at IS NULL;

-- A link is claimed while its file is on the way and only used up once it arrived.
ALTER TABLE delivery_tokens ADD COLUMN claimed_at TIMESTAMPTZ;

-- Signs of life from the bots and the janitor, shown to the admin.
CREATE TABLE heartbeats (
    name     TEXT        PRIMARY KEY,
    seen_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    problem  TEXT
);
