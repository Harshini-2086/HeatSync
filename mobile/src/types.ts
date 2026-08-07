export type ConcernLevel = 'Low' | 'Moderate' | 'High' | 'Critical';
export type WeatherSource = 'Live' | 'Stored' | 'Manual' | 'Sample';

export type Worksite = {
  id: number;
  name: string;
  city: string;
  latitude: number;
  longitude: number;
  working_start: string;
  working_end: string;
};

export type ValidationErrorItem = {
  row?: number;
  task_id?: string;
  field?: string;
  message: string;
};

export type ValidationResult = {
  total_rows: number;
  valid_rows: number;
  invalid_rows: number;
  missing_columns: string[];
  errors: ValidationErrorItem[];
  is_valid: boolean;
};

export type WeatherPoint = {
  recorded_at: string;
  temperature_c: number;
  humidity_pct: number;
  wind_kph: number;
  uv_index: number;
  source: WeatherSource;
};

export type Recommendation = {
  id: number;
  task_id: number;
  type: string;
  original_time: string;
  recommended_time: string | null;
  original_zone: string;
  recommended_zone: string | null;
  original_score: number;
  revised_score: number;
  recommendation_score: number;
  conflict_status: {
    available: boolean;
    checks: Record<string, boolean>;
    conflicts: Array<{ type: string; message: string }>;
  };
  backend_reason: string;
  gemini_explanation: string | null;
  supervisor_decision: 'Pending' | 'Accepted' | 'Rejected' | 'Modified';
};

export type TaskAnalysis = {
  id: number;
  task_id: string;
  name: string;
  task_date: string;
  start_time: string;
  duration_minutes: number;
  zone: string;
  intensity: string;
  worker_team: string;
  equipment_required: string | null;
  vehicle_required: string | null;
  deadline: string;
  can_be_moved: boolean;
  score: number;
  level: ConcernLevel;
  warning: string;
  score_breakdown: Record<string, number>;
  main_reasons: string[];
  weather: WeatherPoint;
  recommendations: Recommendation[];
};

export type ScheduleAnalysis = {
  schedule_id: number;
  schedule_date: string;
  worksite: Worksite;
  weather_source: WeatherSource;
  weather: WeatherPoint[];
  totals: Record<ConcernLevel, number>;
  highest_concern_task_id: number | null;
  tasks: TaskAnalysis[];
  comparison: {
    critical_before: number;
    critical_after: number;
    conflicts_resolved: number;
    accepted_changes: number;
    changes: Array<{
      task_id: string;
      task_name: string;
      original_time: string;
      revised_time: string | null;
      original_zone: string;
      revised_zone: string;
      original_score: number;
      revised_score: number;
    }>;
  };
};

export type RootStackParamList = {
  Welcome: undefined;
  WorksiteSetup: undefined;
  ExcelUpload: undefined;
  WeatherOverview: undefined;
  Dashboard: undefined;
  TaskList: undefined;
  TaskDetails: { taskId: number };
  ScheduleComparison: undefined;
};
