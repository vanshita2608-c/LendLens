'use client';

import React, { useState, useEffect, useRef, useCallback } from 'react';
import Link from 'next/link';
import { 
  Bell, 
  AlertTriangle, 
  AlertCircle, 
  CheckCircle2, 
  Sparkles, 
  ArrowRight, 
  Check, 
  Trash2,
  GitMerge,
  PieChart,
  Lightbulb,
  FlaskConical,
  Scale
} from 'lucide-react';

import { getAlerts } from '@/lib/api';
import { timeAgo } from '@/lib/helpers';

type Severity = 'critical' | 'warning' | 'info' | 'success';

interface NotificationItem {
  id: string;
  type: Severity;
  title: string;
  message: string;
  time: string;
  read: boolean;
  link: string;
  linkLabel: string;
  icon: any;
}

interface ApiAlert {
  id: string;
  severity: Severity;
  category: string;
  title: string;
  message: string;
  link: string;
  link_label: string;
  created_at: string;
}

const CATEGORY_ICONS: Record<string, any> = {
  portfolio: PieChart,
  funnel: GitMerge,
  channel: AlertTriangle,
  experiment: Lightbulb,
  scenario: FlaskConical,
  fairness: Scale,
  system: AlertCircle,
};

const READ_KEY = 'lendlens.alerts.read';
const DISMISSED_KEY = 'lendlens.alerts.dismissed';
const REFRESH_MS = 60_000;

function loadIdSet(key: string): Set<string> {
  if (typeof window === 'undefined') return new Set();
  try {
    return new Set(JSON.parse(window.localStorage.getItem(key) || '[]'));
  } catch {
    return new Set();
  }
}

function saveIdSet(key: string, ids: Set<string>) {
  try {
    window.localStorage.setItem(key, JSON.stringify(Array.from(ids)));
  } catch {
    /* storage full or blocked: read state just won't persist */
  }
}

interface NotificationDropdownProps {
  isOpen: boolean;
  onClose: () => void;
  onUnreadCountChange?: (count: number) => void;
}

export default function NotificationDropdown({
  isOpen,
  onClose,
  onUnreadCountChange
}: NotificationDropdownProps) {
  const [alerts, setAlerts] = useState<ApiAlert[]>([]);
  const [readIds, setReadIds] = useState<Set<string>>(new Set());
  const [dismissedIds, setDismissedIds] = useState<Set<string>>(new Set());
  const [thresholds, setThresholds] = useState<Record<string, number> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const containerRef = useRef<HTMLDivElement>(null);

  const refresh = useCallback(async () => {
    try {
      const data = await getAlerts();
      setAlerts(data.alerts || []);
      setThresholds(data.thresholds || null);
      setError(null);
    } catch {
      setError('Could not reach the alerts service.');
    }
  }, []);

  // Load persisted read/dismissed state, then poll for live alerts.
  useEffect(() => {
    setReadIds(loadIdSet(READ_KEY));
    setDismissedIds(loadIdSet(DISMISSED_KEY));
    refresh();
    const timer = setInterval(refresh, REFRESH_MS);
    return () => clearInterval(timer);
  }, [refresh]);

  useEffect(() => {
    if (isOpen) refresh();
  }, [isOpen, refresh]);

  const notifications: NotificationItem[] = alerts
    .filter(a => !dismissedIds.has(a.id))
    .map(a => ({
      id: a.id,
      type: a.severity,
      title: a.title,
      message: a.message,
      time: timeAgo(a.created_at),
      read: readIds.has(a.id),
      link: a.link,
      linkLabel: a.link_label,
      icon: CATEGORY_ICONS[a.category] || Sparkles,
    }));

  const unreadCount = notifications.filter(n => !n.read).length;

  useEffect(() => {
    if (onUnreadCountChange) {
      onUnreadCountChange(unreadCount);
    }
  }, [unreadCount, onUnreadCountChange]);

  // Handle click outside to close
  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        onClose();
      }
    }
    if (isOpen) {
      document.addEventListener('mousedown', handleClickOutside);
    }
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
    };
  }, [isOpen, onClose]);

  const updateRead = (ids: string[]) => {
    setReadIds(prev => {
      const next = new Set(prev);
      ids.forEach(id => next.add(id));
      saveIdSet(READ_KEY, next);
      return next;
    });
  };

  const markAllAsRead = () => updateRead(notifications.map(n => n.id));

  const markAsRead = (id: string) => updateRead([id]);

  const clearAll = () => {
    setDismissedIds(prev => {
      const next = new Set(prev);
      notifications.forEach(n => next.add(n.id));
      saveIdSet(DISMISSED_KEY, next);
      return next;
    });
  };

  if (!isOpen) return null;

  return (
    <div 
      ref={containerRef}
      className="absolute right-0 top-12 w-96 max-w-[90vw] bg-white rounded-2xl shadow-2xl border border-slate-200 z-50 overflow-hidden flex flex-col animate-in fade-in zoom-in-95 duration-150"
    >
      {/* Header */}
      <div className="p-4 border-b border-slate-100 flex items-center justify-between bg-slate-50/70">
        <div className="flex items-center gap-2">
          <Bell className="w-4 h-4 text-indigo-600" />
          <h3 className="font-bold text-sm text-slate-900">Portfolio & Risk Alerts</h3>
          {unreadCount > 0 && (
            <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-indigo-100 text-indigo-700">
              {unreadCount} new
            </span>
          )}
        </div>

        <div className="flex items-center gap-2">
          {unreadCount > 0 && (
            <button
              onClick={markAllAsRead}
              className="text-[11px] text-indigo-600 hover:text-indigo-800 font-medium flex items-center gap-1"
              title="Mark all as read"
            >
              <Check className="w-3.5 h-3.5" />
              <span>Mark all read</span>
            </button>
          )}
          {notifications.length > 0 && (
            <button
              onClick={clearAll}
              className="text-slate-400 hover:text-rose-600 p-1 rounded"
              title="Clear all"
            >
              <Trash2 className="w-3.5 h-3.5" />
            </button>
          )}
        </div>
      </div>

      {/* Notifications List */}
      <div className="max-h-[380px] overflow-y-auto divide-y divide-slate-100">
        {error && (
          <div className="p-3 text-xs text-rose-600 bg-rose-50 border-b border-rose-100">{error}</div>
        )}
        {notifications.length > 0 ? (
          notifications.map((item) => {
            const Icon = item.icon;
            const borderColors = {
              critical: 'border-l-rose-500 bg-rose-50/30',
              warning: 'border-l-amber-500 bg-amber-50/30',
              success: 'border-l-emerald-500 bg-emerald-50/30',
              info: 'border-l-indigo-500 bg-indigo-50/30'
            };

            const iconColors = {
              critical: 'text-rose-600 bg-rose-100',
              warning: 'text-amber-600 bg-amber-100',
              success: 'text-emerald-600 bg-emerald-100',
              info: 'text-indigo-600 bg-indigo-100'
            };

            return (
              <div 
                key={item.id}
                onClick={() => markAsRead(item.id)}
                className={`p-3.5 border-l-4 transition-colors hover:bg-slate-50 cursor-pointer ${
                  !item.read ? borderColors[item.type] : 'border-l-transparent bg-white'
                }`}
              >
                <div className="flex items-start gap-3">
                  <div className={`w-7 h-7 rounded-lg flex items-center justify-center shrink-0 mt-0.5 ${iconColors[item.type]}`}>
                    <Icon className="w-3.5 h-3.5" />
                  </div>

                  <div className="flex-1 min-w-0">
                    <div className="flex items-center justify-between gap-1 mb-1">
                      <span className={`text-xs font-bold truncate ${!item.read ? 'text-slate-900' : 'text-slate-700'}`}>
                        {item.title}
                      </span>
                      <span className="text-[10px] text-slate-400 font-mono shrink-0">
                        {item.time}
                      </span>
                    </div>

                    <p className="text-xs text-slate-600 leading-relaxed mb-2">
                      {item.message}
                    </p>

                    <div className="flex items-center justify-between pt-1">
                      <Link
                        href={item.link}
                        onClick={() => {
                          markAsRead(item.id);
                          onClose();
                        }}
                        className="text-[11px] font-semibold text-indigo-600 hover:text-indigo-800 flex items-center gap-1 group"
                      >
                        <span>{item.linkLabel}</span>
                        <ArrowRight className="w-3 h-3 group-hover:translate-x-0.5 transition-transform" />
                      </Link>

                      {!item.read && (
                        <span className="w-2 h-2 rounded-full bg-indigo-600" />
                      )}
                    </div>
                  </div>
                </div>
              </div>
            );
          })
        ) : (
          <div className="py-12 text-center text-slate-400 text-xs">
            <CheckCircle2 className="w-8 h-8 text-emerald-500 mx-auto mb-2 opacity-60" />
            <p className="font-semibold text-slate-700">All alerts resolved</p>
            <p className="mt-0.5 text-slate-400">Your portfolio is operating within healthy guardrails.</p>
          </div>
        )}
      </div>

      {/* Footer */}
      <div className="p-2.5 border-t border-slate-100 bg-slate-50/50 text-center">
        <span className="text-[10px] text-slate-500 font-mono">
          {thresholds
            ? `Live rules • Default < ${thresholds.default_critical_pct}% • Stage drop-off < ${thresholds.stage_dropoff_warning_pct}% • Channel PAR30 < ${thresholds.channel_par30_critical_pct}%`
            : 'Live rules loading…'}
        </span>
      </div>
    </div>
  );
}
