import { Check, Info, X } from 'lucide-react';
import React from 'react';
import { Link } from 'react-router-dom';

export default function ComparisonMatrixTable({ specMatrix, onRemoveCert }) {
  if (!specMatrix || !specMatrix.headers || specMatrix.headers.length === 0) {
    return null;
  }

  const { headers, rows } = specMatrix;

  return (
    <div
      data-testid='comparison-matrix-table'
      className='bg-white dark:bg-slate-800 rounded-none sm:rounded-2xl border-y sm:border border-gray-200 dark:border-slate-700 shadow-sm overflow-hidden'
    >
      <div className='p-4 sm:p-5 border-b border-gray-100 dark:border-slate-700'>
        <h2 className='text-base sm:text-lg font-bold text-gray-900 dark:text-slate-100'>
          Technical Specification Matrix
        </h2>
        <p className='text-xs text-gray-500 dark:text-slate-400 mt-0.5'>
          Side-by-side operational comparison. Highlighted rows indicate operational differences.
        </p>
      </div>

      <div className='overflow-x-auto'>
        <table className='w-full text-left border-collapse text-xs sm:text-sm min-w-[600px]'>
          <thead>
            <tr className='bg-gray-50 dark:bg-slate-750 border-b border-gray-200 dark:border-slate-700'>
              <th className='p-3 sm:p-4 text-xs font-bold uppercase text-gray-500 dark:text-slate-400 w-1/4'>
                Attribute
              </th>
              {headers.map(h => (
                <th key={h.id} className='p-3 sm:p-4 align-top'>
                  <div className='flex items-start justify-between gap-2'>
                    <div>
                      <span className='inline-block px-2 py-0.5 rounded text-[10px] font-bold uppercase bg-blue-100 dark:bg-blue-900/60 text-blue-700 dark:text-blue-300 mb-1'>
                        {h.organization_acronym || 'Agency'}
                      </span>
                      <Link
                        to={`/resources/diving-organizations/${h.organization_acronym?.toLowerCase() || 'padi'}/certifications/${h.slug || h.id}`}
                        className='text-sm sm:text-base font-bold text-gray-900 dark:text-slate-100 hover:text-blue-600 dark:hover:text-sky-400 block'
                      >
                        {h.name}
                      </Link>
                      <span className='text-[11px] text-gray-500 dark:text-slate-400 block mt-0.5'>
                        {h.category}
                      </span>
                    </div>

                    {headers.length > 2 && onRemoveCert && (
                      <button
                        onClick={() => onRemoveCert(h.id, h.slug)}
                        title='Remove course'
                        className='text-gray-400 hover:text-rose-500 transition-colors p-1'
                      >
                        <X className='w-4 h-4' />
                      </button>
                    )}
                  </div>
                </th>
              ))}
            </tr>
          </thead>
          <tbody className='divide-y divide-gray-100 dark:divide-slate-700'>
            {rows.map(row => (
              <tr
                key={row.key}
                className={
                  row.highlight_diff
                    ? 'bg-amber-50/40 dark:bg-amber-950/20'
                    : 'hover:bg-gray-50/50 dark:hover:bg-slate-750/50'
                }
              >
                <td className='p-3 sm:p-4 font-semibold text-gray-700 dark:text-slate-300 text-xs sm:text-sm flex items-center gap-1.5'>
                  <span>{row.label}</span>
                  {row.highlight_diff && (
                    <span
                      className='w-1.5 h-1.5 rounded-full bg-amber-500 shrink-0'
                      title='Values differ'
                    ></span>
                  )}
                </td>
                {row.values.map((val, idx) => (
                  <td
                    key={idx}
                    className={`p-3 sm:p-4 text-xs sm:text-sm text-gray-900 dark:text-slate-100 ${
                      row.highlight_diff ? 'font-medium' : ''
                    }`}
                  >
                    {val}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
