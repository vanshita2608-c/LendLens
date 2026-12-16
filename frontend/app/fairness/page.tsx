'use client';

import React, { useEffect, useState } from 'react';
import {
  Scale, AlertTriangle, AlertCircle, Info, ShieldAlert, Cpu,
} from 'lucide-react';
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, ReferenceLine, Legend,
} from 'recharts';
import { getFairnessReport } from '@/lib/api';
import { formatNumber } from '@/lib/formatters';
import { formatPValue } from '@/lib/helpers';

// Validated categorical pair (CVD ΔE 22, contrast ≥ 3:1 on white).
const SERIES = { primary: '#4f46e5', secondary: '#0d9488' };
const AXIS = { fontSize: 11, fill: '#64748b' };

const SEVERITY = {
  critical: { icon: ShieldAlert, label: 'Critical', cls: 'border-rose-200 bg-rose-50 text-rose-900', iconCls: 'text-rose-600' },
  warning: { icon: AlertTriangle, label: 'Warning', cls: 'border-amber-200 bg-amber-50 text-amber-900', iconCls: 'text-amber-600' },
  info: { icon: Info, label: 'Note', cls: 'border-slate-200 bg-slate-50 text-slate-800', iconCls: 'text-slate-500' },
} as const;

const fmtPct = (v: number | null | undefined, d = 1) => (v === null || v === undefined ? '—' : `${v.toFixed(d)}%`);
const fmtPp = (v: number | null | undefined) => (v === null || v === undefined ? '—' : `${v > 0 ? '+' : ''}${v.toFixed(1)} pp`);

function ChartTooltip({ active, payload, label }: any) {
  if (!active || !payload?.length) return null;
  return (
    <div className="bg-white border border-slate-200 rounded-lg shadow-lg px-3 py-2 text-xs">
      <div className="font-semibold text-slate-900 mb-1">{label}</div>
      {payload.map((p: any) => (
        <div key={p.dataKey} className="flex items-center gap-2 text-slate-700">
          <span className="w-2.5 h-2.5 rounded-sm" style={{ background: p.color }} />
          <span>{p.name}:</span>
          <span className="font-mono font-semibold text-slate-900">{fmtPct(p.value)}</span>
        </div>
      ))}
    </div>
  );
}

function StatTile({ label, value, sub, flagged }: { label: string; value: string; sub?: string; flagged?: boolean }) {
  return (
    <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-sm">
      <div className="text-xs text-slate-500 font-medium">{label}</div>
      <div className="mt-1 flex items-center gap-2">
        <span className="text-2xl font-bold text-slate-900 font-mono">{value}</span>
        {flagged && (
          <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded border text-[10px] font-semibold border-rose-200 bg-rose-50 text-rose-700">
            <AlertCircle className="w-3 h-3" /> Flagged
          </span>
        )}
      </div>
      {sub && <div className="text-xs text-slate-500 mt-1">{sub}</div>}
    </div>
  );
}

export default function FairnessPage() {
  const [dimension, setDimension] = useState('customer_segment');
  const [threshold, setThreshold] = useState<number | undefined>(undefined);
  const [report, setReport] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    getFairnessReport(dimension, threshold)
      .then(r => { if (!cancelled) { setReport(r); setError(null); } })
      .catch(() => { if (!cancelled) setError('Could not load the fairness audit.'); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [dimension, threshold]);

  const groups: any[] = report?.groups || [];
  const ref = groups.find(g => g.is_reference);
  const fourFifthsLine = ref ? ref.approval_rate_pct * (report?.thresholds?.air_flag ?? 0.8) : null;
  const s = report?.summary || {};
  const overall = report?.overall_model;

  const approvalData = groups.map(g => ({ group: g.group, approval: g.approval_rate_pct }));
  const errorData = groups
    .filter(g => g.model.observed_loans > 0)
    .map(g => ({
      group: g.group,
      tpr: g.model.true_positive_rate_pct,
      fpr: g.model.false_positive_rate_pct,
    }));

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      {/* Header */}
      <div className="pb-4 border-b border-slate-200">
        <div className="flex items-center gap-2">
          <span className="px-2.5 py-0.5 rounded text-xs font-semibold uppercase tracking-wider bg-indigo-50 text-indigo-700 border border-indigo-200">
            Responsible Lending
          </span>
          <span className="text-xs text-slate-500 font-mono">Four-fifths rule · equalized odds · calibration</span>
        </div>
        <h1 className="text-2xl font-bold text-slate-900 mt-1 flex items-center gap-2">
          <Scale className="w-6 h-6 text-indigo-600" />
          Fairness Audit
        </h1>
        <p className="text-slate-500 text-sm mt-0.5">
          Are some groups approved less, charged more, or misjudged by the credit model? Computed live from every assessed application.
        </p>
      </div>

      {/* Filters: one row above the charts */}
      <div className="flex flex-wrap items-center gap-3">
        <div className="inline-flex rounded-lg border border-slate-200 bg-white p-0.5" role="tablist" aria-label="Group by">
          {(report?.available_dimensions || [
            { key: 'customer_segment', label: 'Customer segment' },
            { key: 'income_band', label: 'Income band' },
            { key: 'acquisition_channel', label: 'Acquisition channel' },
          ]).map((d: any) => (
            <button
              key={d.key}
              role="tab"
              aria-selected={dimension === d.key}
              onClick={() => setDimension(d.key)}
              className={`px-3 py-1.5 text-xs font-semibold rounded-md transition-colors ${
                dimension === d.key ? 'bg-indigo-600 text-white' : 'text-slate-600 hover:bg-slate-50'
              }`}
            >
              {d.label}
            </button>
          ))}
        </div>
        <label className="text-xs text-slate-600 flex items-center gap-2">
          Model flags high risk at PD ≥
          <select
            value={threshold ?? 'default'}
            onChange={e => setThreshold(e.target.value === 'default' ? undefined : parseFloat(e.target.value))}
            className="px-2 py-1 rounded-md border border-slate-200 bg-white font-mono"
          >
            <option value="default">
              Model cutoff{threshold === undefined && report ? ` (${report.model_threshold.toFixed(2)})` : ''}
            </option>
            {[0.25, 0.3, 0.35, 0.4, 0.45].map(t => <option key={t} value={t}>{t.toFixed(2)}</option>)}
          </select>
        </label>
        {loading && <span className="text-xs text-slate-400">Updating…</span>}
      </div>

      {error && <div className="p-4 rounded-xl border border-rose-200 bg-rose-50 text-sm text-rose-700">{error}</div>}

      {report && (
        <>
          {report.dimension_is_model_input && (
            <div className="flex items-start gap-3 p-4 rounded-xl border border-amber-200 bg-amber-50 text-sm text-amber-900">
              <Cpu className="w-4 h-4 mt-0.5 shrink-0 text-amber-600" />
              <span>
                <strong>{report.dimension_label} is a model input.</strong> The credit model sees this attribute directly,
                so it can score two applicants differently even when everything else about them is the same.
              </span>
            </div>
          )}

          {/* Headline numbers */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <StatTile
              label="Lowest approval ratio"
              value={s.min_adverse_impact_ratio != null ? `${s.min_adverse_impact_ratio.toFixed(2)}×` : '—'}
              sub={s.min_air_group ? `${s.min_air_group} vs ${report.reference_group} · line at 0.80×` : undefined}
              flagged={s.min_adverse_impact_ratio != null && s.min_adverse_impact_ratio < report.thresholds.air_flag}
            />
            <StatTile
              label="Largest wrongful-flag gap"
              value={s.max_fpr_gap_pp != null ? fmtPp(s.max_fpr_gap_pp) : '—'}
              sub={s.max_fpr_gap_group ? `Good payers flagged: ${s.max_fpr_gap_group} vs ${report.model_reference_group}` : undefined}
              flagged={s.max_fpr_gap_pp != null && s.max_fpr_gap_pp > report.thresholds.error_rate_gap_flag_pp}
            />
            <StatTile
              label="Largest calibration gap"
              value={s.max_abs_calibration_gap_pp != null ? `${s.max_abs_calibration_gap_pp.toFixed(1)} pp` : '—'}
              sub={s.max_calibration_gap_group ? `Predicted vs actual default rate · ${s.max_calibration_gap_group}` : undefined}
            />
            <StatTile
              label="Model on real outcomes"
              value={overall ? fmtPct(overall.true_positive_rate_pct, 0) : '—'}
              sub={overall ? `of defaulters caught · ${fmtPct(overall.false_positive_rate_pct, 0)} of good payers flagged · ${formatNumber(overall.observed_loans)} loans` : undefined}
            />
          </div>

          {/* Findings */}
          <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm space-y-3">
            <h2 className="text-sm font-bold text-slate-900">
              Findings <span className="text-slate-400 font-normal">({report.findings.length})</span>
            </h2>
            {report.findings.length === 0 ? (
              <p className="text-sm text-slate-500">No group crosses a fairness threshold for this view.</p>
            ) : (
              <ul className="space-y-2">
                {report.findings.map((f: any, i: number) => {
                  const sev = SEVERITY[f.severity as keyof typeof SEVERITY] || SEVERITY.info;
                  const Icon = sev.icon;
                  return (
                    <li key={i} className={`flex items-start gap-2.5 p-3 rounded-lg border text-sm ${sev.cls}`}>
                      <Icon className={`w-4 h-4 mt-0.5 shrink-0 ${sev.iconCls}`} />
                      <span>
                        <span className="font-semibold">{sev.label} · {f.lens === 'model' ? 'Model' : 'Decisions'}: </span>
                        {f.message}
                      </span>
                    </li>
                  );
                })}
              </ul>
            )}
          </div>

          {/* Charts */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm">
              <h2 className="text-sm font-bold text-slate-900">Approval rate by group</h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Dashed line: four-fifths of the best-treated group ({report.reference_group}). Bars below it fail the rule.
              </p>
              <div className="h-64 mt-3">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={approvalData} margin={{ top: 16, right: 16, left: 0, bottom: 0 }}>
                    <CartesianGrid vertical={false} stroke="#f1f5f9" />
                    <XAxis dataKey="group" tick={AXIS} axisLine={{ stroke: '#e2e8f0' }} tickLine={false} />
                    <YAxis tick={AXIS} axisLine={false} tickLine={false} unit="%" domain={[0, 100]} />
                    <Tooltip content={<ChartTooltip />} cursor={{ fill: '#f8fafc' }} />
                    {fourFifthsLine != null && (
                      <ReferenceLine
                        y={fourFifthsLine}
                        stroke="#475569"
                        strokeDasharray="4 4"
                        label={{ value: `0.80× line (${fourFifthsLine.toFixed(1)}%)`, position: 'insideTopRight', fontSize: 11, fill: '#475569' }}
                      />
                    )}
                    <Bar dataKey="approval" name="Approval rate" fill={SERIES.primary} isAnimationActive={false} radius={[4, 4, 0, 0]} maxBarSize={48} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm">
              <h2 className="text-sm font-bold text-slate-900">Model error rates by group</h2>
              <p className="text-xs text-slate-500 mt-0.5">
                On loans with a known outcome that the model never saw in training. Fair models catch defaulters and flag good payers at similar rates across groups.
              </p>
              <div className="h-64 mt-3">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={errorData} margin={{ top: 16, right: 16, left: 0, bottom: 0 }} barGap={2}>
                    <CartesianGrid vertical={false} stroke="#f1f5f9" />
                    <XAxis dataKey="group" tick={AXIS} axisLine={{ stroke: '#e2e8f0' }} tickLine={false} />
                    <YAxis tick={AXIS} axisLine={false} tickLine={false} unit="%" domain={[0, 100]} />
                    <Tooltip content={<ChartTooltip />} cursor={{ fill: '#f8fafc' }} />
                    <Legend
                      wrapperStyle={{ fontSize: 11 }}
                      iconType="square"
                      formatter={(value: string) => <span style={{ color: '#475569' }}>{value}</span>}
                    />
                    <Bar dataKey="tpr" name="Defaulters caught" fill={SERIES.secondary} isAnimationActive={false} radius={[4, 4, 0, 0]} maxBarSize={32} />
                    <Bar dataKey="fpr" name="Good payers wrongly flagged" fill={SERIES.primary} isAnimationActive={false} radius={[4, 4, 0, 0]} maxBarSize={32} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Table view */}
          <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="bg-slate-50 border-b border-slate-200 text-slate-500 text-left">
                  <th className="py-2.5 px-3 font-semibold">{report.dimension_label}</th>
                  <th className="py-2.5 px-3 font-semibold text-right">Applications</th>
                  <th className="py-2.5 px-3 font-semibold text-right">Approved</th>
                  <th className="py-2.5 px-3 font-semibold text-right">Ratio vs best</th>
                  <th className="py-2.5 px-3 font-semibold text-right">Gap significance</th>
                  <th className="py-2.5 px-3 font-semibold text-right">Avg credit score</th>
                  <th className="py-2.5 px-3 font-semibold text-right">Avg interest rate</th>
                  <th className="py-2.5 px-3 font-semibold text-right">Actual default rate</th>
                  <th className="py-2.5 px-3 font-semibold text-right">Predicted default rate</th>
                  <th className="py-2.5 px-3 font-semibold text-right">Defaulters caught</th>
                  <th className="py-2.5 px-3 font-semibold text-right">Good payers flagged</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-slate-700">
                {groups.map(g => {
                  const failsAir = g.adverse_impact_ratio != null && g.adverse_impact_ratio < report.thresholds.air_flag && !g.low_sample;
                  return (
                    <tr key={g.group}>
                      <td className="py-2.5 px-3 font-semibold text-slate-900">
                        {g.group}
                        {g.is_reference && <span className="ml-1.5 text-[10px] font-medium text-slate-400">(reference)</span>}
                        {g.low_sample && <span className="ml-1.5 text-[10px] font-medium text-amber-600">(small sample)</span>}
                      </td>
                      <td className="py-2.5 px-3 text-right font-mono">{formatNumber(g.applications)}</td>
                      <td className="py-2.5 px-3 text-right font-mono">{fmtPct(g.approval_rate_pct)}</td>
                      <td className={`py-2.5 px-3 text-right font-mono ${failsAir ? 'text-rose-700 font-bold' : ''}`}>
                        {g.adverse_impact_ratio != null ? `${g.adverse_impact_ratio.toFixed(2)}×` : '—'}
                        {failsAir && <AlertCircle className="inline w-3 h-3 ml-1 -mt-0.5" aria-label="Below four-fifths line" />}
                      </td>
                      <td className="py-2.5 px-3 text-right font-mono">{g.approval_gap_p_value != null ? formatPValue(g.approval_gap_p_value) : '—'}</td>
                      <td className="py-2.5 px-3 text-right font-mono">{g.avg_credit_score}</td>
                      <td className="py-2.5 px-3 text-right font-mono">
                        {fmtPct(g.pricing.avg_interest_rate_pct, 2)}
                        {g.pricing.rate_gap_pp ? <span className="text-slate-400"> ({g.pricing.rate_gap_pp > 0 ? '+' : ''}{g.pricing.rate_gap_pp.toFixed(2)})</span> : null}
                      </td>
                      <td className="py-2.5 px-3 text-right font-mono">{fmtPct(g.model.observed_default_rate_pct)}</td>
                      <td className="py-2.5 px-3 text-right font-mono">{fmtPct(g.model.mean_predicted_pd_pct)}</td>
                      <td className="py-2.5 px-3 text-right font-mono">{fmtPct(g.model.true_positive_rate_pct)}</td>
                      <td className="py-2.5 px-3 text-right font-mono">{fmtPct(g.model.false_positive_rate_pct)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {/* Disclosures */}
          <div className="p-5 rounded-2xl border border-slate-200 bg-slate-50 space-y-2">
            <h2 className="text-sm font-bold text-slate-900">How to read this audit</h2>
            <ul className="list-disc pl-5 space-y-1 text-xs text-slate-600">
              {report.disclosures.map((d: string, i: number) => <li key={i}>{d}</li>)}
            </ul>
          </div>
        </>
      )}
    </div>
  );
}
