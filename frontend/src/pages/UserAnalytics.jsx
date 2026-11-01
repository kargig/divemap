import { Spin, Result } from 'antd';
import { Activity, ArrowLeft } from 'lucide-react';
import React, { useState, useEffect } from 'react';
import { useParams, Link } from 'react-router-dom';

import { getUserPublicProfile, getUserAdvancedAnalytics } from '../api';
import AdvancedAnalytics from '../components/AdvancedAnalytics';
import Avatar from '../components/Avatar';
import CountryDistributionChart from '../components/CountryDistributionChart';
import DepthDensityHeatmap from '../components/DepthDensityHeatmap';
import DiveStyleRadar from '../components/DiveStyleRadar';
import GasMixHeatmap from '../components/GasMixHeatmap';
import SEO from '../components/SEO';

const UserAnalytics = () => {
  const { username } = useParams();

  const [profile, setProfile] = useState(null);
  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    const fetchData = async () => {
      try {
        setLoading(true);
        setError(null);
        // Fetch both concurrently
        const [profileData, analyticsData] = await Promise.all([
          getUserPublicProfile(username),
          getUserAdvancedAnalytics(username),
        ]);
        setProfile(profileData);
        setAnalytics(analyticsData);
      } catch (err) {
        console.error('Error fetching data:', err);
        setError(err.response?.data?.detail || 'Failed to load user analytics');
      } finally {
        setLoading(false);
      }
    };

    fetchData();
  }, [username]);

  if (loading) {
    return (
      <div className='flex justify-center items-center h-64'>
        <Spin size='large' tip='Loading analytics...'>
          <div className='p-10' />
        </Spin>
      </div>
    );
  }

  if (error || !profile) {
    return (
      <div className='max-w-4xl mx-auto px-4 py-8'>
        <Result
          status='warning'
          title='Analytics Unavailable'
          subTitle={error || 'User profile could not be loaded.'}
          extra={
            <Link
              to={`/users/${username}`}
              className='inline-flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 transition-colors'
            >
              <ArrowLeft className='w-4 h-4' />
              Back to Profile
            </Link>
          }
        />
      </div>
    );
  }

  return (
    <>
      <SEO
        title={`${profile?.name || username} - Advanced Analytics | Divemap`}
        description={`View detailed scuba diving statistics, depth profiles, and insights for ${profile?.name || username}.`}
        noindex={true}
      />
      <div className='max-w-7xl mx-auto py-4 sm:py-8 animate-fade-in'>
        {/* Header */}
        <div className='mb-8 flex flex-col sm:flex-row items-center sm:items-start sm:space-x-6 w-full text-center sm:text-left gap-4'>
          <div className='shrink-0 relative'>
            <Link
              to={`/users/${username}`}
              className='absolute -top-2 -left-2 z-10 p-1.5 bg-white dark:bg-slate-800 border border-gray-200 dark:border-slate-700 text-gray-600 dark:text-slate-300 rounded-full hover:bg-gray-50 dark:hover:bg-slate-700 hover:text-blue-600 dark:hover:text-sky-400 transition-all shadow-sm'
              title='Back to Profile'
            >
              <ArrowLeft className='w-4 h-4' />
            </Link>
            <Avatar
              src={profile.avatar_full_url || profile.avatar_url}
              username={username}
              size='xl'
              className='sm:w-32 sm:h-32 shadow-md'
            />
          </div>
          <div className='flex-1 min-w-0 w-full pt-2'>
            <h1 className='text-3xl sm:text-4xl font-bold text-gray-900 dark:text-slate-100 truncate mb-2'>
              {username}
            </h1>
            <h2 className='text-xl text-gray-600 dark:text-slate-400 flex items-center justify-center sm:justify-start gap-2'>
              <Activity className='w-6 h-6 text-blue-600 dark:text-sky-400' />
              Advanced Analytics
            </h2>
          </div>
        </div>

        {/* Analytics Content */}
        <div className='space-y-4 sm:space-y-8 bg-transparent sm:bg-gray-50/50 dark:sm:bg-slate-900/40 p-0 sm:p-6 rounded-none sm:rounded-2xl border-0 sm:border border-gray-100 dark:border-slate-800 sm:shadow-inner'>
          {/* Depth Density Heatmap */}
          {analytics?.depth_density_heatmap && analytics.depth_density_heatmap.length > 0 ? (
            <div className='bg-white dark:bg-slate-800 rounded-xl shadow-sm border border-gray-100 dark:border-slate-700 p-3 sm:p-6 hover:shadow-md transition-shadow'>
              <DepthDensityHeatmap data={analytics.depth_density_heatmap} />
            </div>
          ) : null}

          {/* Dive Style Radar Chart */}
          {analytics?.dive_style_radar && analytics.dive_style_radar.length > 0 ? (
            <DiveStyleRadar
              data={analytics.dive_style_radar}
              boatPct={analytics.boat_dive_pct}
              shorePct={analytics.shore_dive_pct}
            />
          ) : null}

          {/* Gas Mix vs Max Depth Heatmap */}
          {analytics?.gas_mix_heatmap && analytics.gas_mix_heatmap.length > 0 ? (
            <GasMixHeatmap data={analytics.gas_mix_heatmap} />
          ) : null}

          {/* Global Dive Travel Donut Chart */}
          {analytics?.country_distribution && analytics.country_distribution.length > 0 ? (
            <CountryDistributionChart data={analytics.country_distribution} />
          ) : null}

          {/* Other Advanced Analytics */}
          <AdvancedAnalytics
            sacData={analytics?.sac_vs_depth}
            durationData={analytics?.duration_vs_depth}
            tempData={analytics?.temp_vs_suit}
            yearlyData={analytics?.dives_per_year}
            sacTimeData={analytics?.sac_over_time}
            depthTimeData={analytics?.depth_over_time}
            gasConfigData={analytics?.dives_per_gas_config}
            weightSuitData={analytics?.weight_vs_gear}
            weightTimeData={analytics?.weight_over_time}
          />
        </div>
      </div>
    </>
  );
};

export default UserAnalytics;
