import { describe, expect, it, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { EvidencePanel } from '../../components/verification/EvidencePanel';
import { InterviewWorkspace } from '../../components/verification/InterviewWorkspace';
import { PracticalAssessment } from '../../components/verification/PracticalAssessment';

describe('Ankita verification components integration', () => {
  it('renders evidence references safely as text', () => {
    render(
      <EvidencePanel
        evidence={[
          {
            file_path: 'backend/app.py',
            start_line: 10,
            end_line: 25,
            description: 'Configures FastAPI security middleware',
            attribution_status: 'unknown',
            excerpt: 'def create_app(): return FastAPI()',
          },
        ]}
      />,
    );
    expect(screen.getByText('backend/app.py:10–25')).toBeInTheDocument();
    expect(screen.getByText(/Configures FastAPI security middleware/)).toBeInTheDocument();
    expect(screen.getByText('def create_app(): return FastAPI()')).toBeInTheDocument();
  });

  it('submits an interview answer and displays server feedback', async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn().mockResolvedValue({
      feedback: {
        score: 82,
        summary: 'Clear explanation of middleware ordering.',
        criterion_scores: { correctness: 3, depth: 4 },
        criterion_feedback: { correctness: 'Solid reasoning.' },
      },
      nextQuestion: null,
    });

    render(
      <InterviewWorkspace
        question={{
          question_id: 'q-1',
          skill_id: 'fastapi',
          prompt: 'Why is BodySizeLimitMiddleware registered before routes?',
          sequence: 1,
          difficulty: 'intermediate',
          evidence: [],
        }}
        onSubmit={onSubmit}
      />,
    );

    await user.type(
      screen.getByLabelText(/Your technical explanation/i),
      'To reject oversized payloads before JSON parsing consumes memory.',
    );
    await user.click(screen.getByRole('button', { name: /Submit explanation/i }));

    expect(onSubmit).toHaveBeenCalledWith(
      'q-1',
      'To reject oversized payloads before JSON parsing consumes memory.',
    );
    expect(await screen.findByText(/Technical feedback · 82.0 \/ 100/)).toBeInTheDocument();
    expect(screen.getByText(/Interview complete/)).toBeInTheDocument();
  });

  it('submits a practical assessment and renders rubric scores', async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn().mockResolvedValue({
      score: 76,
      summary: 'Meets static rubric criteria.',
      criterion_scores: { validation: 3, clarity: 4 },
      review_required: true,
    });

    render(
      <PracticalAssessment
        assessment={{
          question_id: 'a-1',
          skill_id: 'security',
          prompt: 'Implement strict URL validation for GitHub repositories.',
          sequence: 1,
          difficulty: 'intermediate',
          submission_format: 'code',
          evaluation_method: 'ai_static_review',
          evidence: [],
        }}
        onSubmit={onSubmit}
      />,
    );

    await user.type(screen.getByLabelText(/Your implementation/i), 'function validate(url) {{ return url; }');
    await user.click(screen.getByRole('button', { name: /Submit assessment/i }));

    expect(onSubmit).toHaveBeenCalledTimes(1);
    expect(await screen.findByText(/Technical feedback · 76.0 \/ 100/)).toBeInTheDocument();
    expect(screen.getByText(/pending review/i)).toBeInTheDocument();
  });
});
