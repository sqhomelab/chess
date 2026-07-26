-- Raw game metadata from chess.com API
CREATE TABLE games (
    id              BIGSERIAL PRIMARY KEY,
    chesscom_uuid   TEXT UNIQUE NOT NULL,
    played_at       TIMESTAMPTZ NOT NULL,
    time_class      TEXT NOT NULL,
    time_control    TEXT NOT NULL,
    rated           BOOLEAN NOT NULL,
    white_username  TEXT NOT NULL,
    black_username  TEXT NOT NULL,
    white_rating    INT NOT NULL,
    black_rating    INT NOT NULL,
    result          TEXT NOT NULL,
    termination     TEXT,
    eco_code        TEXT,
    eco_name        TEXT,
    pgn             TEXT NOT NULL,
    skill_era       TEXT NOT NULL DEFAULT 'current',
    ingested_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_games_played_at ON games (played_at);
CREATE INDEX idx_games_eco ON games (eco_code);
CREATE INDEX idx_games_skill_era ON games (skill_era);

CREATE TABLE moves (
    id              BIGSERIAL PRIMARY KEY,
    game_id         BIGINT NOT NULL REFERENCES games(id) ON DELETE CASCADE,
    ply             INT NOT NULL,
    move_san        TEXT NOT NULL,
    move_uci        TEXT NOT NULL,
    fen_before      TEXT NOT NULL,
    side_to_move    CHAR(1) NOT NULL,
    UNIQUE (game_id, ply)
);

CREATE INDEX idx_moves_game_id ON moves (game_id);

CREATE TABLE move_analysis (
    id              BIGSERIAL PRIMARY KEY,
    move_id         BIGINT NOT NULL REFERENCES moves(id) ON DELETE CASCADE,
    tier            SMALLINT NOT NULL,
    depth           INT NOT NULL,
    eval_cp         INT,
    eval_mate       INT,
    best_move_uci   TEXT,
    eval_loss_cp    INT,
    analyzed_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (move_id, tier)
);

CREATE INDEX idx_move_analysis_move_id ON move_analysis (move_id);
CREATE INDEX idx_move_analysis_loss ON move_analysis (eval_loss_cp) WHERE eval_loss_cp IS NOT NULL;

CREATE TABLE blunder_motifs (
    id                  BIGSERIAL PRIMARY KEY,
    move_analysis_id    BIGINT NOT NULL REFERENCES move_analysis(id) ON DELETE CASCADE,
    motif               TEXT NOT NULL,
    confidence          REAL,
    detected_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_blunder_motifs_move_analysis ON blunder_motifs (move_analysis_id);
CREATE INDEX idx_blunder_motifs_motif ON blunder_motifs (motif);

CREATE TABLE analysis_checkpoints (
    id              SERIAL PRIMARY KEY,
    tier            SMALLINT NOT NULL,
    last_game_id    BIGINT NOT NULL REFERENCES games(id),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE OR REPLACE VIEW opening_stats AS
SELECT
    eco_code,
    eco_name,
    COUNT(*) AS games_played,
    COUNT(*) FILTER (
        WHERE (white_username = 'fishmacaronisoup' AND result = '1-0')
           OR (black_username = 'fishmacaronisoup' AND result = '0-1')
    ) AS wins,
    COUNT(*) FILTER (
        WHERE (white_username = 'fishmacaronisoup' AND result = '0-1')
           OR (black_username = 'fishmacaronisoup' AND result = '1-0')
    ) AS losses,
    COUNT(*) FILTER (WHERE result = '1/2-1/2') AS draws
FROM games
WHERE skill_era = 'current'
GROUP BY eco_code, eco_name
HAVING COUNT(*) >= 30;
