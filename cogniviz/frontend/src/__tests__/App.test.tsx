import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import LoginPage from '../pages/LoginPage';
import RegisterPage from '../pages/RegisterPage';
import { ChartRenderer } from '../components/charts/ChartRenderer';

describe('Cogniviz UI components', () => {
  it('renders login form with email and password fields', () => {
    render(
      <MemoryRouter>
        <LoginPage />
      </MemoryRouter>,
    );
    expect(screen.getByText('Sign in to Cogniviz')).toBeInTheDocument();
    expect(screen.getByPlaceholderText('analyst@company.com')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Sign In' })).toBeInTheDocument();
  });

  it('renders registration form with workspace provisioning', () => {
    render(
      <MemoryRouter>
        <RegisterPage />
      </MemoryRouter>,
    );
    expect(screen.getByText('Create your Cogniviz account')).toBeInTheDocument();
    expect(
      screen.getByRole('button', { name: 'Create Account & Launch Workspace' }),
    ).toBeInTheDocument();
  });

  it('renders KPI card with formatted value and record count', () => {
    render(
      <ChartRenderer
        chartType="kpi"
        title="Total Revenue"
        data={{
          chart_type: 'kpi',
          empty: false,
          value: 145200,
          formatted_value: '145,200',
          label: 'SUM of revenue',
          row_count: 120,
        }}
      />,
    );
    expect(screen.getByText('145,200')).toBeInTheDocument();
    expect(screen.getByText('SUM of revenue')).toBeInTheDocument();
    expect(screen.getByText('Based on 120 records')).toBeInTheDocument();
  });
});
