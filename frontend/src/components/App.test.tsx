import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { App } from '../App';

describe('SkillVault App routing & auth forms', () => {
  it('renders the landing page with canonical headline and CTAs', () => {
    window.history.pushState({}, '', '/');
    render(<App />);
    expect(screen.getByRole('heading', { name: /Prove what you know\./i })).toBeInTheDocument();
    expect(screen.getAllByRole('link', { name: /Get Started/i }).length).toBeGreaterThan(0);
    expect(screen.getAllByRole('link', { name: /Sign In/i }).length).toBeGreaterThan(0);
    expect(screen.getByText(/AWS Bedrock and Strands Agents/i)).toBeInTheDocument();
  });

  it('redirects unauthenticated users away from protected routes to login', () => {
    window.history.pushState({}, '', '/dashboard');
    render(<App />);
    expect(screen.getByRole('heading', { name: /Sign in to SkillVault/i })).toBeInTheDocument();
  });

  it('validates login form and toggles password visibility', async () => {
    const user = userEvent.setup();
    window.history.pushState({}, '', '/login');
    render(<App />);

    await user.click(screen.getByRole('button', { name: /^Sign in$/i }));
    expect(await screen.findByText(/Email address is required\./i)).toBeInTheDocument();

    const passwordInput = screen.getByLabelText(/^Password$/i);
    expect(passwordInput).toHaveAttribute('type', 'password');
    await user.click(screen.getByRole('button', { name: /Show password/i }));
    expect(passwordInput).toHaveAttribute('type', 'text');
  });

  it('validates registration form password complexity', async () => {
    const user = userEvent.setup();
    window.history.pushState({}, '', '/register');
    render(<App />);

    await user.type(screen.getByLabelText(/Full name/i), 'Jane Engineer');
    await user.type(screen.getByLabelText(/Email address/i), 'jane@skillvault.dev');
    await user.type(screen.getByLabelText(/^Password$/i), 'weak');
    await user.click(screen.getByRole('button', { name: /Create account/i }));

    expect(await screen.findByText(/at least 8 characters/i)).toBeInTheDocument();
  });
});
