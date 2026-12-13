import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import DashboardCard from '../components/DashboardCard';
import ErrorMessage from '../components/ErrorMessage';
import EmptyState from '../components/EmptyState';
import { formatCurrency, formatNumber } from '../utils/formatters';

describe('Frontend Core Components & Formatters', () => {
  it('renders DashboardCard with value and subtitle', () => {
    render(<DashboardCard title="Today's Sold" value="145" subtitle="Total units consumed" />);
    expect(screen.getByText("Today's Sold")).toBeInTheDocument();
    expect(screen.getByText('145')).toBeInTheDocument();
    expect(screen.getByText('Total units consumed')).toBeInTheDocument();
  });

  it('renders ErrorMessage and triggers retry callback', () => {
    const onRetry = vi.fn();
    render(<ErrorMessage message="Network error" onRetry={onRetry} />);
    expect(screen.getByText('Network error')).toBeInTheDocument();
    screen.getByText('Retry').click();
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it('renders EmptyState title and description', () => {
    render(<EmptyState title="No items" description="Add food items first." />);
    expect(screen.getByText('No items')).toBeInTheDocument();
    expect(screen.getByText('Add food items first.')).toBeInTheDocument();
  });

  it('formats currency and numbers cleanly', () => {
    expect(formatCurrency(1250.5, '₹')).toBe('₹1,250.50');
    expect(formatCurrency(null, '₹')).toBe('—');
    expect(formatNumber(120)).toBe('120');
  });
});

