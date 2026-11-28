CREATE TABLE IF NOT EXISTS serial_rolls (
    code VARCHAR(18) PRIMARY KEY,
    label VARCHAR(60) NOT NULL,
    from_num INT NOT NULL,
    to_num INT NOT NULL,
    CHECK (from_num BETWEEN 1 AND 99999),
    CHECK (to_num BETWEEN from_num AND 99999)
);
CREATE TABLE IF NOT EXISTS serial_cells (
    roll_code VARCHAR(18) NOT NULL,
    ordinal_num INT NOT NULL,
    cell_state VARCHAR(14) NOT NULL,
    machine VARCHAR(8),
    PRIMARY KEY(roll_code, ordinal_num),
    FOREIGN KEY(roll_code) REFERENCES serial_rolls(code),
    CHECK (cell_state IN ('available','issued','marked','retained','quarantine','void')),
    CHECK ((cell_state='available' AND machine IS NULL)
        OR (cell_state<>'available' AND machine IS NOT NULL AND machine IN ('M-A','M-B')))
);
CREATE TABLE IF NOT EXISTS pipe_marks (
    mark_code VARCHAR(24) PRIMARY KEY,
    roll_code VARCHAR(18) NOT NULL,
    ordinal_num INT NOT NULL,
    machine VARCHAR(8) NOT NULL CHECK (machine IN ('M-A','M-B')),
    pipe_alias VARCHAR(30) NOT NULL,
    glare_pct DOUBLE NOT NULL CHECK (glare_pct BETWEEN 0 AND 100),
    confidence DOUBLE NOT NULL CHECK (confidence BETWEEN 0 AND 1),
    offset_mm DOUBLE NOT NULL CHECK (offset_mm BETWEEN 0 AND 10),
    missing_ticks INT NOT NULL CHECK (missing_ticks BETWEEN 0 AND 12),
    contrast DOUBLE NOT NULL CHECK (contrast BETWEEN 0 AND 1),
    mark_state VARCHAR(14) NOT NULL CHECK (mark_state IN ('pending','accepted','scrapped')),
    review_note VARCHAR(240) NOT NULL DEFAULT '',
    reviewed_by VARCHAR(150),
    UNIQUE(roll_code, ordinal_num),
    FOREIGN KEY(roll_code, ordinal_num) REFERENCES serial_cells(roll_code, ordinal_num),
    CHECK (mark_state='pending' OR (review_note<>'' AND reviewed_by IS NOT NULL))
);
CREATE TABLE IF NOT EXISTS reference_impressions (
    reference_code VARCHAR(30) PRIMARY KEY,
    roll_code VARCHAR(18) NOT NULL,
    glare_pct DOUBLE NOT NULL,
    confidence DOUBLE NOT NULL,
    offset_mm DOUBLE NOT NULL,
    missing_ticks INT NOT NULL,
    contrast DOUBLE NOT NULL,
    defect INT NOT NULL CHECK (defect IN (0,1)),
    FOREIGN KEY(roll_code) REFERENCES serial_rolls(code)
);
CREATE TABLE IF NOT EXISTS model_runs (
    signature VARCHAR(64) PRIMARY KEY,
    roll_code VARCHAR(18) NOT NULL,
    evaluation TEXT NOT NULL,
    fitted_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    FOREIGN KEY(roll_code) REFERENCES serial_rolls(code)
);
CREATE TABLE IF NOT EXISTS mark_risks (
    signature VARCHAR(64) NOT NULL,
    mark_code VARCHAR(24) NOT NULL,
    risk DOUBLE NOT NULL CHECK (risk BETWEEN 0 AND 1),
    PRIMARY KEY(signature,mark_code),
    FOREIGN KEY(signature) REFERENCES model_runs(signature),
    FOREIGN KEY(mark_code) REFERENCES pipe_marks(mark_code)
);
CREATE TABLE IF NOT EXISTS sealouts (
    code VARCHAR(24) PRIMARY KEY,
    roll_code VARCHAR(18) NOT NULL,
    first_num INT NOT NULL,
    last_num INT NOT NULL,
    disposition VARCHAR(10) NOT NULL CHECK (disposition IN ('release','void')),
    machine VARCHAR(8) NOT NULL CHECK (machine IN ('M-A','M-B')),
    clerk VARCHAR(150) NOT NULL,
    note VARCHAR(240) NOT NULL,
    closed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(roll_code,first_num) REFERENCES serial_cells(roll_code,ordinal_num),
    FOREIGN KEY(roll_code,last_num) REFERENCES serial_cells(roll_code,ordinal_num),
    CHECK (last_num >= first_num)
);
