import { Tooltip } from 'antd';
import {
  Notebook,
  Activity,
  Users,
  User,
  Map,
  MapPin,
  Star,
  MessageSquare,
  Award,
  HelpCircle,
  Compass,
} from 'lucide-react';
import PropTypes from 'prop-types';
import React from 'react';
import { Link } from 'react-router-dom';

const ProfileStatsDashboard = ({ user, userStats, certifications = [] }) => {
  const totalDives =
    (user?.number_of_dives || 0) +
    (userStats?.dives_created || 0) +
    (userStats?.buddy_dives_count || 0);

  const activeCertsCount = certifications?.filter(c => c.is_active)?.length || 0;

  return (
    <div className='space-y-6'>
      {/* Top High-Level KPI Summary Banner */}
      <div className='grid grid-cols-2 sm:grid-cols-4 gap-2.5 sm:gap-4'>
        <div className='bg-white dark:bg-slate-800 p-3 sm:p-5 rounded-xl border border-gray-100 dark:border-slate-700 shadow-sm'>
          <div className='flex items-center justify-between mb-1.5'>
            <div className='w-8 h-8 sm:w-11 sm:h-11 rounded-lg sm:rounded-xl bg-blue-50 dark:bg-blue-950/60 text-blue-600 dark:text-sky-300 flex items-center justify-center shrink-0'>
              <Notebook className='w-4 h-4 sm:w-5 sm:h-5' />
            </div>
            <div className='text-lg sm:text-2xl font-extrabold text-gray-900 dark:text-slate-100 leading-tight'>
              {totalDives}
            </div>
          </div>
          <div className='text-[10px] sm:text-xs font-semibold text-gray-500 dark:text-slate-400 uppercase tracking-tight'>
            Total Dives
          </div>
        </div>

        <div className='bg-white dark:bg-slate-800 p-3 sm:p-5 rounded-xl border border-gray-100 dark:border-slate-700 shadow-sm'>
          <div className='flex items-center justify-between mb-1.5'>
            <div className='w-8 h-8 sm:w-11 sm:h-11 rounded-lg sm:rounded-xl bg-teal-50 dark:bg-teal-950/60 text-teal-600 dark:text-teal-300 flex items-center justify-center shrink-0'>
              <Map className='w-4 h-4 sm:w-5 sm:h-5' />
            </div>
            <div className='text-lg sm:text-2xl font-extrabold text-gray-900 dark:text-slate-100 leading-tight'>
              {userStats?.unique_dive_sites_logged || 0}
            </div>
          </div>
          <div className='text-[10px] sm:text-xs font-semibold text-gray-500 dark:text-slate-400 uppercase tracking-tight'>
            Sites Visited
          </div>
        </div>

        <div className='bg-white dark:bg-slate-800 p-3 sm:p-5 rounded-xl border border-gray-100 dark:border-slate-700 shadow-sm'>
          <div className='flex items-center justify-between mb-1.5'>
            <div className='w-8 h-8 sm:w-11 sm:h-11 rounded-lg sm:rounded-xl bg-amber-50 dark:bg-amber-950/60 text-amber-600 dark:text-amber-300 flex items-center justify-center shrink-0'>
              <Award className='w-4 h-4 sm:w-5 sm:h-5' />
            </div>
            <div className='text-lg sm:text-2xl font-extrabold text-gray-900 dark:text-slate-100 leading-tight'>
              {activeCertsCount}
            </div>
          </div>
          <div className='text-[10px] sm:text-xs font-semibold text-gray-500 dark:text-slate-400 uppercase tracking-tight'>
            Certifications
          </div>
        </div>

        <div className='bg-white dark:bg-slate-800 p-3 sm:p-5 rounded-xl border border-gray-100 dark:border-slate-700 shadow-sm'>
          <div className='flex items-center justify-between mb-1.5'>
            <div className='w-8 h-8 sm:w-11 sm:h-11 rounded-lg sm:rounded-xl bg-indigo-50 dark:bg-indigo-950/60 text-indigo-600 dark:text-indigo-300 flex items-center justify-center shrink-0'>
              <MapPin className='w-4 h-4 sm:w-5 sm:h-5' />
            </div>
            <div className='text-lg sm:text-2xl font-extrabold text-gray-900 dark:text-slate-100 leading-tight'>
              {userStats?.dive_sites_created || 0}
            </div>
          </div>
          <div className='text-[10px] sm:text-xs font-semibold text-gray-500 dark:text-slate-400 uppercase tracking-tight'>
            Sites Created
          </div>
        </div>
      </div>

      {/* 2-Column Detailed Breakdown Grid */}
      <div className='grid grid-cols-1 md:grid-cols-2 gap-4 sm:gap-6'>
        {/* Card 1: Logbook Breakdown */}
        <div className='bg-white dark:bg-slate-800 p-4 sm:p-6 rounded-xl border border-gray-100 dark:border-slate-700 shadow-sm'>
          <div className='flex items-center justify-between pb-3 mb-4 border-b border-gray-100 dark:border-slate-700'>
            <h3 className='text-sm sm:text-base font-bold text-gray-900 dark:text-slate-100 uppercase tracking-tight flex items-center gap-2'>
              <Notebook className='w-4 h-4 text-blue-600 dark:text-sky-400' />
              Logbook Breakdown
            </h3>
            <span className='text-xs font-bold text-blue-600 dark:text-sky-300 bg-blue-50 dark:bg-blue-950/60 px-2 py-0.5 rounded'>
              {totalDives} Dives
            </span>
          </div>

          <div className='space-y-3.5'>
            <div className='flex justify-between items-center text-sm'>
              <div className='flex items-center gap-2 min-w-0 flex-1 mr-2'>
                <Activity size={16} className='text-gray-400 dark:text-slate-500 shrink-0' />
                <span className='text-gray-600 dark:text-slate-400 truncate'>
                  Logged on Divemap
                </span>
              </div>
              <div className='shrink-0'>
                <Link
                  to='/dives?my_dives=true'
                  className='font-bold text-blue-600 dark:text-sky-400 hover:text-blue-800 dark:hover:text-sky-300 underline decoration-blue-200 dark:decoration-blue-800 underline-offset-4'
                >
                  {userStats?.dives_created || 0}
                </Link>
              </div>
            </div>

            <div className='flex justify-between items-center text-sm'>
              <div className='flex items-center gap-2 min-w-0 flex-1 mr-2'>
                <Users size={16} className='text-gray-400 dark:text-slate-500 shrink-0' />
                <span className='text-gray-600 dark:text-slate-400 truncate'>
                  Buddy / Participated
                </span>
              </div>
              <span className='font-bold text-gray-900 dark:text-slate-100 shrink-0'>
                {userStats?.buddy_dives_count || 0}
              </span>
            </div>

            <div className='flex justify-between items-center text-sm'>
              <div className='flex items-center gap-1.5 min-w-0 flex-1 mr-2'>
                <User size={16} className='text-gray-400 dark:text-slate-500 shrink-0' />
                <span className='text-gray-600 dark:text-slate-400 truncate'>Prior Dives</span>
                <Tooltip title='Dives completed prior to Divemap, configured in your profile settings.'>
                  <span className='inline-flex items-center text-gray-400 hover:text-gray-600 dark:hover:text-slate-300 cursor-help'>
                    <HelpCircle size={14} className='shrink-0' />
                  </span>
                </Tooltip>
              </div>
              <span className='font-bold text-gray-900 dark:text-slate-100 shrink-0'>
                {user?.number_of_dives || 0}
              </span>
            </div>

            <div className='flex justify-between items-center text-sm pt-1 border-t border-gray-100 dark:border-slate-700/60'>
              <div className='flex items-center gap-2 min-w-0 flex-1 mr-2'>
                <Compass size={16} className='text-gray-400 dark:text-slate-500 shrink-0' />
                <span className='text-gray-600 dark:text-slate-400 truncate'>
                  Unique Dive Sites
                </span>
              </div>
              <span className='font-bold text-gray-900 dark:text-slate-100 shrink-0'>
                {userStats?.unique_dive_sites_logged || 0}
              </span>
            </div>
          </div>
        </div>

        {/* Card 2: Community Contributions */}
        <div className='bg-white dark:bg-slate-800 p-4 sm:p-6 rounded-xl border border-gray-100 dark:border-slate-700 shadow-sm'>
          <div className='flex items-center justify-between pb-3 mb-4 border-b border-gray-100 dark:border-slate-700'>
            <h3 className='text-sm sm:text-base font-bold text-gray-900 dark:text-slate-100 uppercase tracking-tight flex items-center gap-2'>
              <MapPin className='w-4 h-4 text-indigo-600 dark:text-indigo-400' />
              Community Impact
            </h3>
            <span className='text-xs font-bold text-indigo-600 dark:text-indigo-300 bg-indigo-50 dark:bg-indigo-950/60 px-2 py-0.5 rounded'>
              Activity
            </span>
          </div>

          <div className='space-y-3.5'>
            <div className='flex justify-between items-center text-sm'>
              <div className='flex items-center gap-2 min-w-0 flex-1 mr-2'>
                <MapPin size={16} className='text-gray-400 dark:text-slate-500 shrink-0' />
                <span className='text-gray-600 dark:text-slate-400 truncate'>
                  Dive Sites Created
                </span>
              </div>
              <div className='shrink-0'>
                <Link
                  to='/dive-sites?my_dive_sites=true'
                  className='font-bold text-blue-600 dark:text-sky-400 hover:text-blue-800 dark:hover:text-sky-300 underline decoration-blue-200 dark:decoration-blue-800 underline-offset-4'
                >
                  {userStats?.dive_sites_created || 0}
                </Link>
              </div>
            </div>

            <div className='flex justify-between items-center text-sm'>
              <div className='flex items-center gap-2 min-w-0 flex-1 mr-2'>
                <Star size={16} className='text-gray-400 dark:text-slate-500 shrink-0' />
                <span className='text-gray-600 dark:text-slate-400 truncate'>Dive Sites Rated</span>
              </div>
              <div className='shrink-0'>
                <Link
                  to='/profile/ratings'
                  className='font-bold text-blue-600 dark:text-sky-400 hover:text-blue-800 dark:hover:text-sky-300 underline decoration-blue-200 dark:decoration-blue-800 underline-offset-4'
                >
                  {userStats?.dive_sites_rated || 0}
                </Link>
              </div>
            </div>

            <div className='flex justify-between items-center text-sm'>
              <div className='flex items-center gap-2 min-w-0 flex-1 mr-2'>
                <MessageSquare size={16} className='text-gray-400 dark:text-slate-500 shrink-0' />
                <span className='text-gray-600 dark:text-slate-400 truncate'>Comments Posted</span>
              </div>
              <div className='shrink-0'>
                <Link
                  to='/profile/comments'
                  className='font-bold text-blue-600 dark:text-sky-400 hover:text-blue-800 dark:hover:text-sky-300 underline decoration-blue-200 dark:decoration-blue-800 underline-offset-4'
                >
                  {userStats?.comments_posted || 0}
                </Link>
              </div>
            </div>

            <div className='flex justify-between items-center text-sm pt-1 border-t border-gray-100 dark:border-slate-700/60'>
              <div className='flex items-center gap-2 min-w-0 flex-1 mr-2'>
                <Award size={16} className='text-gray-400 dark:text-slate-500 shrink-0' />
                <span className='text-gray-600 dark:text-slate-400 truncate'>
                  Active Certifications
                </span>
              </div>
              <span className='font-bold text-gray-900 dark:text-slate-100 shrink-0'>
                {activeCertsCount}
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

ProfileStatsDashboard.propTypes = {
  user: PropTypes.shape({
    username: PropTypes.string,
    number_of_dives: PropTypes.number,
  }),
  userStats: PropTypes.shape({
    dives_created: PropTypes.number,
    buddy_dives_count: PropTypes.number,
    unique_dive_sites_logged: PropTypes.number,
    dive_sites_created: PropTypes.number,
    dive_sites_rated: PropTypes.number,
    comments_posted: PropTypes.number,
  }),
  certifications: PropTypes.arrayOf(
    PropTypes.shape({
      id: PropTypes.oneOfType([PropTypes.number, PropTypes.string]),
      is_active: PropTypes.bool,
    })
  ),
};

export default ProfileStatsDashboard;
