import { Gauge, Activity, Wind, Wrench, Clock, Waves, GraduationCap } from 'lucide-react';
import React from 'react';

export default function CertificationTacticalHud({ cert }) {
  if (!cert) return null;

  return (
    <div data-testid='tactical-hud' className='grid grid-cols-2 md:grid-cols-4 gap-3 sm:gap-4'>
      {/* 1. Depth Envelope */}
      <div className='p-3.5 sm:p-4 rounded-xl sm:rounded-2xl bg-white dark:bg-slate-800 border border-gray-200 dark:border-slate-700 shadow-sm flex flex-col justify-between'>
        <div className='flex items-center justify-between text-gray-500 dark:text-slate-400'>
          <span className='text-[10px] sm:text-xs font-bold uppercase tracking-wider'>
            Max Depth
          </span>
          <Gauge className='w-4 h-4 text-blue-600 dark:text-sky-400' />
        </div>
        <div className='mt-2'>
          <div className='text-lg sm:text-2xl font-black text-blue-600 dark:text-sky-400'>
            {cert.max_depth ||
              (cert.max_depth_meters ? `${cert.max_depth_meters}m` : 'Unspecified')}
          </div>
          {cert.depth_conditions && (
            <p className='text-[10px] text-gray-500 dark:text-slate-400 mt-0.5 line-clamp-1'>
              {cert.depth_conditions}
            </p>
          )}
        </div>
      </div>

      {/* 2. Decompression Limits */}
      <div className='p-3.5 sm:p-4 rounded-xl sm:rounded-2xl bg-white dark:bg-slate-800 border border-gray-200 dark:border-slate-700 shadow-sm flex flex-col justify-between'>
        <div className='flex items-center justify-between text-gray-500 dark:text-slate-400'>
          <span className='text-[10px] sm:text-xs font-bold uppercase tracking-wider'>
            Decompression
          </span>
          <Activity className='w-4 h-4 text-emerald-600 dark:text-emerald-400' />
        </div>
        <div className='mt-2'>
          <div className='text-sm sm:text-base font-bold text-gray-900 dark:text-slate-100 line-clamp-1'>
            {cert.deco_time_limit ||
              (cert.deco_regime
                ? cert.deco_regime.replace('_', ' ').toUpperCase()
                : 'No Decompression')}
          </div>
          <p className='text-[10px] text-gray-500 dark:text-slate-400 mt-0.5'>
            {cert.max_deco_time_minutes
              ? `Capped: ${cert.max_deco_time_minutes} min ceiling`
              : 'NDL / Staged deco'}
          </p>
        </div>
      </div>

      {/* 3. Breathing Gas Envelope */}
      <div className='p-3.5 sm:p-4 rounded-xl sm:rounded-2xl bg-white dark:bg-slate-800 border border-gray-200 dark:border-slate-700 shadow-sm flex flex-col justify-between'>
        <div className='flex items-center justify-between text-gray-500 dark:text-slate-400'>
          <span className='text-[10px] sm:text-xs font-bold uppercase tracking-wider'>
            Breathing Gases
          </span>
          <Wind className='w-4 h-4 text-amber-600 dark:text-amber-400' />
        </div>
        <div className='mt-2'>
          <div className='text-sm sm:text-base font-bold text-gray-900 dark:text-slate-100 line-clamp-1'>
            {cert.gases ||
              (cert.bottom_gas_type ? cert.bottom_gas_type.replace('_', ' ').toUpperCase() : 'Air')}
          </div>
          <p className='text-[10px] text-gray-500 dark:text-slate-400 mt-0.5'>
            Max O2: {cert.max_oxygen_percent || 21}%{' '}
            {cert.min_oxygen_percent < 21 ? `(Min ${cert.min_oxygen_percent}% O2)` : ''}
          </p>
        </div>
      </div>

      {/* 4. Equipment Rig & Apparatus */}
      <div className='p-3.5 sm:p-4 rounded-xl sm:rounded-2xl bg-white dark:bg-slate-800 border border-gray-200 dark:border-slate-700 shadow-sm flex flex-col justify-between'>
        <div className='flex items-center justify-between text-gray-500 dark:text-slate-400'>
          <span className='text-[10px] sm:text-xs font-bold uppercase tracking-wider'>
            Apparatus & Rig
          </span>
          <Wrench className='w-4 h-4 text-purple-600 dark:text-purple-400' />
        </div>
        <div className='mt-2'>
          <div className='text-sm sm:text-base font-bold text-gray-900 dark:text-slate-100 line-clamp-1'>
            {cert.apparatus_type === 'closed_circuit_rebreather'
              ? 'CCR Rebreather'
              : cert.mandatory_rig || cert.tanks || 'Single / Twinset'}
          </div>
          <p className='text-[10px] text-gray-500 dark:text-slate-400 mt-0.5'>
            {cert.max_deco_stages > 0
              ? `${cert.max_deco_stages} Deco Stage(s)`
              : 'No stages required'}
          </p>
        </div>
      </div>

      {/* 5. Course Training Requirements & Syllabus Commitment */}
      {(cert.course_duration || cert.min_training_dives > 0 || cert.classroom_hours) && (
        <div className='col-span-2 md:col-span-4 p-3.5 sm:p-4 rounded-xl sm:rounded-2xl bg-gray-50/80 dark:bg-slate-750/70 border border-gray-200 dark:border-slate-700 flex flex-wrap items-center justify-between gap-3 text-xs shadow-xs'>
          <div className='flex items-center gap-6 flex-wrap'>
            {cert.course_duration && (
              <div className='flex items-center gap-2'>
                <Clock className='w-4 h-4 text-blue-600 dark:text-sky-400' />
                <div>
                  <span className='text-[10px] uppercase font-bold text-gray-400 dark:text-slate-400 block leading-tight'>
                    Course Duration
                  </span>
                  <span className='font-bold text-gray-900 dark:text-slate-100'>
                    {cert.course_duration}
                  </span>
                </div>
              </div>
            )}
            {cert.min_training_dives > 0 && (
              <div className='flex items-center gap-2'>
                <Waves className='w-4 h-4 text-emerald-600 dark:text-emerald-400' />
                <div>
                  <span className='text-[10px] uppercase font-bold text-gray-400 dark:text-slate-400 block leading-tight'>
                    Required In-Water Dives
                  </span>
                  <span className='font-bold text-gray-900 dark:text-slate-100'>
                    {cert.min_training_dives} training dives
                  </span>
                </div>
              </div>
            )}
            {cert.classroom_hours && (
              <div className='flex items-center gap-2'>
                <GraduationCap className='w-4 h-4 text-amber-600 dark:text-amber-400' />
                <div>
                  <span className='text-[10px] uppercase font-bold text-gray-400 dark:text-slate-400 block leading-tight'>
                    Classroom & Theory
                  </span>
                  <span className='font-bold text-gray-900 dark:text-slate-100'>
                    {cert.classroom_hours} hours instruction
                  </span>
                </div>
              </div>
            )}
          </div>
          <div className='text-[11px] font-semibold text-blue-600 dark:text-sky-400'>
            Standard Training Syllabus
          </div>
        </div>
      )}
    </div>
  );
}
