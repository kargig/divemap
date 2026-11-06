import { Award, Sparkles } from 'lucide-react';
import React from 'react';

import { useAuth } from '../contexts/AuthContext';

import Button from './ui/Button';

const DiveSiteCertificationBanner = ({ diveSite }) => {
  const { user } = useAuth();

  if (!user || !diveSite || diveSite.deleted_at) {
    return null;
  }

  const handleCheckEligibility = () => {
    window.dispatchEvent(
      new window.CustomEvent('divemap:open-ai-chat', {
        detail: {
          prompt: `Can I dive at ${diveSite.name} with my current certifications? What is the minimum certification required?`,
        },
      })
    );
  };

  return (
    <div
      data-testid='dive-site-cert-banner'
      className='rounded-xl border border-blue-200/90 dark:border-slate-700 bg-gradient-to-r from-blue-50/90 via-sky-50/70 to-indigo-50/60 dark:from-slate-800/90 dark:via-slate-800/80 dark:to-indigo-950/40 p-3.5 sm:p-4 shadow-sm'
    >
      <div className='flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 sm:gap-4'>
        <div className='flex items-start gap-3 min-w-0'>
          <div className='p-2 rounded-lg bg-blue-600/10 dark:bg-blue-400/10 text-blue-600 dark:text-sky-400 shrink-0 mt-0.5 sm:mt-0'>
            <Award className='w-5 h-5' aria-hidden='true' />
          </div>
          <div className='min-w-0'>
            <h3 className='text-xs sm:text-sm font-bold text-gray-900 dark:text-slate-100 flex items-center gap-1.5'>
              Check Your Certification Eligibility
              <span className='inline-flex items-center px-1.5 py-0.5 rounded text-[10px] font-semibold bg-blue-100 dark:bg-blue-900/60 text-blue-700 dark:text-blue-300'>
                AI Assistant
              </span>
            </h3>
            <p className='text-xs text-gray-600 dark:text-slate-300 mt-0.5 leading-relaxed'>
              Wondering if your profile certifications qualify you for{' '}
              <span className='font-semibold text-gray-900 dark:text-slate-100'>
                {diveSite.name}
              </span>{' '}
              or what course you should take next?
            </p>
          </div>
        </div>

        <div className='w-full sm:w-auto shrink-0'>
          <Button
            type='button'
            variant='primary'
            size='sm'
            onClick={handleCheckEligibility}
            icon={<Sparkles className='w-4 h-4 text-blue-200 animate-pulse' />}
            className='w-full sm:w-auto justify-center font-bold text-xs shadow-sm py-2 px-3.5 whitespace-nowrap'
          >
            Check Eligibility
          </Button>
        </div>
      </div>
    </div>
  );
};

export default DiveSiteCertificationBanner;
