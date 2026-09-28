-- Why a download does not count: own, bot, repeat or void. NULL: it counts.
ALTER TABLE download_events ADD COLUMN reason TEXT
    CHECK (reason IN ('own', 'bot', 'repeat', 'void'));
UPDATE download_events SET reason = CASE WHEN is_bot THEN 'bot' ELSE 'repeat' END WHERE NOT payable;
CREATE INDEX idx_download_events_repeat ON download_events (file_id, telegram_id, created_at DESC);

-- The transaction the operator paid with, so that the user can look it up.
ALTER TABLE payouts ADD COLUMN reference TEXT;
-- A rejected request used to keep the money for good.
UPDATE download_events SET payout_id = NULL
    WHERE payout_id IN (SELECT id FROM payouts WHERE status = 'rejected');

ALTER TABLE country_rates ADD CHECK (cpm_usd >= 0);

-- What admins did: money, accounts, files.
CREATE TABLE admin_log (
    id         BIGSERIAL   PRIMARY KEY,
    admin_id   BIGINT      REFERENCES admins (id) ON DELETE SET NULL,
    action     TEXT        NOT NULL,
    target     TEXT        NOT NULL DEFAULT '',
    note       TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_admin_log_time ON admin_log (created_at DESC);

-- "Bitcoin" and "bitcoin" are one payout method.
CREATE UNIQUE INDEX idx_payout_method_types_name ON payout_method_types (lower(name));
