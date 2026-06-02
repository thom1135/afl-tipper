from core.elo_engine import CARRY
from utils import get_db_connection
import pandas as pd

def generate_features(min_season_year = 2012, max_season_year = 2025):
    team_features_query = """
        WITH player_recent_ratings AS (
            SELECT
                mp1.player_id,
                mp1.team_id,
                mp1.match_id,
                AVG(mp2.rating_points) AS avg_recent_rating
            FROM match_player mp1
            JOIN match_player mp2 ON mp1.player_id = mp2.player_id
            JOIN match m1 ON mp1.match_id = m1.id
            JOIN match m2 ON mp2.match_id = m2.id
            WHERE
                m2.start_time < m1.start_time
                AND m2.start_time >= DATE(m1.start_time, '-2 years')
            GROUP BY mp1.match_id, mp1.player_id
            HAVING COUNT(mp2.rating_points) >= 2
        ),

        team_matches AS (
            SELECT
                mt.team_id,
                mt.match_id,
                mt.win,
                mt.percentage,
                m.start_time
            FROM match_team mt
            JOIN match m ON m.id = mt.match_id
            JOIN season_round sr ON m.season_round_id = sr.id
            WHERE sr.is_finals = FALSE
        ),

        recent_history AS (
            SELECT
                curr.team_id,
                curr.match_id AS current_match_id,
                prev.win,
                prev.percentage,
                ROW_NUMBER() OVER (
                    PARTITION BY curr.team_id, curr.match_id
                    ORDER BY prev.start_time DESC
                ) AS rn
            FROM team_matches curr
            JOIN team_matches prev 
                ON curr.team_id = prev.team_id 
                AND prev.start_time < curr.start_time
        ),

        rolling_wins AS (
            SELECT
                team_id,
                current_match_id AS match_id,
                SUM(CASE WHEN win = 1 THEN 1 ELSE 0 END) AS rolling_wins,
                SUM(percentage) as rolling_percentage
            FROM recent_history
            WHERE rn <= 5
            GROUP BY team_id, match_id
        ),
        
        match_context AS (
            SELECT
                m.id AS match_id,
                m.start_time,
                sr.season_id,
                mt.team_id
            FROM match m
            JOIN season_round sr ON m.season_round_id = sr.id
            JOIN match_team mt ON m.id = mt.match_id
        ),

        team_players AS (
            SELECT
                mc.match_id,
                mc.team_id,
                tp.player_id,
                mc.start_time
            FROM match_context mc
            JOIN team_player tp
                ON tp.team_id = mc.team_id AND tp.season_id = mc.season_id
        ),

        player_ratings AS (
            SELECT
                tp.match_id,
                tp.team_id,
                tp.player_id,
                AVG(mp.rating_points) AS avg_rating
            FROM team_players tp
            JOIN match_player mp ON mp.player_id = tp.player_id
            JOIN match m ON m.id = mp.match_id
            WHERE
                m.start_time < tp.start_time
                AND m.start_time >= DATE(tp.start_time, '-2 years')
            GROUP BY tp.match_id, tp.team_id, tp.player_id
            HAVING COUNT(mp.rating_points) >= 2
        ),

        ranked_team_players AS (
            SELECT
                match_id,
                team_id,
                player_id,
                avg_rating,
                ROW_NUMBER() OVER (PARTITION BY match_id, team_id ORDER BY avg_rating DESC) AS rating_rank
            FROM player_ratings
        ),

        top10_players_per_match AS (
            SELECT
                match_id,
                team_id,
                player_id
            FROM ranked_team_players
            WHERE rating_rank <= 10
        ),

        top10_players_playing AS (
            SELECT
                t10.match_id,
                t10.team_id,
                COUNT(*) AS top10_playing
            FROM top10_players_per_match t10
            JOIN match_player mp ON mp.match_id = t10.match_id AND mp.team_id = t10.team_id AND mp.player_id = t10.player_id
            GROUP BY t10.match_id, t10.team_id
        )

        SELECT
            mt1.team_id as home_team,
            mt2.team_id as away_team,
            m.venue_id as venue,
            (COALESCE(tlr1.position, 0) - COALESCE(tlr2.position, 0)) AS ladder_current,
            (tlr_p1.position - tlr_p2.position) AS ladder_previous,
            (COALESCE(tlr1.elo, tlr_p1.elo * ? + (1500 * (1 - ?))) - COALESCE(tlr2.elo, tlr_p2.elo * ? + (1500 * (1 - ?)))) AS elo,
            (tvd1.distance - tvd2.distance) AS distance,
            (COALESCE(tr1.player_rating, 0) - COALESCE(tr2.player_rating, 0)) AS player_rating,
            COALESCE(rw1.rolling_wins, 0) - COALESCE(rw2.rolling_wins, 0) as rolling_wins,
            COALESCE(rw1.rolling_percentage, 0) - COALESCE(rw2.rolling_percentage, 0) as rolling_percentage,
            COALESCE(t101.top10_playing, 0) - COALESCE(t102.top10_playing, 0) AS top_10,
            (mt1.total_score - mt2.total_score) AS score,
            mt1.win AS win

        FROM match m
        JOIN season_round sr ON m.season_round_id = sr.id
        LEFT JOIN season_round srp ON srp.season_id = sr.season_id AND srp.round_number = sr.round_number - 1
        JOIN season s ON sr.season_id = s.id
        LEFT JOIN season sp ON sp.season_year = s.season_year - 1
        LEFT JOIN season_round spsr ON spsr.season_id = sp.id
            AND spsr.is_finals = FALSE
            AND NOT EXISTS (
                SELECT 1 FROM season_round spsr2
                WHERE spsr2.season_id = spsr.season_id
                    AND spsr2.is_finals = FALSE
                    AND spsr2.round_number > spsr.round_number
            )
        JOIN match_team mt1 ON mt1.match_id = m.id AND mt1.is_home = TRUE
        JOIN match_team mt2 ON mt2.match_id = m.id AND mt2.is_home = FALSE

        LEFT JOIN team_ladder_round tlr1 
            ON tlr1.team_id = mt1.team_id
            AND tlr1.season_round_id = srp.id
        LEFT JOIN team_ladder_round tlr2 
            ON tlr2.team_id = mt2.team_id
            AND tlr2.season_round_id = srp.id

        LEFT JOIN team_ladder_round tlr_p1 
            ON tlr_p1.team_id = mt1.team_id
            AND tlr_p1.season_round_id = spsr.id
        LEFT JOIN team_ladder_round tlr_p2 
            ON tlr_p2.team_id = mt2.team_id
            AND tlr_p2.season_round_id = spsr.id

        JOIN team_venue_distance tvd1 
            ON tvd1.team_id = mt1.team_id 
            AND tvd1.venue_id = m.venue_id
        JOIN team_venue_distance tvd2 
            ON tvd2.team_id = mt2.team_id 
            AND tvd2.venue_id = m.venue_id
        
        LEFT JOIN (
            SELECT match_id, team_id, SUM(avg_recent_rating) AS player_rating
            FROM player_recent_ratings
            GROUP BY match_id, team_id
        ) tr1 ON tr1.match_id = m.id AND tr1.team_id = mt1.team_id
        LEFT JOIN (
            SELECT match_id, team_id, SUM(avg_recent_rating) AS player_rating
            FROM player_recent_ratings
            GROUP BY match_id, team_id
        ) tr2 ON tr2.match_id = m.id AND tr2.team_id = mt2.team_id
        
        LEFT JOIN rolling_wins rw1 ON rw1.match_id = m.id AND rw1.team_id = mt1.team_id
        LEFT JOIN rolling_wins rw2 ON rw2.match_id = m.id AND rw2.team_id = mt2.team_id

        LEFT JOIN top10_players_playing t101
            ON t101.match_id = m.id AND t101.team_id = mt1.team_id
        LEFT JOIN top10_players_playing t102
            ON t102.match_id = m.id AND t102.team_id = mt2.team_id

        WHERE s.season_year > ?
            AND s.season_year < ?
            AND m.concluded = TRUE
            AND mt1.draw = FALSE
    """
    conn, _ = get_db_connection()
    df_result = pd.read_sql_query(
        team_features_query,
        conn,
        params=(
            CARRY,
            CARRY,
            CARRY,
            CARRY,
            min_season_year,
            max_season_year
        )
    )
    conn.close()
    return df_result

def get_match_features(min_season_year = 2012, max_season_year = 2025):
    query = """
        SELECT
            m.id as id,
            s.season_year as season_year,
            sr.round_number AS round_number,
            m.venue_id as venue,
            mt1.team_id as home_team,
            mt2.team_id as away_team,
            tvd1.distance as home_distance,
            tvd2.distance as away_distance,
            mt1.total_score as home_score,
            mt2.total_score as away_score,
            COALESCE(tlr1.position, 0) AS home_ladder_current,
            COALESCE(tlr2.position, 0) AS away_ladder_current,
            tlr_p1.position AS home_ladder_previous,
            tlr_p2.position AS away_ladder_previous,
            COALESCE(tlr1.elo, (tlr_p1.elo * ? + (1500 * 1 - ?))) AS home_elo,
            COALESCE(tlr2.elo, (tlr_p2.elo * ? + (1500 * 1 - ?))) AS away_elo,
            mt1.win as home_win
        FROM match m
        JOIN season_round sr ON m.season_round_id = sr.id
        JOIN season s ON sr.season_id = s.id
        JOIN match_team mt1 ON mt1.match_id = m.id AND mt1.is_home = TRUE
        JOIN match_team mt2 ON mt2.match_id = m.id AND mt2.is_home = FALSE
        JOIN team_venue_distance tvd1 ON tvd1.team_id = mt1.team_id AND tvd1.venue_id = m.venue_id
        JOIN team_venue_distance tvd2 ON tvd2.team_id = mt2.team_id AND tvd2.venue_id = m.venue_id
        LEFT JOIN season_round srp ON srp.season_id = sr.season_id AND srp.round_number = sr.round_number - 1
        LEFT JOIN season sp ON sp.season_year = s.season_year - 1
        LEFT JOIN season_round spsr ON spsr.season_id = sp.id
            AND spsr.is_finals = FALSE
            AND NOT EXISTS (
                SELECT 1 FROM season_round spsr2
                WHERE spsr2.season_id = spsr.season_id
                    AND spsr2.is_finals = FALSE
                    AND spsr2.round_number > spsr.round_number
            )

        LEFT JOIN team_ladder_round tlr1
            ON tlr1.team_id = mt1.team_id
            AND tlr1.season_round_id = srp.id

        LEFT JOIN team_ladder_round tlr2
            ON tlr2.team_id = mt2.team_id
            AND tlr2.season_round_id = srp.id

        LEFT JOIN team_ladder_round tlr_p1
            ON tlr_p1.team_id = mt1.team_id
            AND tlr_p1.season_round_id = spsr.id

        LEFT JOIN team_ladder_round tlr_p2
            ON tlr_p2.team_id = mt2.team_id
            AND tlr_p2.season_round_id = spsr.id

        WHERE s.season_year > ?
            AND s.season_year < ?
            AND m.concluded = TRUE
            AND mt1.draw = FALSE
    """
    _, cursor = get_db_connection()
    cursor.execute(query, (CARRY, CARRY, CARRY, CARRY, min_season_year, max_season_year))
    rows = cursor.fetchall()
    match_features = [dict(row) for row in rows]
    return match_features

def build_input_players_cte(match_id, home_team_id, away_team_id, home_players, away_players):
    if not home_players and not away_players:
        rows = [
            f"SELECT {match_id}, {home_team_id}, NULL AS player_id",
            f"SELECT {match_id}, {away_team_id}, NULL AS player_id"
        ]
    else:
        rows = []
        
        if home_players:
            for pid in home_players:
                rows.append(f"SELECT {match_id}, {home_team_id}, {pid}")
        
        if away_players:
            for pid in away_players:
                rows.append(f"SELECT {match_id}, {away_team_id}, {pid}")
    return "WITH input_players(match_id, team_id, player_id) AS (\n    " + "\n    UNION ALL\n    ".join(rows) + "\n),"

def generate_upcoming_match_features(match_id, home_team_id, away_team_id, home_players, away_players):
    input_players_cte = build_input_players_cte(match_id, home_team_id, away_team_id, home_players, away_players)

    match_features_query = input_players_cte + "\n" + """
    team_player_avg_ratings AS (
        SELECT
            tp.team_id,
            mp.player_id,
            AVG(mp.rating_points) AS avg_rating
        FROM match_player mp
        JOIN match m ON m.id = mp.match_id
        JOIN season_round sr ON m.season_round_id = sr.id
        JOIN season s ON sr.season_id = s.id
        JOIN team_player tp ON tp.player_id = mp.player_id AND tp.season_id = s.id
        WHERE m.start_time >= DATE((SELECT start_time FROM match WHERE id = ?), '-2 years')
        AND m.start_time < (SELECT start_time FROM match WHERE id = ?)
        GROUP BY tp.team_id, mp.player_id
        HAVING COUNT(mp.rating_points) >= 2
    ),

    ranked_top10_alltime AS (
        SELECT
            team_id,
            player_id,
            avg_rating,
            ROW_NUMBER() OVER (PARTITION BY team_id ORDER BY avg_rating DESC) AS rank
        FROM team_player_avg_ratings
    ),

    top10_playing_now AS (
        SELECT
            ip.match_id,
            ip.team_id,
            COUNT(*) AS top10_playing
        FROM input_players ip
        JOIN ranked_top10_alltime rt
        ON ip.player_id = rt.player_id AND ip.team_id = rt.team_id
        WHERE rt.rank <= 10
        GROUP BY ip.match_id, ip.team_id
    ),

    player_recent_ratings AS (
        SELECT
            ip.player_id,
            ip.team_id,
            ip.match_id,
            AVG(mp2.rating_points) AS avg_recent_rating
        FROM input_players ip
        JOIN match_player mp2 ON ip.player_id = mp2.player_id
        JOIN match m1 ON ip.match_id = m1.id
        JOIN match m2 ON mp2.match_id = m2.id
        WHERE m2.start_time < m1.start_time
        AND m2.start_time >= DATE(m1.start_time, '-2 years')
        GROUP BY ip.match_id, ip.player_id
        HAVING COUNT(mp2.rating_points) >= 2
    ),

    team_matches AS (
        SELECT
            mt.team_id,
            mt.match_id,
            mt.win,
            mt.percentage,
            m.start_time
        FROM match_team mt
        JOIN match m ON m.id = mt.match_id
        JOIN season_round sr ON m.season_round_id = sr.id
        WHERE sr.is_finals = FALSE
    ),

    recent_history AS (
        SELECT
            curr.team_id,
            curr.match_id AS current_match_id,
            prev.win,
            prev.percentage,
            ROW_NUMBER() OVER (
                PARTITION BY curr.team_id, curr.match_id
                ORDER BY prev.start_time DESC
            ) AS rn
        FROM team_matches curr
        JOIN team_matches prev 
        ON curr.team_id = prev.team_id 
        AND prev.start_time < curr.start_time
    ),

    rolling_wins AS (
        SELECT
            team_id,
            current_match_id AS match_id,
            SUM(CASE WHEN win = 1 THEN 1 ELSE 0 END) AS rolling_wins,
            SUM(percentage) as rolling_percentage
        FROM recent_history
        WHERE rn <= 5
        GROUP BY team_id, match_id
    ),

    top10_players_per_match AS (
        SELECT
            ip.match_id,
            ip.team_id,
            ip.player_id,
            AVG(mp.rating_points) AS avg_rating
        FROM input_players ip
        JOIN match m ON m.id = ip.match_id
        JOIN match_player mp ON mp.player_id = ip.player_id
        JOIN match m2 ON mp.match_id = m2.id
        WHERE m2.start_time < m.start_time
        AND m2.start_time >= DATE(m.start_time, '-2 years')
        GROUP BY ip.match_id, ip.team_id, ip.player_id
        HAVING COUNT(mp.rating_points) >= 2
    ),

    ranked_top10 AS (
        SELECT
            *,
            ROW_NUMBER() OVER (PARTITION BY match_id, team_id ORDER BY avg_rating DESC) AS rank
        FROM top10_players_per_match
    )

    SELECT
        mt1.team_id as home_team,
        mt2.team_id as away_team,
        m.venue_id as venue,
        (COALESCE(tlr1.position, 0) - COALESCE(tlr2.position, 0)) AS ladder_current,
        (tlr_p1.position - tlr_p2.position) AS ladder_previous,
        (COALESCE(tlr1.elo, tlr_p1.elo * ? + (1500 * (1 - ?))) - COALESCE(tlr2.elo, tlr_p2.elo * ? + (1500 * (1 - ?)))) AS elo,
        (tvd1.distance - tvd2.distance) AS distance,
        (COALESCE(tr1.player_rating, 0) - COALESCE(tr2.player_rating, 0)) AS player_rating,
        COALESCE(rw1.rolling_wins, 0) - COALESCE(rw2.rolling_wins, 0) as rolling_wins,
        COALESCE(rw1.rolling_percentage, 0) - COALESCE(rw2.rolling_percentage, 0) as rolling_percentage,
        COALESCE(t101.top10_playing, 0) - COALESCE(t102.top10_playing, 0) AS top_10
    FROM match m
    JOIN season_round sr ON m.season_round_id = sr.id
    LEFT JOIN season_round srp ON srp.season_id = sr.season_id AND srp.round_number = sr.round_number - 1
    JOIN season s ON sr.season_id = s.id
    LEFT JOIN season sp ON sp.season_year = s.season_year - 1
    LEFT JOIN season_round spsr ON spsr.season_id = sp.id
        AND spsr.is_finals = FALSE
        AND NOT EXISTS (
            SELECT 1 FROM season_round spsr2
            WHERE spsr2.season_id = spsr.season_id
            AND spsr2.is_finals = FALSE
            AND spsr2.round_number > spsr.round_number
        )
    JOIN match_team mt1 ON mt1.match_id = m.id AND mt1.is_home = TRUE
    JOIN match_team mt2 ON mt2.match_id = m.id AND mt2.is_home = FALSE

    LEFT JOIN team_ladder_round tlr1 
        ON tlr1.team_id = mt1.team_id AND tlr1.season_round_id = srp.id
    LEFT JOIN team_ladder_round tlr2 
        ON tlr2.team_id = mt2.team_id AND tlr2.season_round_id = srp.id
    LEFT JOIN team_ladder_round tlr_p1 
        ON tlr_p1.team_id = mt1.team_id AND tlr_p1.season_round_id = spsr.id
    LEFT JOIN team_ladder_round tlr_p2 
        ON tlr_p2.team_id = mt2.team_id AND tlr_p2.season_round_id = spsr.id

    JOIN team_venue_distance tvd1 
        ON tvd1.team_id = mt1.team_id AND tvd1.venue_id = m.venue_id
    JOIN team_venue_distance tvd2 
        ON tvd2.team_id = mt2.team_id AND tvd2.venue_id = m.venue_id

    LEFT JOIN (
        SELECT match_id, team_id, SUM(avg_recent_rating) AS player_rating
        FROM player_recent_ratings
        GROUP BY match_id, team_id
    ) tr1 ON tr1.match_id = m.id AND tr1.team_id = mt1.team_id

    LEFT JOIN (
        SELECT match_id, team_id, SUM(avg_recent_rating) AS player_rating
        FROM player_recent_ratings
        GROUP BY match_id, team_id
    ) tr2 ON tr2.match_id = m.id AND tr2.team_id = mt2.team_id

    LEFT JOIN rolling_wins rw1 ON rw1.match_id = m.id AND rw1.team_id = mt1.team_id
    LEFT JOIN rolling_wins rw2 ON rw2.match_id = m.id AND rw2.team_id = mt2.team_id

    LEFT JOIN top10_playing_now t101 ON t101.match_id = m.id AND t101.team_id = mt1.team_id
    LEFT JOIN top10_playing_now t102 ON t102.match_id = m.id AND t102.team_id = mt2.team_id

    WHERE m.id = ?
    """

    params = (match_id, match_id, CARRY, CARRY, CARRY, CARRY, match_id)
    _, cursor = get_db_connection()
    cursor.execute(match_features_query, params)
    return cursor.fetchone()