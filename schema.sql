-- SportRadar Event Explorer: relational schema (SQLite syntax; MySQL notes at bottom)

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS Categories (
    category_id   VARCHAR(50)  PRIMARY KEY,          -- e.g. sr:category:3
    category_name VARCHAR(100) NOT NULL              -- e.g. ATP
);

CREATE TABLE IF NOT EXISTS Competitions (
    competition_id   VARCHAR(50)  PRIMARY KEY,       -- e.g. sr:competition:2121
    competition_name VARCHAR(150) NOT NULL,          -- e.g. ATP Vienna, Austria Men Singles
    parent_id        VARCHAR(50),                    -- parent competition (hierarchy); NULL = top level
    type             VARCHAR(20),                    -- singles / doubles / mixed (NULL for parent groups)
    gender           VARCHAR(10),                    -- men / women / mixed (NULL for parent groups)
    category_id      VARCHAR(50)  NOT NULL,
    FOREIGN KEY (category_id) REFERENCES Categories(category_id)
);

CREATE INDEX IF NOT EXISTS idx_comp_category ON Competitions(category_id);
CREATE INDEX IF NOT EXISTS idx_comp_parent   ON Competitions(parent_id);
CREATE INDEX IF NOT EXISTS idx_comp_type     ON Competitions(type, gender);

-- MySQL notes: replace "PRAGMA ..." with nothing; use ENGINE=InnoDB;
-- CREATE INDEX statements go after the table (no IF NOT EXISTS before MySQL 8).
-- parent_id is intentionally NOT a foreign key: the API can reference parents
-- that are not in the same response, and insert order would otherwise matter.
