'use client';

import React from 'react';
import { clsx } from 'clsx';

interface BadgeProps {
  status?: string;
  variant?: 'default' | 'success' | 'warning' | 'danger' | 'info';
  children?: React.ReactNode;
  className?: string;
}

const statusVariants: Record<string, 'default' | 'success' | 'warning' | 'danger' | 'info'> = {
  pending: 'warning',
  uploading: 'info',
  processing: 'info',
  transcribing: 'info',
  analyzing: 'info',
  completed: 'success',
  failed: 'danger',
  active: 'success',
  inactive: 'default',
  error: 'danger',
};

export function Badge({ status, variant, children, className }: BadgeProps) {
  const resolvedVariant = variant || (status ? statusVariants[status] : 'default') || 'default';

  const variants = {
    default: 'bg-slate-100 text-slate-700',
    success: 'bg-green-100 text-green-700',
    warning: 'bg-yellow-100 text-yellow-700',
    danger: 'bg-red-100 text-red-700',
    info: 'bg-blue-100 text-blue-700',
  };

  const displayText = children || status?.replace(/_/g, ' ');

  return (
    <span
      className={clsx(
        'inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium capitalize',
        variants[resolvedVariant],
        className
      )}
    >
      {displayText}
    </span>
  );
}
