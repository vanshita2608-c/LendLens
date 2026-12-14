/**
 * Pure UI helpers (no React), kept here so they can be unit tested.
 */

export function timeAgo(iso: string, now: number = Date.now()): string {
  const diffSec = Math.max(0, Math.round((now - new Date(iso).getTime()) / 1000));
  if (diffSec < 60) return 'just now';
  const m = Math.round(diffSec / 60);
  if (m < 60) return `${m}m ago`;
  const h = Math.round(m / 60);
  if (h < 24) return `${h}h ago`;
  return `${Math.round(h / 24)}d ago`;
}

export function formatPValue(p: number): string {
  if (p < 0.001) return 'p < 0.001';
  return `p = ${p.toFixed(3)}`;
}

/** Show scalar metrics; one level of nested objects (per-tool outputs) is flattened. */
export function flattenMetrics(metrics: Record<string, any>, limit: number = 12): [string, any][] {
  const out: [string, any][] = [];
  for (const [key, val] of Object.entries(metrics)) {
    if (val === null || typeof val !== 'object') {
      out.push([key, val]);
    } else if (!Array.isArray(val)) {
      for (const [k, v] of Object.entries(val)) {
        if (v === null || typeof v !== 'object') out.push([k, v]);
      }
    }
  }
  return out.slice(0, limit);
}
