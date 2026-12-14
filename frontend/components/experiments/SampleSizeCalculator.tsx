'use client';

import React, { useState } from 'react';
import { Calculator } from 'lucide-react';
import { calculateSampleSize } from '@/lib/api';
import { formatNumber } from '@/lib/formatters';

export default function SampleSizeCalculator() {
  const [baseline, setBaseline] = useState(65);
  const [mde, setMde] = useState(5);
  const [power, setPower] = useState(0.8);
  const [weeklyTraffic, setWeeklyTraffic] = useState(800);
  const [result, setResult] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const run = async () => {
    try {
      setLoading(true);
      setError(null);
      setResult(await calculateSampleSize({
        baseline_rate_pct: baseline,
        mde_relative_pct: mde,
        power,
        weekly_traffic: weeklyTraffic || undefined,
      }));
    } catch {
      setResult(null);
      setError('Check the inputs: the baseline × (1 + lift) must stay below 100%.');
    } finally {
      setLoading(false);
    }
  };

  const field = 'w-full mt-1 px-2.5 py-1.5 rounded-lg border border-slate-200 text-sm font-mono';

  return (
    <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm space-y-4">
      <div className="flex items-center gap-2">
        <Calculator className="w-4 h-4 text-indigo-600" />
        <h3 className="text-sm font-bold text-slate-900">Sample Size Planner</h3>
        <span className="text-xs text-slate-400">Two-sided test, α = 0.05</span>
      </div>
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs text-slate-500">
        <label>Baseline conversion (%)
          <input type="number" className={field} value={baseline} min={0.1} max={99.9} step={0.1}
            onChange={e => setBaseline(parseFloat(e.target.value))} />
        </label>
        <label>Min. detectable lift (relative %)
          <input type="number" className={field} value={mde} step={0.5}
            onChange={e => setMde(parseFloat(e.target.value))} />
        </label>
        <label>Power
          <select className={field} value={power} onChange={e => setPower(parseFloat(e.target.value))}>
            <option value={0.8}>80%</option>
            <option value={0.9}>90%</option>
          </select>
        </label>
        <label>Weekly applicants (both arms)
          <input type="number" className={field} value={weeklyTraffic} min={1}
            onChange={e => setWeeklyTraffic(parseInt(e.target.value, 10))} />
        </label>
      </div>
      <div className="flex items-center gap-4 flex-wrap">
        <button onClick={run} disabled={loading}
          className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 disabled:opacity-50">
          {loading ? 'Calculating…' : 'Calculate'}
        </button>
        {result && (
          <div className="text-xs text-slate-700">
            Need <strong className="font-mono">{formatNumber(result.sample_size_per_arm)}</strong> per arm
            ({formatNumber(result.total_sample_size)} total) to detect {result.baseline_rate_pct}% → {result.target_rate_pct}%
            {result.estimated_duration_weeks && <> · about <strong>{result.estimated_duration_weeks} weeks</strong> of traffic</>}
          </div>
        )}
        {error && <div className="text-xs text-rose-600">{error}</div>}
      </div>
    </div>
  );
}
