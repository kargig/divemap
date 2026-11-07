import { Brain, CheckCircle2, RefreshCw, Sparkles } from 'lucide-react';
import PropTypes from 'prop-types';
import React from 'react';

import RichText from '../ui/RichText';

export default function AgentAnalysisCard({
  analysis,
  isLoading,
  isAdmin = false,
  onRegenerate,
  isRegenerating = false,
}) {
  return (
    <div
      data-testid='agent-analysis-card'
      className='bg-white dark:bg-slate-800 rounded-none sm:rounded-2xl border-y sm:border border-purple-200 dark:border-purple-900/60 p-4 sm:p-6 shadow-sm relative overflow-hidden'
    >
      <div className='flex items-center justify-between gap-2 mb-3'>
        <div className='flex items-center gap-2'>
          <div className='p-1.5 rounded-lg bg-purple-100 dark:bg-purple-900/50 text-purple-600 dark:text-purple-300'>
            <Sparkles className='w-4 h-4' />
          </div>
          <div>
            <h3 className='text-sm sm:text-base font-bold text-gray-900 dark:text-slate-100'>
              AI Agent Comparative Analysis
            </h3>
            <p className='text-[11px] text-gray-500 dark:text-slate-400'>
              Synthesized evaluation of narcosis management, decompression strategy, and agency
              philosophy.
            </p>
          </div>
        </div>

        {/* Admin-only force regenerate button */}
        {isAdmin && onRegenerate && (
          <button
            type='button'
            onClick={onRegenerate}
            disabled={isRegenerating || isLoading}
            className='inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-semibold bg-purple-50 hover:bg-purple-100 dark:bg-purple-950/40 dark:hover:bg-purple-900/60 text-purple-700 dark:text-purple-300 border border-purple-200 dark:border-purple-800 transition-colors disabled:opacity-50 shrink-0'
            title='Force AI to regenerate this analysis (Admin only)'
            aria-label='Force regenerate analysis'
          >
            <RefreshCw className={`w-3.5 h-3.5 ${isRegenerating ? 'animate-spin' : ''}`} />
            <span>Regenerate (Admin)</span>
          </button>
        )}
      </div>

      {isLoading ? (
        <div className='space-y-3 pt-2 animate-pulse'>
          <div className='h-4 bg-purple-100/60 dark:bg-slate-700 rounded w-3/4'></div>
          <div className='h-4 bg-gray-100 dark:bg-slate-700/60 rounded w-full'></div>
          <div className='h-4 bg-gray-100 dark:bg-slate-700/60 rounded w-5/6'></div>
          <div className='h-4 bg-gray-100 dark:bg-slate-700/60 rounded w-2/3'></div>
        </div>
      ) : analysis ? (
        <RichText
          content={analysis}
          className='text-xs sm:text-sm text-gray-700 dark:text-slate-300'
        />
      ) : (
        <p className='text-xs text-gray-500 dark:text-slate-400 italic'>
          Select 2 or more certifications to trigger agentic difference analysis.
        </p>
      )}
    </div>
  );
}

AgentAnalysisCard.propTypes = {
  analysis: PropTypes.string,
  isLoading: PropTypes.bool,
  isAdmin: PropTypes.bool,
  onRegenerate: PropTypes.func,
  isRegenerating: PropTypes.bool,
};
