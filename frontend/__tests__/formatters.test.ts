import { describe, expect, it } from 'vitest';
import { formatINR, formatPercent, formatNumber, formatHours } from '@/lib/formatters';

describe('formatters', () => {
  it('formats crores compactly', () => {
    expect(formatINR(15824000, true)).toBe('₹1.58 Cr');
  });
  it('guards against bad input', () => {
    expect(formatINR(NaN)).toBe('₹0');
    expect(formatPercent(NaN)).toBe('0.0%');
    expect(formatNumber(NaN)).toBe('0');
  });
  it('uses Indian digit grouping', () => {
    expect(formatNumber(1234567)).toBe('12,34,567');
  });
  it('formats sub-hour durations in minutes', () => {
    expect(formatHours(0.25)).toBe('15m');
    expect(formatHours(2)).toBe('2.0h');
  });
});
