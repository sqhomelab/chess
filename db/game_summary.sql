-- One row per game from my side: outcome, how it ended, and eval history.
-- eval values are mover-relative (from my side) in centipawns; mates count as +/-10000.
DROP MATERIALIZED VIEW IF EXISTS game_summary;

CREATE MATERIALIZED VIEW game_summary AS
WITH me AS (
    SELECT g.id AS game_id, g.played_at, g.time_class, g.rated,
           g.eco_code, g.eco_name, g.termination,
           substring(g.pgn from '\[Result "([^"]*)"\]') AS pgn_result,
           CASE WHEN lower(g.white_username) = 'fishmacaronisoup' THEN 'white' ELSE 'black' END AS color,
           CASE WHEN lower(g.white_username) = 'fishmacaronisoup' THEN g.white_rating ELSE g.black_rating END AS own_rating,
           CASE WHEN lower(g.white_username) = 'fishmacaronisoup' THEN g.black_rating ELSE g.white_rating END AS opp_rating
    FROM games g
    WHERE lower(g.white_username) = 'fishmacaronisoup'
       OR lower(g.black_username) = 'fishmacaronisoup'
),
evals AS (
    SELECT m.game_id, m.ply, ma.eval_loss_cp,
           CASE WHEN ma.eval_mate > 0 THEN 10000
                WHEN ma.eval_mate < 0 THEN -10000
                ELSE ma.eval_cp END AS e
    FROM moves m
    JOIN move_analysis ma ON ma.move_id = m.id
    JOIN me ON me.game_id = m.game_id
    WHERE (me.color = 'white' AND lower(m.side_to_move) = 'w')
       OR (me.color = 'black' AND lower(m.side_to_move) = 'b')
),
agg AS (
    SELECT game_id,
           max(e) AS max_eval,
           max(e) FILTER (WHERE ply >= 30) AS max_eval_late,
           min(ply) FILTER (WHERE eval_loss_cp >= 200) AS first_blunder_ply,
           count(*) FILTER (WHERE eval_loss_cp >= 200) AS blunders,
           count(*) AS n_moves
    FROM evals
    GROUP BY game_id
)
SELECT me.game_id, me.played_at, me.time_class, me.rated, me.color,
       me.own_rating, me.opp_rating,
       CASE me.pgn_result
            WHEN '1/2-1/2' THEN 'draw'
            WHEN '1-0' THEN CASE WHEN me.color = 'white' THEN 'win' ELSE 'loss' END
            WHEN '0-1' THEN CASE WHEN me.color = 'black' THEN 'win' ELSE 'loss' END
       END AS outcome,
       CASE WHEN me.termination ILIKE '%insufficient%' THEN 'insufficient material'
            WHEN me.termination ILIKE '%time%' THEN 'timeout'
            WHEN me.termination ILIKE '%resign%' THEN 'resignation'
            WHEN me.termination ILIKE '%checkmate%' THEN 'checkmate'
            WHEN me.termination ILIKE '%abandon%' THEN 'abandoned'
            WHEN me.termination ILIKE '%agree%' THEN 'agreement'
            WHEN me.termination ILIKE '%repetition%' THEN 'repetition'
            WHEN me.termination ILIKE '%stalemate%' THEN 'stalemate'
            WHEN me.termination ILIKE '%50%' THEN '50-move rule'
            ELSE 'other'
       END AS term_type,
       me.eco_code, me.eco_name,
       agg.max_eval, agg.max_eval_late, agg.first_blunder_ply, agg.blunders, agg.n_moves
FROM me
LEFT JOIN agg ON agg.game_id = me.game_id;

CREATE UNIQUE INDEX ON game_summary (game_id);
GRANT SELECT ON game_summary TO dash;
