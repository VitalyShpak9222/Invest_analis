-- Выполните один раз, если база уже создана до добавления подтверждения email.
ALTER TABLE users ADD COLUMN IF NOT EXISTS verification_token VARCHAR(255);
ALTER TABLE users ADD COLUMN IF NOT EXISTS verification_token_expires TIMESTAMP WITH TIME ZONE;
CREATE INDEX IF NOT EXISTS ix_users_verification_token ON users (verification_token);
