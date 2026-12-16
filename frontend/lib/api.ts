/**
 * LendLens Typed Frontend API Client
 */

// Same-origin by default: next.config.js proxies /api/* to the backend.
const API_BASE = process.env.NEXT_PUBLIC_API_BASE || '';

// A free-tier backend can take ~30-60s to wake from sleep. Retry gateway errors
// and network failures with backoff instead of failing the first page load.
const RETRY_DELAYS_MS = [2000, 5000, 10000, 15000];
const RETRYABLE_STATUS = new Set([502, 503, 504]);

const sleep = (ms: number) => new Promise(resolve => setTimeout(resolve, ms));

export async function fetchApi<T>(endpoint: string, options?: RequestInit): Promise<T> {
  const url = `${API_BASE}${endpoint}`;
  const method = (options?.method || 'GET').toUpperCase();
  // Only retry requests that are safe to repeat.
  const delays = method === 'GET' ? RETRY_DELAYS_MS : [];

  for (let attempt = 0; ; attempt++) {
    let res: Response;
    try {
      res = await fetch(url, {
        ...options,
        headers: {
          'Content-Type': 'application/json',
          ...options?.headers,
        },
        cache: 'no-store',
      });
    } catch (error) {
      if (attempt < delays.length) {
        await sleep(delays[attempt]);
        continue;
      }
      console.error(`Failed to fetch from ${endpoint}:`, error);
      throw error;
    }

    if (RETRYABLE_STATUS.has(res.status) && attempt < delays.length) {
      await sleep(delays[attempt]);
      continue;
    }
    if (!res.ok) {
      const error = new Error(`API Error: ${res.status} ${res.statusText}`);
      console.error(`Failed to fetch from ${endpoint}:`, error);
      throw error;
    }
    return await res.json();
  }
}

// 1. Dashboard
export async function getDashboardSummary(params?: {
  channel?: string;
  segment?: string;
  startDate?: string;
  endDate?: string;
}) {
  const q = new URLSearchParams();
  if (params?.channel && params.channel !== 'All') q.set('channel', params.channel);
  if (params?.segment && params.segment !== 'All') q.set('segment', params.segment);
  if (params?.startDate) q.set('start_date', params.startDate);
  if (params?.endDate) q.set('end_date', params.endDate);
  
  return fetchApi<any>(`/api/dashboard/summary?${q.toString()}`);
}

export async function getDashboardTrends() {
  return fetchApi<any[]>('/api/dashboard/trends');
}

// 2. Funnel
export async function getFunnelOverview(params?: {
  channel?: string;
  segment?: string;
}) {
  const q = new URLSearchParams();
  if (params?.channel && params.channel !== 'All') q.set('channel', params.channel);
  if (params?.segment && params.segment !== 'All') q.set('segment', params.segment);
  return fetchApi<any>(`/api/funnel/overview?${q.toString()}`);
}

export async function getFunnelDropoffs(stage?: string) {
  const q = stage ? `?stage=${stage}` : '';
  return fetchApi<any[]>(`/api/funnel/dropoffs${q}`);
}

export async function getStageTiming() {
  return fetchApi<any[]>('/api/funnel/stage-timing');
}

export async function getChannelPerformance() {
  return fetchApi<any[]>('/api/funnel/channels');
}

export async function getSegmentPerformance() {
  return fetchApi<any[]>('/api/funnel/segments');
}

// 3. Portfolio
export async function getPortfolioSummary() {
  return fetchApi<any>('/api/portfolio/summary');
}

export async function getVintageAnalysis() {
  return fetchApi<any[]>('/api/portfolio/vintages');
}

export async function getDelinquencyBuckets() {
  return fetchApi<any>('/api/portfolio/delinquency');
}

// 4. Credit Intelligence
export async function getCreditModelMetrics() {
  return fetchApi<any>('/api/credit/model-metrics');
}

export async function predictCreditRisk(payload: {
  monthly_income: number;
  credit_score: number;
  debt_to_income_ratio: number;
  requested_amount: number;
  requested_tenure_months: number;
  customer_segment: string;
  acquisition_channel: string;
}) {
  return fetchApi<any>('/api/credit/predict', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

// 5. Strategy Lab & Scenarios
export async function simulateScenario(payload: any) {
  return fetchApi<any>('/api/scenarios/simulate', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function getScenarios(scenario_type?: string) {
  const q = scenario_type ? `?scenario_type=${scenario_type}` : '';
  return fetchApi<any[]>(`/api/scenarios${q}`);
}

export async function getScenario(scenarioId: number) {
  return fetchApi<any>(`/api/scenarios/${scenarioId}`);
}

export async function createScenario(payload: {
  scenario_name: string;
  description?: string;
  scenario_type: string;
  assumptions: any;
}) {
  return fetchApi<any>('/api/scenarios', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function updateScenario(scenarioId: number, payload: {
  scenario_name?: string;
  description?: string;
  assumptions?: any;
}) {
  return fetchApi<any>(`/api/scenarios/${scenarioId}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  });
}

export async function deleteScenario(scenarioId: number) {
  return fetchApi<any>(`/api/scenarios/${scenarioId}`, {
    method: 'DELETE',
  });
}

export async function compareScenarios(scenarioIds: number[]) {
  return fetchApi<any>('/api/scenarios/compare', {
    method: 'POST',
    body: JSON.stringify({ scenario_ids: scenarioIds }),
  });
}

export async function getDecisionBrief(scenarioId: number) {
  return fetchApi<any>(`/api/scenarios/${scenarioId}/decision-brief`);
}

// 6. AI Product Copilot
export async function queryCopilot(query: string) {
  return fetchApi<any>('/api/copilot/query', {
    method: 'POST',
    body: JSON.stringify({ query }),
  });
}

export async function getExperimentSuggestions(problemArea?: string) {
  return fetchApi<any>('/api/copilot/experiment-suggestions', {
    method: 'POST',
    body: JSON.stringify({ problem_area: problemArea }),
  });
}

// 7. Product Experiments
export async function getExperiments(status?: string, sortBy: string = 'rice') {
  const q = new URLSearchParams();
  if (status && status !== 'All') q.set('status', status);
  if (sortBy) q.set('sort_by', sortBy);
  return fetchApi<any[]>(`/api/experiments?${q.toString()}`);
}

export async function getExperiment(experimentId: number) {
  return fetchApi<any>(`/api/experiments/${experimentId}`);
}

export async function createExperiment(payload: any) {
  return fetchApi<any>('/api/experiments', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function updateExperiment(experimentId: number, payload: any) {
  return fetchApi<any>(`/api/experiments/${experimentId}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  });
}

export async function deleteExperiment(experimentId: number) {
  return fetchApi<any>(`/api/experiments/${experimentId}`, {
    method: 'DELETE',
  });
}

export async function calculateSampleSize(payload: {
  baseline_rate_pct: number;
  mde_relative_pct: number;
  alpha?: number;
  power?: number;
  weekly_traffic?: number;
}) {
  return fetchApi<any>('/api/experiments/sample-size', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

// 8. Live Alerts
export async function getAlerts() {
  return fetchApi<any>('/api/alerts');
}

// 9. Fairness Audit
export async function getFairnessReport(dimension: string = 'customer_segment', threshold?: number) {
  const q = new URLSearchParams({ dimension });
  if (threshold !== undefined) q.set('threshold', String(threshold));
  return fetchApi<any>(`/api/fairness?${q.toString()}`);
}
