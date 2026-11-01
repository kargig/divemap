import { Camera, Eye } from 'lucide-react';
import PropTypes from 'prop-types';
import React from 'react';
import { Link } from 'react-router-dom';

import { getFullAvatarUrl } from '../../utils/avatarHelpers';
import { formatDate } from '../../utils/dateHelpers';
import Avatar from '../Avatar';

const ProfileCompactHeader = ({ user, onOpenAvatarModal }) => {
  if (!user) return null;

  const roleLabel = user.is_admin ? 'Administrator' : user.is_moderator ? 'Moderator' : 'Diver';
  const shortRoleLabel = user.is_admin ? 'Admin' : user.is_moderator ? 'Mod' : 'Diver';

  return (
    <div className='bg-white dark:bg-slate-800 p-3 sm:p-5 rounded-xl shadow-sm border border-gray-100 dark:border-slate-700 mb-4 sm:mb-6'>
      <div className='flex items-center justify-between gap-2.5 sm:gap-6'>
        {/* Left: Avatar + Identity Details */}
        <div className='flex items-center gap-2.5 sm:gap-5 min-w-0'>
          {/* Avatar with Camera Badge */}
          <div className='relative shrink-0 group'>
            <Avatar
              src={getFullAvatarUrl(user)}
              alt={user.username}
              size='md'
              className='!w-12 !h-12 sm:!w-20 sm:!h-20 border-2 sm:border-4 border-white dark:border-slate-700 shadow-sm cursor-pointer'
              username={user.username}
            />
            <button
              type='button'
              onClick={onOpenAvatarModal}
              aria-label='Change Photo'
              title='Change Photo'
              className='absolute -bottom-0.5 -right-0.5 sm:-bottom-1 sm:-right-1 flex items-center justify-center !w-5 !h-5 sm:!w-7 sm:!h-7 !min-w-0 !min-h-0 !p-0 bg-blue-600 hover:bg-blue-700 text-white rounded-full transition-transform active:scale-95 border-2 border-white dark:border-slate-800 shadow-sm cursor-pointer'
            >
              <Camera className='h-2.5 w-2.5 sm:h-3.5 sm:w-3.5' />
            </button>
          </div>

          {/* User Meta */}
          <div className='min-w-0'>
            <div className='flex items-center gap-1.5 sm:gap-2.5 mb-0.5 sm:mb-1'>
              <h2 className='text-sm sm:text-xl font-bold text-gray-900 dark:text-slate-100 truncate'>
                {user.username}
              </h2>
              <span className='inline-flex items-center px-1.5 sm:px-2 py-0.5 rounded-full text-[9px] sm:text-xs font-semibold bg-blue-100 dark:bg-blue-950/60 text-blue-800 dark:text-blue-300 border border-blue-200 dark:border-blue-800/60 shrink-0'>
                {shortRoleLabel === roleLabel ? (
                  roleLabel
                ) : (
                  <>
                    <span className='sm:hidden'>{shortRoleLabel}</span>
                    <span className='hidden sm:inline'>{roleLabel}</span>
                  </>
                )}
              </span>
            </div>
            <p className='text-gray-500 dark:text-slate-400 text-[11px] sm:text-xs truncate'>
              <span className='sm:hidden'>Joined {formatDate(user.created_at)}</span>
              <span className='hidden sm:inline'>Member since {formatDate(user.created_at)}</span>
            </p>
          </div>
        </div>

        {/* Right: Actions */}
        <div className='flex items-center gap-2 shrink-0'>
          <Link
            to={`/users/${user.username}`}
            className='inline-flex items-center px-2.5 py-1.5 sm:px-3.5 sm:py-2 text-[11px] sm:text-xs font-bold rounded-lg bg-blue-50 dark:bg-blue-950/40 hover:bg-blue-100 dark:hover:bg-blue-900/60 text-blue-700 dark:text-sky-300 border border-blue-200 dark:border-blue-800/60 transition-colors shadow-sm'
          >
            <Eye className='h-3.5 w-3.5 sm:mr-1.5 text-blue-600 dark:text-sky-400' />
            <span className='hidden sm:inline'>View Public Profile</span>
            <span className='sm:hidden ml-1'>Public</span>
          </Link>
        </div>
      </div>
    </div>
  );
};

ProfileCompactHeader.propTypes = {
  user: PropTypes.shape({
    username: PropTypes.string,
    is_admin: PropTypes.bool,
    is_moderator: PropTypes.bool,
    created_at: PropTypes.string,
    avatar_url: PropTypes.string,
  }),
  onOpenAvatarModal: PropTypes.func.isRequired,
};

export default ProfileCompactHeader;
