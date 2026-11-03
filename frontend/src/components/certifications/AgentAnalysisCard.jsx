import { Sparkles, Brain, CheckCircle2 } from 'lucide-react';
import React from 'react';

export default function AgentAnalysisCard({ analysis, isLoading }) {
  return (
    <div
      data-testid='agent-analysis-card'
      className='bg-white dark:bg-slate-800 rounded-none sm:rounded-2xl border-y sm:border border-purple-200 dark:border-purple-900/60 p-4 sm:p-6 shadow-sm relative overflow-hidden'
    >
      <div className='flex items-center gap-2 mb-3'>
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

      {isLoading ? (
        <div className='space-y-3 pt-2 animate-pulse'>
          <div className='h-4 bg-purple-100/60 dark:bg-slate-700 rounded w-3/4'></div>
          <div className='h-4 bg-gray-100 dark:bg-slate-700/60 rounded w-full'></div>
          <div className='h-4 bg-gray-100 dark:bg-slate-700/60 rounded w-5/6'></div>
          <div className='h-4 bg-gray-100 dark:bg-slate-700/60 rounded w-2/3'></div>
        </div>
      ) : analysis ? (
        <div className='prose prose-sm dark:prose-invert max-w-none text-xs sm:text-sm text-gray-700 dark:text-slate-300 space-y-2 whitespace-pre-line leading-relaxed'>
          {analysis}
        </div>
      ) : (
        <p className='text-xs text-gray-500 dark:text-slate-400 italic'>
          Select 2 or more certifications to trigger agentic difference analysis.
        </p>
      )}
    </div>
  );
}
