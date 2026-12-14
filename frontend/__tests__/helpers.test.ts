import { describe, expect, it } from 'vitest';
import { timeAgo, formatPValue, flattenMetrics } from '@/lib/helpers';

describe('timeAgo', () => {
  const now = Date.parse('2026-12-14T12:00:00Z');
  it('buckets elapsed time', () => {
    expect(timeAgo('2026-12-14T11:59:30Z', now)).toBe('just now');
    expect(timeAgo('2026-12-14T11:48:00Z', now)).toBe('12m ago');
    expect(timeAgo('2026-12-14T08:00:00Z', now)).toBe('4h ago');
    expect(timeAgo('2026-12-11T12:00:00Z', now)).toBe('3d ago');
  });
  it('never returns negative times for clock skew', () => {
    expect(timeAgo('2026-12-14T12:05:00Z', now)).toBe('just now');
  });
});

describe('formatPValue', () => {
  it('floors tiny p-values', () => {
    expect(formatPValue(1e-9)).toBe('p < 0.001');
  });
  it('shows three decimals otherwise', () => {
    expect(formatPValue(0.0342)).toBe('p = 0.034');
  });
});

describe('flattenMetrics', () => {
  it('keeps scalars and flattens one level of per-tool objects', () => {
    const out = flattenMetrics({
      overall_conversion_pct: 35,
      get_portfolio_indicators: { active_loans: 25, par30_delinquency_pct: 0 },
      get_channel_metrics: [{ channel: 'Organic' }],
    });
    expect(out).toEqual([
      ['overall_conversion_pct', 35],
      ['active_loans', 25],
      ['par30_delinquency_pct', 0],
    ]);
  });
  it('respects the limit', () => {
    const many = Object.fromEntries(Array.from({ length: 20 }, (_, i) => [`k${i}`, i]));
    expect(flattenMetrics(many, 5)).toHaveLength(5);
  });
});
