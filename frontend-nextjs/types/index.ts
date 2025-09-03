export interface User {
  user_id: string;
  email: string;
  username: string;
  full_name: string;
  role: string;
}

export interface TenantInfo {
  organization: string;
  role: string;
  tenant_id: string;
}

export interface AuthState {
  authenticated: boolean;
  access_token: string | null;
  user_info: User | null;
  user_id: string | null;
  tenant_info: TenantInfo | null;
}

export interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
  structured_data?: any;
  confidence?: number;
  user_id?: string;
  timestamp?: string;
}

export interface LogEntry {
  timestamp: string;
  severity: string;
  message: string;
  source: string;
  line_number: string;
  error_type: string;
}

export interface AnalysisSummary {
  success: boolean;
  total_entries: number;
  critical_issues: number;
  error_rate: number;
  severity_distribution: Record<string, number>;
  message?: string;
}

export interface ChartData {
  name: string;
  value: number;
}

export interface ChartResponse {
  success: boolean;
  chart_data: ChartData[];
  message?: string;
}

export interface DetailedAnalysis {
  success: boolean;
  entries: LogEntry[];
  total: number;
  message?: string;
}

export interface SummaryTableEntry {
  timestamp: string;
  error_type: string;
  error_description: string;
  severity: string;
  location: string;
  suggested_solution: string;
}

export interface SummaryTableResponse {
  success: boolean;
  entries: SummaryTableEntry[];
  total_errors: number;
  critical_errors: number;
  message?: string;
}

export interface RAGStats {
  rag_available: boolean;
  user_knowledge_chunks: number;
  user_index_size: number;
  user_recent_knowledge: Array<{
    question: string;
    answer: string;
  }>;
  message?: string;
}

export interface UserStats {
  success: boolean;
  total_entries: number;
  error_entries: number;
  files: number;
  analysis: number;
  daily_activity?: Array<{
    date: string;
    entries: number;
  }>;
  message?: string;
}

export interface UploadResponse {
  file_id: string;
  entries_processed: number;
  user_file_count: number;
  errors_found: number;
  actual_processed_date: string;
  message?: string;
}

export interface AvailableDatesResponse {
  dates: string[];
  user_file_count: number;
  message?: string;
}

export interface StreamMetadata {
  stream_id: string;
  structured_data?: any;
  confidence_score?: number;
}

export interface StreamProgress {
  type: 'progress';
  message: string;
}

export interface StreamContent {
  type: 'content';
  full_text: string;
}

export interface StreamComplete {
  type: 'complete';
  final_text: string;
}

export interface StreamError {
  type: 'error';
  message: string;
}

export type StreamEvent = StreamMetadata | StreamProgress | StreamContent | StreamComplete | StreamError; 

// Advanced Analytics Types
export interface ErrorCluster {
  cluster_id: number;
  representative_error: string;
  count: number;
  percentage: number;
}

export interface TrendAnalysis {
  hourly_error_pattern: Array<{
    hour: string;
    errors: number;
    criticals: number;
  }>;
  peak_error_hour: string | null;
  total_error_hours: number;
  error_trend: 'increasing' | 'decreasing' | 'stable';
  average_errors_per_hour: number;
  max_errors_per_hour: number;
}

export interface Anomaly {
  type: string;
  hour: number;
  actual_count: number;
  expected_range: string;
  severity: 'high' | 'medium' | 'low';
}

export interface PerformanceMetrics {
  response_times?: {
    average_ms: number;
    median_ms: number;
    p95_ms: number;
    max_ms: number;
    total_measurements: number;
  };
  bottlenecks: Array<{
    timestamp: string;
    operation: string;
    duration_ms: number;
  }>;
}

export interface ServiceDependency {
  service: string;
  total_interactions: number;
  error_rate: number;
  health_status: 'healthy' | 'degraded' | 'critical';
}

export interface AdvancedAnalyticsSummary {
  success: boolean;
  date: string;
  user_id: string;
  error_analysis: {
    error_clusters: ErrorCluster[];
    trend_analysis: TrendAnalysis;
    anomalies: Anomaly[];
    total_errors_analyzed: number;
  };
  performance_metrics: PerformanceMetrics;
  service_dependencies: {
    service_interactions: ServiceDependency[];
    dependency_health: Record<string, any>;
  };
  total_entries_analyzed: number;
}

export interface HeatmapData {
  day: string;
  hour: number;
  intensity: number;
  value: number;
}

export interface HeatmapResponse {
  success: boolean;
  chart_type: string;
  heatmap_data: HeatmapData[];
  max_intensity: number;
  total_data_points: number;
}

export interface NetworkNode {
  id: string;
  name: string;
  size: number;
  color: string;
  health_score: number;
  error_rate: number;
  interactions: number;
}

export interface NetworkLink {
  source: string;
  target: string;
  strength: number;
}

export interface NetworkGraphResponse {
  success: boolean;
  chart_type: string;
  nodes: NetworkNode[];
  links: NetworkLink[];
  total_services: number;
}

export interface TimelineData {
  time: string;
  hour: string;
  errors: number;
  warnings: number;
  info_messages: number;
  response_time_ms: number;
  total_events: number;
}

export interface MultiTimelineResponse {
  success: boolean;
  chart_type: string;
  timeline_data: TimelineData[];
}

export interface FlowNode {
  id: number;
  name: string;
  category: 'source' | 'error_type' | 'severity';
}

export interface FlowLink {
  source: number;
  target: number;
  value: number;
}

export interface ErrorFlowResponse {
  success: boolean;
  chart_type: string;
  nodes: FlowNode[];
  links: FlowLink[];
}

export interface CorrelationData {
  metric1: string;
  metric2: string;
  correlation: number;
  strength: 'strong' | 'moderate' | 'weak';
}

export interface CorrelationResponse {
  success: boolean;
  chart_type: string;
  correlation_data: CorrelationData[];
}