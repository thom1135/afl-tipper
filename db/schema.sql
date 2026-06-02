DROP TABLE IF EXISTS match_player;
DROP TABLE IF EXISTS match_team;
DROP TABLE IF EXISTS season_round;
DROP TABLE IF EXISTS match;
DROP TABLE IF EXISTS team_player;
DROP TABLE IF EXISTS team_venue_distance;
DROP TABLE IF EXISTS player;
DROP TABLE IF EXISTS venue;
DROP TABLE IF EXISTS team;
DROP TABLE IF EXISTS team_ladder_round;
DROP TABLE IF EXISTS settings;
DROP TABLE IF EXISTS season;


CREATE TABLE settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE season (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    afl_id INTEGER NOT NULL,
    cd_id TEXT NOT NULL,
    season_year INTEGER NOT NULL
);

CREATE TABLE season_round (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    afl_id INTEGER NOT NULL,
    cd_id TEXT NOT NULL,
    season_id INTEGER NOT NULL,
    round_number INTEGER NOT NULL,
    abbrev TEXT NOT NULL,
    is_finals BOOLEAN NOT NULL,
    FOREIGN KEY (season_id) REFERENCES season(id)
);

CREATE TABLE team (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    afl_id INTEGER NOT NULL,
    cd_id TEXT NOT NULL,
    name TEXT UNIQUE NOT NULL,
    abbrev TEXT NOT NULL,
    nickname TEXT NOT NULL,
    home_venue TEXT,
    home_venue_id INTEGER,
    badge_asset_url TEXT,
    FOREIGN KEY (home_venue_id) REFERENCES venue(id)
);

CREATE TABLE player (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    afl_id INTEGER,
    cd_id TEXT NOT NULL,
    given_name TEXT NOT NULL,
    surname TEXT NOT NULL
);

CREATE TABLE venue (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    afl_id INTEGER NOT NULL,
    cd_id TEXT NOT NULL,
    name TEXT,
    abbrev TEXT,
    location TEXT,
    state TEXT,
    timezone TEXT,
    latitude REAL,
    longitude REAL
);

CREATE TABLE match (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    afl_id INTEGER NOT NULL,
    cd_id TEXT NOT NULL,
    season_round_id INTEGER NOT NULL,
    start_time TEXT NOT NULL,
    venue_id INTEGER NOT NULL,
    concluded BOOLEAN NOT NULL,
    FOREIGN KEY (season_round_id) REFERENCES season_round(id),
    FOREIGN KEY (venue_id) REFERENCES venue(id)
);

CREATE TABLE match_team (
    match_id INTEGER NOT NULL,
    team_id INTEGER NOT NULL,
    opponent_id INTEGER NOT NULL,
    is_home INTEGER NOT NULL,
    goals INTEGER NOT NULL,
    behinds INTEGER NOT NULL,
    total_score INTEGER NOT NULL,
    percentage REAL NOT NULL,
    win INTEGER NOT NULL,
    draw INTEGER NOT NULL,
    FOREIGN KEY (match_id) REFERENCES match(id),
    FOREIGN KEY (team_id) REFERENCES team(id),
    FOREIGN KEY (opponent_id) REFERENCES team(id)
);

CREATE TABLE team_player (
    team_id INTEGER NOT NULL,
    player_id INTEGER NOT NULL,
    season_id INTEGER NOT NULL,
    jumper INTEGER,
    position TEXT,
    PRIMARY KEY (team_id, player_id, season_id),
    FOREIGN KEY (team_id) REFERENCES team(id),
    FOREIGN KEY (season_id) REFERENCES season(id),
    FOREIGN KEY (player_id) REFERENCES player(id)
);

CREATE TABLE match_player (
    match_id INTEGER NOT NULL,
    player_id INTEGER NOT NULL,
    team_id INTEGER NOT NULL,
    goals INTEGER,
    behinds INTEGER,
    super_goals INTEGER,
    kicks INTEGER,
    handballs INTEGER,
    disposals INTEGER,
    marks INTEGER,
    bounces INTEGER,
    tackles INTEGER,
    contested_possessions INTEGER,
    uncontested_possessions INTEGER,
    total_possessions INTEGER,
    inside_50s INTEGER,
    marks_inside_50 INTEGER,
    contested_marks INTEGER,
    hitouts INTEGER,
    one_percenters INTEGER,
    disposal_efficiency REAL,
    clangers INTEGER,
    frees_for INTEGER,
    frees_against INTEGER,
    dream_team_points INTEGER,
    centre_clearances INTEGER,
    stoppage_clearances INTEGER,
    total_clearances INTEGER,
    rebound_50s INTEGER,
    goal_assists INTEGER,
    goal_accuracy REAL,
    rating_points REAL,
    ranking INTEGER,
    turnovers INTEGER,
    intercepts INTEGER,
    tackles_inside_50 INTEGER,
    shots_at_goal INTEGER,
    goal_efficiency REAL,
    shot_efficiency REAL,
    interchange_counts INTEGER,
    score_involvements INTEGER,
    metres_gained INTEGER,
    effective_kicks INTEGER,
    kick_efficiency REAL,
    kick_to_handball_ratio REAL,
    effective_disposals INTEGER,
    marks_on_lead INTEGER,
    intercept_marks INTEGER,
    contested_possession_rate REAL,
    hitouts_to_advantage INTEGER,
    hitout_win_percentage REAL,
    hitout_to_advantage_rate REAL,
    ground_ball_gets INTEGER,
    f50_ground_ball_gets INTEGER,
    score_launches INTEGER,
    pressure_acts INTEGER,
    def_half_pressure_acts INTEGER,
    spoils INTEGER,
    ruck_contests INTEGER,
    contest_def_one_on_ones INTEGER,
    contest_def_losses INTEGER,
    contest_def_loss_percentage REAL,
    contest_off_one_on_ones INTEGER,
    contest_off_wins INTEGER,
    contest_off_wins_percentage REAL,
    centre_bounce_attendances INTEGER,
    kickins INTEGER,
    kickins_playon INTEGER,
    PRIMARY KEY (match_id, team_id, player_id),
    FOREIGN KEY (match_id) REFERENCES match(id),
    FOREIGN KEY (team_id) REFERENCES team(id),
    FOREIGN KEY (player_id) REFERENCES player(id)
);

CREATE TABLE team_venue_distance (
    team_id INTEGER NOT NULL,
    venue_id INTEGER NOT NULL,
    distance REAL NOT NULL,
    PRIMARY KEY (team_id, venue_id),
    FOREIGN KEY (team_id) REFERENCES team(id),
    FOREIGN KEY (venue_id) REFERENCES venue(id)
);

CREATE TABLE team_ladder_round (
    season_round_id INTEGER NOT NULL,
    team_id INTEGER NOT NULL,
    position INTEGER NOT NULL,
    played INTEGER NOT NULL,
    points_for INTEGER NOT NULL,
    points_against INTEGER NOT NULL,
    min_score INTEGER NOT NULL,
    max_score INTEGER NOT NULL,
    avg_win_margin REAL NOT NULL,
    avg_loss_margin REAL NOT NULL,
    players_used INTEGER NOT NULL,
    win_q1 INTEGER NOT NULL,
    win_q2 INTEGER NOT NULL,
    win_q3 INTEGER NOT NULL,
    win_q4 INTEGER NOT NULL,
    round_played BOOLEAN NOT NULL,
    agg_points INTEGER NOT NULL,
    wins INTEGER NOT NULL,
    losses INTEGER NOT NULL,
    draws INTEGER NOT NULL,
    percentage REAL NOT NULL,
    elo REAL,
    PRIMARY KEY (season_round_id, team_id),
    FOREIGN KEY (season_round_id) REFERENCES season_round(id),
    FOREIGN KEY (team_id) REFERENCES team(id)
);

INSERT INTO settings (key, value) VALUES ('mis_api_token', '');