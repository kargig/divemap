import { ArrowLeft, Plus, RefreshCw, Scale, Sparkles } from 'lucide-react';
import React, { useMemo } from 'react';
import { Helmet } from 'react-helmet-async';
import { useQuery } from 'react-query';
import { Link, useSearchParams } from 'react-router-dom';

import api from '../api';
import AgentAnalysisCard from '../components/certifications/AgentAnalysisCard';
import ComparisonMatrixTable from '../components/certifications/ComparisonMatrixTable';

const PRESET_COMPARISONS = [
  {
    label: 'Tec 50 vs. SSI XR vs. GUE Tech 1',
    slugs: 'tec-50,extended-range,technical-diver-1',
    description: 'Extended range decompression diving across the 3 technical pillars.',
  },
  {
    label: 'Open Water: PADI vs. BSAC vs. GUE',
    slugs: 'open-water-diver-owd,ocean-diver,recreational-1',
    description: 'Autonomous recreational entry standards compared.',
  },
  {
    label: 'Advanced & Limited Deco: Tec 40 vs. XR Nitrox vs. Deco 40',
    slugs: 'tec-40,xr-nitrox,deco-40',
    description: 'Entry-level technical staged decompression with nitrox.',
  },
];

export default function CertificationComparePage() {
  const [searchParams, setSearchParams] = useSearchParams();

  const certsQuery =
    searchParams.get('certs') ||
    searchParams.get('ids') ||
    'tec-50,extended-range,technical-diver-1';

  // 1. Phase 1 (<50ms): Instant Spec Matrix
  const {
    data: specMatrix,
    isLoading: isMatrixLoading,
    error: matrixError,
  } = useQuery({
    queryKey: ['certifications-compare-matrix', certsQuery],
    queryFn: async () => {
      const paramKey = searchParams.has('ids') ? 'ids' : 'certs';
      const response = await api.get(
        `/api/v1/certifications/compare?${paramKey}=${encodeURIComponent(certsQuery)}`
      );
      return response.data;
    },
    enabled: !!certsQuery,
    staleTime: 5 * 60 * 1000,
  });

  // 2. Phase 2 (Async): AI Qualitative Analysis
  const { data: analysisData, isLoading: isAnalysisLoading } = useQuery({
    queryKey: ['certifications-compare-analysis', certsQuery],
    queryFn: async () => {
      const paramKey = searchParams.has('ids') ? 'ids' : 'certs';
      const response = await api.get(
        `/api/v1/certifications/compare/analysis?${paramKey}=${encodeURIComponent(certsQuery)}`
      );
      return response.data;
    },
    enabled: !!certsQuery,
    staleTime: 30 * 60 * 1000,
  });

  // Remove a course from comparison
  const handleRemoveCert = (id, slug) => {
    const currentList = certsQuery.split(',').map(s => s.trim());
    const updatedList = currentList.filter(s => s !== String(id) && s !== slug);
    if (updatedList.length >= 2) {
      setSearchParams({ certs: updatedList.join(',') });
    }
  };

  const handleSelectPreset = presetSlugs => {
    setSearchParams({ certs: presetSlugs });
  };

  return (
    <div
      data-testid='certification-compare-page'
      className='max-w-[95vw] xl:max-w-[1600px] mx-auto px-0 sm:px-4 lg:px-6 xl:px-8 py-4 sm:py-6 space-y-6'
    >
      <Helmet>
        <title>Compare Scuba Diving Certifications | Divemap</title>
        <meta
          name='description'
          content='Side-by-side technical comparison of diving certifications across PADI, SSI, GUE, TDI, CMAS, BSAC, and more.'
        />
        <link rel='canonical' href='/resources/certifications/compare' />
      </Helmet>

      {/* Breadcrumb Navigation */}
      <nav className='flex items-center space-x-2 text-xs sm:text-sm text-gray-500 dark:text-slate-400 px-3 sm:px-0'>
        <Link
          to='/resources/diving-organizations'
          className='hover:text-blue-600 dark:hover:text-sky-400'
        >
          Diving Organizations
        </Link>
        <span>&gt;</span>
        <span className='text-gray-900 dark:text-slate-200 font-medium'>
          Cross-Agency Comparison
        </span>
      </nav>

      {/* Header Block */}
      <div className='bg-white dark:bg-slate-800 rounded-none sm:rounded-2xl border-y sm:border border-gray-200 dark:border-slate-700 p-4 sm:p-6 shadow-sm'>
        <div className='flex items-center gap-3'>
          <div className='p-2.5 rounded-xl bg-blue-100 dark:bg-blue-900/50 text-blue-600 dark:text-sky-400'>
            <Scale className='w-6 h-6' />
          </div>
          <div>
            <h1 className='text-xl sm:text-2xl font-bold text-gray-900 dark:text-slate-100'>
              Cross-Agency Certification Comparison
            </h1>
            <p className='text-xs sm:text-sm text-gray-500 dark:text-slate-400 mt-0.5'>
              Direct spec comparison of depth limits, decompression allowances, breathing gases, and
              equipment mandates.
            </p>
          </div>
        </div>

        {/* Preset Comparison Buttons */}
        <div className='mt-4 pt-4 border-t border-gray-100 dark:border-slate-700'>
          <span className='text-xs font-semibold text-gray-500 dark:text-slate-400 block mb-2'>
            Popular Comparisons:
          </span>
          <div className='flex flex-wrap gap-2'>
            {PRESET_COMPARISONS.map(preset => (
              <button
                key={preset.slugs}
                onClick={() => handleSelectPreset(preset.slugs)}
                className={`px-3 py-1.5 rounded-xl text-xs font-medium border transition-colors ${
                  certsQuery === preset.slugs
                    ? 'bg-blue-50 dark:bg-blue-900/40 border-blue-300 dark:border-blue-700 text-blue-700 dark:text-sky-300'
                    : 'bg-gray-50 dark:bg-slate-750 border-gray-200 dark:border-slate-700 text-gray-700 dark:text-slate-300 hover:bg-gray-100 dark:hover:bg-slate-700'
                }`}
              >
                {preset.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Phase 1: Technical Spec Matrix Table */}
      {isMatrixLoading ? (
        <div className='p-8 rounded-2xl bg-white dark:bg-slate-800 border border-gray-200 dark:border-slate-700 animate-pulse'>
          <div className='h-6 w-48 bg-gray-200 dark:bg-slate-700 rounded mb-4'></div>
          <div className='h-64 bg-gray-100 dark:bg-slate-750 rounded-xl'></div>
        </div>
      ) : matrixError ? (
        <div className='p-6 rounded-2xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-rose-800 dark:text-rose-200 text-sm'>
          Failed to load certification comparison. Please check the certification identifiers.
        </div>
      ) : (
        <ComparisonMatrixTable specMatrix={specMatrix} onRemoveCert={handleRemoveCert} />
      )}

      {/* Phase 2: AI Agent Qualitative Analysis */}
      <AgentAnalysisCard analysis={analysisData?.analysis} isLoading={isAnalysisLoading} />
    </div>
  );
}
