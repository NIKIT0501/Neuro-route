// Types mirror the real FastAPI response schemas (checked against live responses). Only the fields the UI reads are listed.
export type Severity = "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";
export type Level = "low" | "medium" | "high";

export interface DatasetSummary { id: string; name: string; source: string; status: string; seed: number | null; n_rows: number; n_variables: number; n_events: number; start: string; end: string; step_seconds: number; has_ground_truth: boolean; created_at: string }
export interface VariableMeta { name: string; role: string; unit: string; component: string; min_value: number; max_value: number; nominal: number; action_cost: number }
export interface DatasetDetail extends DatasetSummary { variables: VariableMeta[]; scenarios: { episode_id: number; name: string; start_step: number; maintenance_start_step: number | null; n_faults: number }[] }
export interface VarStats { unit: string; count: number; missing: number; mean: number; std: number; min: number; p25: number; median: number; p75: number; max: number }
export interface Quality { total_observations: number; raw_rows: number; n_variables: number; n_features: number; n_events: number; missing_values_raw: Record<string, number>; missing_values_total_raw: number; missing_values_after_cleaning: Record<string, number>; duplicate_records: number; duplicate_timestamps: number; timestamp_coverage: { start: string; end: string; step_seconds: number; expected_steps: number; observed_unique_steps: number; coverage: number; missing_steps: number; regular: boolean }; outliers_flagged: Record<string, number>; spikes_corrected: Record<string, number>; invalid_values_nullified: Record<string, number>; validation_warnings: string[] }
export interface DatasetStats { dataset_id: string; variables: Record<string, VarStats>; quality: Quality }
export interface Preview { dataset_id: string; source: string; columns: string[]; rows: (string | number | null)[][]; offset: number; total_rows: number }

export interface Incident { id: string; kind: string; start: string; end: string; max_severity: Severity; anomalous_variables: string[]; top_root_candidate: string | null; top_root_confidence: number | null }
export interface GraphNode { id: string; label: string; unit: string; role: string; component: string; exogenous: boolean; anomaly: { count: number; max_severity: Severity | null; [k: string]: unknown }; root_cause: { rank?: number; confidence?: number; score?: number } | null; downstream_impact: boolean; explained_effect: boolean }
export interface GraphEdge { id: string; source: string; target: string; direction: string; lag: number; contemporaneous: boolean; sign: string; weight: number; confidence: number; status: string; style: string; on_root_path: boolean; evidence: string[] }
export interface GraphView { run_id: string; nodes: GraphNode[]; edges: GraphEdge[]; legend: Record<string, string>; n_edges_total: number; n_edges_shown: number }
export interface Anomaly { id: number; method: string; variable: string; anomaly_type: string; direction: string; detected_at: string; onset_at: string; end_at: string; peak_at: string; duration_steps: number; observed_value: number | null; expected_value: number | null; unit: string; score: number; threshold: number; severity: Severity; severity_basis: string; explanation: string; related_variables: string[] }
export interface AnomalyStats { total: number; by_severity: Record<Severity, number>; by_method: { method: string; count: number }[]; by_variable: Record<string, number>; by_type: Record<string, number>; first_detected_at: string | null; last_detected_at: string | null; mean_duration_steps: number }
export interface Hypothesis { rank: number; root_variable: string; label: string; score: number; confidence: number; components: Record<string, number>; mechanism_shift_z: number | null; onset_at: string | null; temporal_evidence: string[]; graph_evidence: string[]; explanation: string; alternatives: unknown[]; uncertainty: string[]; downstream: { variable?: string; label?: string; path?: string[]; [k: string]: unknown }[]; supporting_anomalies: Anomaly[] | unknown[] }
export interface Reliability { incident_id: string; overall: Level; limiting_component: string; components: Record<string, { level?: Level; score?: number; [k: string]: unknown }>; warnings: string[]; causal_statement: string; method_note: string }
export interface ControllableInfo { variable: string; current_value: number; min: number; max: number }
export interface Dashboard {
  pipeline: { stage: string; status: string; detail: string; endpoint: string }[];
  overview: { run_id: string; dataset_id: string; anomaly_run_id: string; selected_incident_id: string | null; n_edges: number; n_incidents: number; incidents: Incident[]; reliability_overall: Level; reliability_limiting_component: string };
  causal_graph: GraphView;
  anomaly_monitoring: { statistics: AnomalyStats; top_anomalies: Anomaly[] };
  what_if: { available: boolean; reason: string | null; controllable: ControllableInfo[]; targets: string[] };
  optimization: { computed: boolean; reason: string | null; status: string | null };
  explanation: { root_cause_hypotheses: Hypothesis[]; reliability: Reliability | null; sensor_warnings: string[] };
}
export interface RootCauseIncident { id: string; start: string; end: string; anomalous_variables: string[]; n_anomalies: number; max_severity: Severity; kind: string; explained_variables: string[]; hypotheses: Hypothesis[]; note: string | null }
export interface RootCausePage { run_id: string; total: number; method_note: string; weights: Record<string, number>; items: RootCauseIncident[] }
export interface SensorDiagnostics { variables: { variable: string; missing_fraction: number; frozen_steps: number; n_spikes: number; spikes_corrected: number; reliability: number; flags: number }[]; flags: { variable: string; kind: string; start: string; end: string; n_steps: number; evidence: string }[]; propagation: { variable: string; kind: string; start: string; end: string; shift_z: number; verdict: string; explanation: string }[]; warnings: string[]; limitations: string[] }

export interface Series { variable: string; unit: string; provenance: string; observed_steps: number[]; observed: number[]; steps: number[]; central: number[]; lo: number[]; hi: number[] }
export interface InterventionOut { variable: string; unit: string; role: string; type: string; current_value: number; proposed_value: number; change: number; direction: string; allowed_range: number[]; start_step: number; ramp_steps: number; cost: number; cost_label: string; hypothetical: boolean; safety_constraints: string[]; expected_effects: { variable: string; path: string[]; lags: number[]; sign: string }[]; note: string | null }
export interface TargetOut { variable: string; z_now_observed: number; z_end: number; z_end_lo: number; z_end_hi: number; z_baseline_end: number; severity_now: Severity; severity_end: Severity; met: boolean; met_probability: number; checkpoints: Record<string, number> }
export interface DownstreamOut { variable: string; unit: string; baseline_end: number; end: number; delta: number; delta_lo: number; delta_hi: number; delta_z: number; edges_used: string[] }
export interface Outcome {
  name: string; kind: string; provenance: string; interventions: InterventionOut[]; series: Record<string, Series>; targets: TargetOut[]; downstream: DownstreamOut[];
  cost: { total: number; label: string }; disruption: number; disruption_note: string; residual_risk: number; residual_risk_lo: number; residual_risk_hi: number; objective: number;
  target_met: boolean; target_probability: number; settle_step: number | null; safety: { ok: boolean; violations: string[]; illustrative: boolean };
  extrapolation_flag: boolean; confidence: { level: Level; score: number; basis: string[]; covers: string }; edges_used: string[]; warnings: string[];
}
export interface Explanation { summary: string[]; why_selected: string[]; why_not_alternatives: string[]; causal_edges_used: string[]; expected_improvement: string[]; constraints: string[]; uncertainty: string[]; limitations: string[]; disclaimer: string }
export interface WhatIfResult { simulation_id: string; scenario_id: string; created_at: string; baseline: Outcome; outcome: Outcome; explanation: Explanation }
export interface ScenarioDetail { scenario_id: string; name: string; incident_id: string | null; interventions: { variable: string; type: string; value: number; start_step?: number; ramp_steps?: number }[]; created_at: string }
export interface ComparisonRow { name: string; kind: string; interventions: unknown[]; target_met: boolean; target_probability: number; worst_target_z_now: number; worst_target_z_end: number; cost: number; disruption: number; residual_risk: number; objective: number; safety_ok: boolean; confidence: Level; extrapolation_flag: boolean }
export interface ComparisonResult { simulation_id: string; created_at: string; rows: ComparisonRow[]; outcomes: Outcome[]; skipped: { name?: string; reason?: string }[]; explanations: Record<string, Explanation>; best: string | null }
export interface OptimizationResult { simulation_id: string; created_at: string; result: { status: string; selected: Outcome | null; baseline: Outcome; candidates: { interventions?: unknown[]; objective?: number; [k: string]: unknown }[]; infeasibility: string[]; smallest_effective: { interventions: { variable: string; direction: string; selected_move: number | null; point_model_minimum_move: number | null; robustness_margin: number | null; largest_move_that_fails: number | null }[]; note: string } | null; weights: Record<string, number>; constraints: { max_interventions: number; [k: string]: unknown }; n_evaluated: number; notes: string[] }; explanation: Explanation }
export interface SimListItem { simulation_id: string; kind: string; status: string; causal_run_id: string; scenario_id: string | null; summary: string; created_at: string }
export interface CausalRunItem { run_id: string; dataset_id: string; anomaly_run_id: string; status: string; n_edges: number; n_incidents: number; has_evaluation: boolean; created_at: string }
export interface HealthInfo { status: string; [k: string]: unknown }

export interface EdgeDetail { id: string; source: string; target: string; direction: string; lag: number; sign: string; strength: number; partial_correlation: number; p_value: number; confidence: number; lag_confidence: number; status: string; method: string; evidence: string[]; causal_claim: string }
export interface VariableRelations { run_id: string; node: { id: string; label: string; unit: string; role: string; component: string; exogenous: boolean; autocorrelation: number | null; n_parents: number; n_children: number }; parents: EdgeDetail[]; children: EdgeDetail[]; undirected: EdgeDetail[]; ancestors: { variable: string; path: string[]; total_lag_steps: number; path_confidence: number }[]; descendants: { variable: string; path: string[]; total_lag_steps: number; path_confidence: number }[]; anomaly: { status: string; count: number; max_severity: Severity | null; incident_ids: string[] } }
export interface EdgeEvidence { run_id: string; edge: EdgeDetail; interpretation: string; used_in_hypotheses: { incident_id: string; root_variable: string; rank: number }[] }
