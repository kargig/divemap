import { Table, Input } from 'antd';
import { MessageSquare, Users, Lock, Activity, Calendar, ExternalLink, Search } from 'lucide-react';
import React, { useState, useMemo } from 'react';
import { useQuery } from 'react-query';
import { Link } from 'react-router-dom';

import { getAdminMessagingAnalytics } from '../api';
import Avatar from '../components/Avatar';
import PageTitle from '../components/PageTitle';
import SEO from '../components/SEO';
import { formatDate } from '../utils/dateHelpers';

const AdminMessaging = () => {
  const [searchText, setSearchText] = useState('');

  const { data, isLoading } = useQuery(['adminMessagingAnalytics'], getAdminMessagingAnalytics, {
    staleTime: 30000,
    refetchOnWindowFocus: false,
  });

  const summary = data?.summary || {
    total_rooms: 0,
    total_messages: 0,
    active_users: 0,
    direct_rooms: 0,
    center_rooms: 0,
    group_rooms: 0,
    messages_last_24h: 0,
    messages_last_7d: 0,
    messages_last_30d: 0,
  };

  const activeUsers = useMemo(() => data?.active_users || [], [data?.active_users]);

  // Filter active users
  const filteredActiveUsers = useMemo(() => {
    if (!searchText) return activeUsers;
    const query = searchText.toLowerCase();
    return activeUsers.filter(
      u =>
        u.username.toLowerCase().includes(query) || (u.name && u.name.toLowerCase().includes(query))
    );
  }, [activeUsers, searchText]);

  // Table Columns: Active Users
  const userColumns = [
    {
      title: 'User',
      key: 'user',
      render: (_, record) => (
        <div className='flex items-center gap-2.5'>
          <Avatar
            src={record.avatar_url}
            alt={record.username}
            size='sm'
            username={record.username}
            className='!w-8 !h-8'
          />
          <div>
            <Link
              to={`/users/${record.username}`}
              className='font-bold text-blue-600 dark:text-sky-400 hover:underline text-sm flex items-center gap-1'
            >
              {record.username}
              <ExternalLink size={12} className='text-gray-400' />
            </Link>
            {record.name && (
              <span className='text-xs text-gray-500 dark:text-slate-400 block'>{record.name}</span>
            )}
          </div>
        </div>
      ),
    },
    {
      title: 'Messages Sent',
      dataIndex: 'messages_sent',
      key: 'messages_sent',
      sorter: (a, b) => a.messages_sent - b.messages_sent,
      render: val => (
        <span className='inline-flex items-center px-2.5 py-1 rounded-full text-xs font-extrabold bg-blue-50 dark:bg-blue-950/60 text-blue-700 dark:text-sky-300 border border-blue-200 dark:border-blue-800/60'>
          {val} sent
        </span>
      ),
    },
    {
      title: 'Rooms Participated',
      dataIndex: 'rooms_participated',
      key: 'rooms_participated',
      sorter: (a, b) => a.rooms_participated - b.rooms_participated,
      render: val => (
        <span className='text-xs font-semibold text-gray-700 dark:text-slate-300'>
          {val} {val === 1 ? 'room' : 'rooms'}
        </span>
      ),
    },
    {
      title: 'Last Message Sent',
      dataIndex: 'last_message_at',
      key: 'last_message_at',
      sorter: (a, b) => new Date(a.last_message_at || 0) - new Date(b.last_message_at || 0),
      render: val => (
        <span className='text-xs text-gray-600 dark:text-slate-400'>
          {val ? formatDate(val) : 'Never'}
        </span>
      ),
    },
  ];

  return (
    <>
      <SEO
        title='Messaging Analytics | Admin Dashboard | Divemap'
        description='Platform-level user messaging activity analytics.'
      />

      <div className='max-w-[95vw] xl:max-w-[1600px] mx-auto p-4 sm:p-6 space-y-6'>
        {/* Header */}
        <div className='flex flex-col sm:flex-row sm:items-center justify-between gap-4'>
          <div>
            <PageTitle className='mb-1'>Messaging Analytics</PageTitle>
            <p className='text-sm text-gray-600 dark:text-slate-400'>
              Platform-level overview of message volume, chat room usage, and active user
              communication.
            </p>
          </div>
        </div>

        {/* Privacy-First Transparency Banner */}
        <div className='bg-blue-50/70 dark:bg-slate-800 p-4 rounded-xl border border-blue-100 dark:border-slate-700 flex items-start gap-3 text-xs text-blue-900 dark:text-slate-300 shadow-sm'>
          <Lock className='w-4 h-4 text-blue-600 dark:text-sky-400 mt-0.5 shrink-0' />
          <div>
            <strong className='font-bold block mb-0.5 text-blue-950 dark:text-slate-100'>
              Privacy-First Architecture &amp; Cryptographic Protection
            </strong>
            Private messages are encrypted at rest with room Data Encryption Keys (DEKs) and can
            only ever be decrypted by participating conversation members—no admin read or decryption
            capability exists. To safeguard communication privacy, this dashboard also omits
            conversation rosters and direct chat pairings, exposing only platform-level volume and
            individual user send activity.
          </div>
        </div>

        {/* 4 Summary KPI Cards */}
        <div className='grid grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4'>
          <div className='bg-white dark:bg-slate-800 p-4 sm:p-5 rounded-xl border border-gray-100 dark:border-slate-700 shadow-sm'>
            <div className='flex items-center justify-between mb-2'>
              <span className='text-xs font-bold text-gray-500 dark:text-slate-400 uppercase tracking-tight'>
                Total Messages
              </span>
              <div className='w-8 h-8 rounded-lg bg-blue-50 dark:bg-blue-950/60 text-blue-600 dark:text-sky-400 flex items-center justify-center shrink-0'>
                <MessageSquare className='w-4 h-4' />
              </div>
            </div>
            <div className='text-2xl font-extrabold text-gray-900 dark:text-slate-100'>
              {summary.total_messages}
            </div>
            <div className='text-[11px] text-gray-500 dark:text-slate-400 mt-1 flex items-center gap-1.5'>
              <span className='text-emerald-600 dark:text-emerald-400 font-bold'>
                +{summary.messages_last_24h}
              </span>
              <span>24h</span>
              <span>·</span>
              <span className='text-blue-600 dark:text-sky-400 font-bold'>
                +{summary.messages_last_7d}
              </span>
              <span>7d</span>
            </div>
          </div>

          <div className='bg-white dark:bg-slate-800 p-4 sm:p-5 rounded-xl border border-gray-100 dark:border-slate-700 shadow-sm'>
            <div className='flex items-center justify-between mb-2'>
              <span className='text-xs font-bold text-gray-500 dark:text-slate-400 uppercase tracking-tight'>
                Total Chat Rooms
              </span>
              <div className='w-8 h-8 rounded-lg bg-purple-50 dark:bg-purple-950/60 text-purple-600 dark:text-purple-400 flex items-center justify-center shrink-0'>
                <Users className='w-4 h-4' />
              </div>
            </div>
            <div className='text-2xl font-extrabold text-gray-900 dark:text-slate-100'>
              {summary.total_rooms}
            </div>
            <div className='text-[11px] text-gray-500 dark:text-slate-400 mt-1 truncate'>
              {summary.direct_rooms} Direct · {summary.center_rooms} B2C
            </div>
          </div>

          <div className='bg-white dark:bg-slate-800 p-4 sm:p-5 rounded-xl border border-gray-100 dark:border-slate-700 shadow-sm'>
            <div className='flex items-center justify-between mb-2'>
              <span className='text-xs font-bold text-gray-500 dark:text-slate-400 uppercase tracking-tight'>
                Active Messengers
              </span>
              <div className='w-8 h-8 rounded-lg bg-emerald-50 dark:bg-emerald-950/60 text-emerald-600 dark:text-emerald-400 flex items-center justify-center shrink-0'>
                <Activity className='w-4 h-4' />
              </div>
            </div>
            <div className='text-2xl font-extrabold text-gray-900 dark:text-slate-100'>
              {summary.active_users}
            </div>
            <div className='text-[11px] text-gray-500 dark:text-slate-400 mt-1'>
              Users sent ≥1 message
            </div>
          </div>

          <div className='bg-white dark:bg-slate-800 p-4 sm:p-5 rounded-xl border border-gray-100 dark:border-slate-700 shadow-sm'>
            <div className='flex items-center justify-between mb-2'>
              <span className='text-xs font-bold text-gray-500 dark:text-slate-400 uppercase tracking-tight'>
                30-Day Activity
              </span>
              <div className='w-8 h-8 rounded-lg bg-amber-50 dark:bg-amber-950/60 text-amber-600 dark:text-amber-400 flex items-center justify-center shrink-0'>
                <Calendar className='w-4 h-4' />
              </div>
            </div>
            <div className='text-2xl font-extrabold text-gray-900 dark:text-slate-100'>
              {summary.messages_last_30d}
            </div>
            <div className='text-[11px] text-gray-500 dark:text-slate-400 mt-1'>
              Messages in past 30 days
            </div>
          </div>
        </div>

        {/* User Activity Leaderboard Table */}
        <div className='bg-white dark:bg-slate-800 p-4 sm:p-6 rounded-xl border border-gray-100 dark:border-slate-700 shadow-sm space-y-4'>
          <div className='flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3'>
            <div>
              <h2 className='text-base font-bold text-gray-900 dark:text-slate-100'>
                User Activity Leaderboard ({filteredActiveUsers.length})
              </h2>
              <p className='text-xs text-gray-500 dark:text-slate-400'>
                Ranked list of users actively communicating on Divemap.
              </p>
            </div>

            <Input
              placeholder='Search username / name...'
              value={searchText}
              onChange={e => setSearchText(e.target.value)}
              prefix={<Search size={14} className='text-gray-400' />}
              allowClear
              style={{ width: 240 }}
            />
          </div>

          <Table
            dataSource={filteredActiveUsers}
            columns={userColumns}
            rowKey='user_id'
            loading={isLoading}
            pagination={{ pageSize: 20, showSizeChanger: true }}
            scroll={{ x: 'max-content' }}
            locale={{ emptyText: 'No active users found' }}
          />
        </div>
      </div>
    </>
  );
};

export default AdminMessaging;
