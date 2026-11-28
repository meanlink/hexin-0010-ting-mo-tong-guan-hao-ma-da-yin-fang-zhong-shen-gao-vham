ALTER TABLE sealouts ADD COLUMN reason VARCHAR(20) NOT NULL DEFAULT 'regular';
ALTER TABLE sealouts ADD CONSTRAINT chk_sealout_reason CHECK (reason IN ('regular','wrong_roll'));
ALTER TABLE model_runs ADD COLUMN holdout_state VARCHAR(12) NOT NULL DEFAULT 'valid';
ALTER TABLE model_runs ADD CONSTRAINT chk_holdout_state CHECK (holdout_state IN ('valid','invalid','unverified'));
CREATE TABLE IF NOT EXISTS sample_exclusions (
    roll_code VARCHAR(18) NOT NULL,
    mark_code VARCHAR(24) NOT NULL,
    sealout_code VARCHAR(24) NOT NULL,
    excluded_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(roll_code, mark_code),
    FOREIGN KEY(roll_code) REFERENCES serial_rolls(code),
    FOREIGN KEY(mark_code) REFERENCES pipe_marks(mark_code),
    FOREIGN KEY(sealout_code) REFERENCES sealouts(code)
);
-- 每次拟合实际取用的样签：训练样张和待判样签都记，才能判断封废后哪些留验作废。
CREATE TABLE IF NOT EXISTS model_fit_samples (
    signature VARCHAR(64) NOT NULL,
    sample_code VARCHAR(64) NOT NULL,
    mark_code VARCHAR(24),
    PRIMARY KEY(signature, sample_code),
    FOREIGN KEY(signature) REFERENCES model_runs(signature)
);
CREATE INDEX idx_model_fit_mark ON model_fit_samples(mark_code);
-- 迁移前的模型没有逐张样签台账，无法确认是否用过日后封废的样签，先标待核。
UPDATE model_runs SET holdout_state = 'unverified';
