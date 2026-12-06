import React from 'react';

interface StatusBadgeProps {
  label: string;
  tone?: 'neutral' | 'amber' | 'green' | 'red';
}

const TONE_CLASSES: Record<NonNullable<StatusBadgeProps['tone']>, string> = {
  neutral: 'bg-graphite-800 text-graphite-300 border-graphite-700',
  amber: 'bg-amber-500/10 text-amber-400 border-amber-500/30',
  green: 'bg-emerald-muted/20 text-emerald-soft border-emerald-muted/40',
  red: 'bg-crimson-muted/20 text-crimson-soft border-crimson-muted/40',
};

export const StatusBadge: React.FC<StatusBadgeProps> = ({ label, tone = 'neutral' }) => {
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 text-[11px] font-mono uppercase tracking-wider border rounded ${TONE_CLASSES[tone]}`}
    >
      {label}
    </span>
  );
};
