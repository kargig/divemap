import { fireEvent, render, screen } from '@testing-library/react';
import React from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import AgentAnalysisCard from './AgentAnalysisCard';

describe('AgentAnalysisCard', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders analysis content', () => {
    render(<AgentAnalysisCard analysis='Sample analysis text' isLoading={false} />);

    expect(screen.getByText('AI Agent Comparative Analysis')).toBeInTheDocument();
    expect(screen.getByText('Sample analysis text')).toBeInTheDocument();
    expect(
      screen.queryByRole('button', { name: /Force regenerate analysis/i })
    ).not.toBeInTheDocument();
  });

  it('does not render admin regenerate button for regular users', () => {
    const onRegenerateMock = vi.fn();
    render(
      <AgentAnalysisCard
        analysis='Sample analysis text'
        isLoading={false}
        isAdmin={false}
        onRegenerate={onRegenerateMock}
      />
    );

    expect(
      screen.queryByRole('button', { name: /Force regenerate analysis/i })
    ).not.toBeInTheDocument();
  });

  it('renders admin regenerate button when isAdmin is true and handles click', () => {
    const onRegenerateMock = vi.fn();
    render(
      <AgentAnalysisCard
        analysis='Sample analysis text'
        isLoading={false}
        isAdmin={true}
        onRegenerate={onRegenerateMock}
      />
    );

    const regenBtn = screen.getByRole('button', { name: /Force regenerate analysis/i });
    expect(regenBtn).toBeInTheDocument();

    fireEvent.click(regenBtn);
    expect(onRegenerateMock).toHaveBeenCalledTimes(1);
  });
});
