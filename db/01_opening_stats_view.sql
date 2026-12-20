-- Replaces the color-blind opening_stats view with a color-split version.
-- Rebuild-safe: schema.sql creates an older opening_stats, so DROP + CREATE replaces it. No data lost (views hold none). Check dependents before running on live.

DROP VIEW IF EXISTS opening_stats;
CREATE VIEW opening_stats AS
WITH per_game AS (
    SELECT
        eco_code,
        eco_name,
        CASE WHEN white_username = 'fishmacaronisoup' THEN 'white' ELSE 'black' END AS player_color,
        CASE
            WHEN white_username = 'fishmacaronisoup' AND result = '1-0' THEN 'win'
            WHEN black_username = 'fishmacaronisoup' AND result = '0-1' THEN 'win'
            WHEN white_username = 'fishmacaronisoup' AND result = '0-1' THEN 'loss'
            WHEN black_username = 'fishmacaronisoup' AND result = '1-0' THEN 'loss'
            WHEN result = '1/2-1/2' THEN 'draw'
            ELSE 'other'
        END AS outcome
    FROM games
    WHERE skill_era = 'current'
)
SELECT
    eco_code,
    eco_name,
    player_color,
    COUNT(*)                                   AS games_played,
    COUNT(*) FILTER (WHERE outcome = 'win')     AS wins,
    COUNT(*) FILTER (WHERE outcome = 'loss')    AS losses,
    COUNT(*) FILTER (WHERE outcome = 'draw')    AS draws,
    COUNT(*) FILTER (WHERE outcome = 'other')   AS other,
    ROUND(100.0 * COUNT(*) FILTER (WHERE outcome = 'win') / COUNT(*), 1) AS win_pct
FROM per_game
GROUP BY eco_code, eco_name, player_color
HAVING COUNT(*) >= 30
ORDER BY games_played DESC;

-- Sanity check after applying: run this and confirm "other" is 0 or explainable
-- (e.g. abandoned/timeout games with non-standard result strings).
-- SELECT result, COUNT(*) FROM games GROUP BY result ORDER BY 2 DESC;
