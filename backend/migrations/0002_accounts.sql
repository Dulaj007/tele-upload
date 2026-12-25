-- Two handles that only differ in capital letters are the same name at the login.
-- The older account keeps it, a younger one gets the name made from its Telegram ID.
UPDATE users SET handle = 'u' || telegram_id
 WHERE EXISTS (SELECT 1 FROM users older
                WHERE lower(older.handle) = lower(users.handle) AND older.id < users.id);
CREATE UNIQUE INDEX idx_users_handle ON users (lower(handle));

-- From here on only the hash of a session is stored. Open sessions stay valid.
UPDATE sessions SET token = encode(sha256(convert_to(token, 'UTF8')), 'hex');
UPDATE admin_sessions SET token = encode(sha256(convert_to(token, 'UTF8')), 'hex');

-- Links from the upload bot to set a new password, usable once.
CREATE TABLE password_links (
    token_hash  TEXT        PRIMARY KEY,
    user_id     BIGINT      NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    expires_at  TIMESTAMPTZ NOT NULL
);
