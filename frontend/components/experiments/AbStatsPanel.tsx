'use client';

import React from 'react';
import { formatPValue } from '@/lib/helpers';

export interface AbStatistics {
  z_score: number;
  p_value: number;
  alpha: number;
  is_significant: boolean;
  absolute_diff_pct_points: number;
  relative_lift_pct: number | null;
  ci_low_pct_points: number;
  ci_high_pct_points: number;
  confidence_level_pct: number;
  observed_power: number;
  verdict: 'treatment_wins' | 'control_wins' | 'inconclusive';
}

const VERDICT_STYLE: Record<AbStatistics['verdict'], { label: string; cls: string }> = {
  treatment_wins: { label: 'Treatment wins', cls: 'bg-emerald-100 text-emerald-800 border-emerald-300' },
  control_wins: { label: 'Control wins', cls: 'bg-rose-100 text-rose-800 border-rose-300' },
  inconclusive: { label: 'Not significant yet', cls: 'bg-amber-100 text-amber-800 border-amber-300' },
};

export default function AbStatsPanel({ stats }: { stats: AbStatistics }) {
  const v = VERDICT_STYLE[stats.verdict];
  const signed = (x: number) => `${x > 0 ? '+' : ''}${x.toFixed(2)}`;
  return (
    <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs" data-testid="ab-stats-panel">
      <div className="p-2.5 bg-white rounded-lg border border-slate-200">
        <div className="text-slate-400">Verdict</div>
        <span className={`inline-block mt-1 px-2 py-0.5 rounded border font-semibold ${v.cls}`}>{v.label}</span>
      </div>
      <div className="p-2.5 bg-white rounded-lg border border-slate-200">
        <div className="text-slate-400">Significance</div>
        <div className="font-bold text-slate-900 font-mono mt-1">{formatPValue(stats.p_value)}</div>
        <div className="text-slate-400 mt-0.5">z = {stats.z_score.toFixed(2)}</div>
      </div>
      <div className="p-2.5 bg-white rounded-lg border border-slate-200">
        <div className="text-slate-400">{stats.confidence_level_pct}% CI (abs. diff)</div>
        <div className="font-bold text-slate-900 font-mono mt-1">
          [{signed(stats.ci_low_pct_points)}, {signed(stats.ci_high_pct_points)}] pp
        </div>
      </div>
      <div className="p-2.5 bg-white rounded-lg border border-slate-200">
        <div className="text-slate-400">Observed power</div>
        <div className="font-bold text-slate-900 font-mono mt-1">{(stats.observed_power * 100).toFixed(0)}%</div>
        {stats.observed_power < 0.8 && <div className="text-amber-600 mt-0.5">Under-powered</div>}
      </div>
    </div>
  );
}
