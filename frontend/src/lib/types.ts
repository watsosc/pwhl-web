// Response types for the backend API (see backend/src/pwhl_tracker/queries.py).

export interface Team {
	id: number;
	code: string;
	name: string;
	city: string | null;
	nickname: string | null;
	logo_url: string | null;
	conference: string | null;
}

export interface Season {
	id: number;
	name: string;
	short_name: string | null;
	kind: 'regular' | 'playoff' | 'preseason';
	start_date: string | null;
	end_date: string | null;
	is_current: boolean;
	loaded: boolean;
}

export interface Meta {
	current_season: Season | null;
	season_id: number | null;
	seasons: Season[];
	teams: Team[];
}

export interface TeamRecord {
	regulation_wins: number;
	non_regulation_wins: number;
	non_regulation_losses: number;
	regulation_losses: number;
	points: number;
	display: string;
}

export interface PlayerRef {
	id: number;
	first_name: string | null;
	last_name: string | null;
	jersey: number | null;
	position: string | null;
}

export interface GoalSummary {
	id: number | null;
	period: number;
	period_seconds: number | null;
	team_id: number;
	scorer: PlayerRef;
	assists: PlayerRef[];
	power_play: boolean;
	short_handed: boolean;
	empty_net: boolean;
	penalty_shot: boolean;
	game_winning: boolean;
}

export type GameStatus = 'scheduled' | 'live' | 'final' | 'unknown';

export interface GameSide {
	team: Team;
	score: number | null;
	record: TeamRecord | null;
}

export interface GoalieDecision {
	player_id: number;
	team_id: number;
	decision: 'W' | 'L' | 'OTL' | 'SOL';
	saves: number;
	shots_against: number;
	first_name: string | null;
	last_name: string | null;
}

export interface Game {
	id: number;
	season_id: number;
	start_time: string | null;
	time_tbd: boolean;
	status: GameStatus;
	status_text: string | null;
	final_type: 'REG' | 'OT' | 'SO' | null;
	official: boolean | null;
	period: number | null;
	period_label: string | null;
	clock_seconds: number | null;
	intermission: boolean;
	venue: string | null;
	broadcasters: string[];
	home: GameSide;
	away: GameSide;
	attendance?: number | null;
}

export interface ScoreCard extends Game {
	shots?: { home: number; away: number };
	three_stars?: PlayerRef[];
	last_goal?: GoalSummary | null;
	goalie_decisions?: GoalieDecision[];
	has_preview: boolean;
}

export interface ScoresResponse {
	date: string;
	tz: string;
	games: ScoreCard[];
}

export interface CalendarDay {
	date: string;
	games: number;
	live: number;
	final: number;
}

export interface ScheduleResponse {
	season_id: number;
	tz: string;
	days: { date: string; games: Game[] }[];
}

export interface SkaterLine {
	player: PlayerRef;
	starting: boolean;
	goals: number;
	assists: number;
	points: number;
	penalty_minutes: number;
	plus_minus: number;
	shots: number;
	hits: number;
	blocked_shots: number;
	faceoff_wins: number;
	faceoff_attempts: number;
	toi_seconds: number | null;
}

export interface GoalieLine {
	player: PlayerRef;
	starting: boolean;
	shots_against: number;
	goals_against: number;
	saves: number;
	toi_seconds: number | null;
	decision: string | null;
}

export interface TeamBox {
	team_id: number;
	goals: number;
	shots: number;
	hits: number;
	power_play_goals: number;
	power_play_opportunities: number;
	penalty_minutes: number | null;
	faceoff_wins: number;
	faceoff_attempts: number;
	skaters: SkaterLine[];
	goalies: GoalieLine[];
	coaches: { firstName?: string; lastName?: string; role?: string }[];
}

export interface PenaltySummary {
	id: number | null;
	period: number;
	period_seconds: number | null;
	team_id: number;
	player: PlayerRef | null;
	served_by: PlayerRef | null;
	minutes: number;
	description: string | null;
}

export interface BoxScore {
	game_id: number;
	venue: string | null;
	attendance: number | null;
	final: boolean;
	status_text: string | null;
	has_shootout: boolean;
	home: TeamBox;
	away: TeamBox;
	periods: {
		period: number;
		label: string;
		home_goals: number;
		home_shots: number;
		away_goals: number;
		away_shots: number;
	}[];
	goals: GoalSummary[];
	penalties: PenaltySummary[];
	three_stars: PlayerRef[];
	officials: { name: string; role: string }[];
	fetched_at: string;
}

export interface PlayEvent {
	key: string;
	seq: number;
	type: string;
	period: number | null;
	period_label: string | null;
	period_seconds: number | null;
	team_id: number | null;
	player_id: number | null;
	secondary_player_id: number | null;
	goalie_id: number | null;
	x: number | null;
	y: number | null;
	details: Record<string, unknown>;
	players: Partial<Record<'player_id' | 'secondary_player_id' | 'goalie_id', PlayerRef>> & {
		assists?: PlayerRef[];
	};
}

export interface ActivePenalty {
	team_id: number;
	player_id: number | null;
	player: PlayerRef | null;
	description: string | null;
	minutes: number;
	affects_strength: boolean;
	period: number | null;
	period_seconds: number | null;
	remaining_seconds: number | null;
}

export interface LiveView {
	game: Game;
	shots: { home: number; away: number } | null;
	strength: string;
	home_skaters: number;
	away_skaters: number;
	power_play_team_id: number | null;
	empty_net: { home: boolean; away: boolean };
	active_penalties: ActivePenalty[];
	last_shot: PlayEvent | null;
	last_goal: PlayEvent | null;
	recent_events: PlayEvent[];
	last_seq: number | null;
	rink: { width: number; height: number; orientation: string };
}

export interface StandingTeam {
	rank: number;
	overall_rank: number | null;
	team: Team;
	games_played: number;
	wins: number;
	losses: number;
	regulation_wins: number;
	ot_wins: number | null;
	shootout_wins: number | null;
	regulation_losses: number;
	ot_losses: number | null;
	shootout_losses: number | null;
	points: number;
	points_pct: number | null;
	goals_for: number;
	goals_against: number;
	goal_differential: number;
	streak: string | null;
	games_remaining: number | null;
	power_play_pct: number | null;
	penalty_kill_pct: number | null;
	clinch: string | null;
	in_playoff_position: boolean;
}

export interface StandingsResponse {
	season_id: number;
	playoff_spots_per_group: number;
	updated_at: string | null;
	groups: { name: string; teams: StandingTeam[]; playoff_line_after_rank: number }[];
}

export interface StatsPage<Row> {
	season_id: number;
	total: number;
	limit: number;
	offset: number;
	rows: Row[];
	split: null | {
		home_away: string | null;
		opponent_id: number | null;
		last_n: number | null;
		date_from: string | null;
		date_to: string | null;
		note: string;
	};
}

export interface SkaterStatRow {
	player_id: number;
	name: string;
	team_id: number | null;
	team_code: string | null;
	position: string | null;
	rookie: number;
	active: number;
	games_played: number;
	goals: number;
	assists: number;
	points: number;
	plus_minus: number;
	penalty_minutes: number;
	shots: number;
	shooting_pct: number | null;
	power_play_goals: number | null;
	power_play_assists: number | null;
	short_handed_goals: number | null;
	short_handed_assists: number | null;
	game_winning_goals: number | null;
	hits: number | null;
	blocked_shots: number | null;
	faceoff_wins: number | null;
	faceoff_attempts: number | null;
	faceoff_pct: number | null;
	points_per_game: number | null;
	toi_per_game: string | null;
}

export interface GoalieStatRow {
	player_id: number;
	name: string;
	team_id: number | null;
	team_code: string | null;
	rookie: number;
	active: number;
	games_played: number;
	minutes: number | null;
	wins: number;
	losses: number;
	ot_losses: number;
	shootout_losses: number;
	shots_against: number;
	saves: number;
	goals_against: number;
	save_pct: number | null;
	gaa: number | null;
	shutouts: number;
}

export interface PlayerBio {
	id: number;
	first_name: string;
	last_name: string;
	jersey: number | null;
	position: string | null;
	player_type: 'skater' | 'goalie';
	shoots: string | null;
	catches: string | null;
	height: string | null;
	weight: number | null;
	birth_date: string | null;
	birthplace: string | null;
	nationality: string | null;
	headshot_url: string | null;
	team_name: string | null;
	team_logo_url: string | null;
	bio_html: string | null;
}

export type StatRow = Record<string, string | number | null>;

export interface PlayerSummary {
	bio: PlayerBio;
	latest_season: StatRow | null;
	career: { regular_season: StatRow | null; playoffs: StatRow | null };
	last_games: StatRow[];
	awards_count: number;
}

export interface PlayerStats {
	bio: PlayerBio;
	season_id: number | null;
	career: {
		regular_season: { seasons: StatRow[]; total: StatRow | null };
		playoffs: { seasons: StatRow[]; total: StatRow | null };
	};
	game_log: StatRow[];
	game_log_totals: StatRow | null;
	available_seasons: { id: number; name: string }[];
}

export interface Award {
	award: string;
	season_label: string;
	result: 'winner' | 'finalist';
	team_code: string | null;
}

export interface NewsItem {
	id: number;
	source: string;
	url: string;
	title: string;
	summary: string | null;
	image_url: string | null;
	published_at: string;
}

export interface NewsResponse {
	total: number;
	limit: number;
	offset: number;
	items: NewsItem[];
}
