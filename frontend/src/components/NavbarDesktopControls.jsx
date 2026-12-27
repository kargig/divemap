import { Dropdown } from 'antd';
import {
  Home,
  MapPin,
  Settings,
  Activity,
  Clock,
  FileText,
  Info,
  ChevronDown,
  User,
  Map,
  MessageSquare,
  Building,
  Tags,
  Notebook,
  Calendar,
  HelpCircle,
  Shield,
  Code,
  Bell,
  BarChart3,
  Award,
  Calculator,
  Compass,
  Route,
  Scale,
  LogOut,
  Users,
  Crown,
  History,
  Trophy,
  Newspaper,
} from 'lucide-react';
import { useQuery } from 'react-query';
import { Link, useNavigate } from 'react-router-dom';

import { useAuth } from '../contexts/AuthContext';
import { getManagedDivingCenters } from '../services/divingCenters';
import { slugify } from '../utils/slugify';

import GlobalSearchBar from './GlobalSearchBar';
import NotificationBell from './NotificationBell';
import ThemeToggle from './ThemeToggle';
import Button from './ui/Button';
import ChatDropdown from './UserChat/ChatDropdown';

const NavbarDesktopControls = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const { data: managedCenters = [] } = useQuery(
    ['my-managed-diving-centers', user?.id],
    getManagedDivingCenters,
    {
      enabled: !!user,
      staleTime: 10 * 60 * 1000, // 10 minutes cache
    }
  );

  const primaryCenter = managedCenters[0];

  const handleLogout = () => {
    logout();
    navigate('/');
  };

  const infoDropdown = (
    <Dropdown
      menu={{
        items: [
          {
            key: 'about',
            label: 'About',
            icon: <Info className='h-4 w-4' />,
            onClick: () => navigate('/about'),
          },
          {
            key: 'blog',
            // Full page load: /blog/ is static HTML outside the SPA router
            label: <a href='/blog/'>Blog</a>,
            icon: <Newspaper className='h-4 w-4' />,
          },
          {
            key: 'api-docs',
            label: 'API',
            icon: <Code className='h-4 w-4' />,
            onClick: () => navigate('/api-docs'),
          },
          {
            key: 'changelog',
            label: 'Changelog',
            icon: <FileText className='h-4 w-4' />,
            onClick: () => navigate('/changelog'),
          },
          {
            key: 'help',
            label: 'Help',
            icon: <HelpCircle className='h-4 w-4' />,
            onClick: () => navigate('/help'),
          },
          {
            key: 'terms',
            label: 'Terms of Service',
            icon: <Scale className='h-4 w-4' />,
            onClick: () => navigate('/terms'),
          },
          {
            key: 'privacy',
            label: 'Privacy',
            icon: <Shield className='h-4 w-4' />,
            onClick: () => navigate('/privacy'),
          },
        ],
      }}
      trigger={['click']}
      placement='bottomRight'
    >
      <button
        className='flex items-center text-white hover:text-blue-200 transition-colors'
        title='Info'
        aria-label='Info'
      >
        <Info className='h-6 w-6' />
      </button>
    </Dropdown>
  );

  return (
    <>
      {/* Desktop Search Bar */}
      <div className='hidden md:flex flex-1 max-w-xl mx-6'>
        <GlobalSearchBar
          className='w-full'
          inputClassName='bg-white/10 backdrop-blur-sm border-white/20 text-white placeholder-gray-300 focus:bg-white focus:text-gray-900'
          placeholder='Search dives, sites, centers...'
        />
      </div>

      {/* Desktop Navigation */}
      <div className='hidden md:flex items-center space-x-6'>
        <Link
          to='/'
          className='flex items-center text-white hover:text-blue-200 transition-colors'
          title='Home'
          aria-label='Home'
        >
          <Home className='h-6 w-6' />
        </Link>

        {primaryCenter && (
          <Link
            to={`/diving-centers/${primaryCenter.id}/${slugify(primaryCenter.name)}/manage`}
            className='flex items-center text-white hover:text-blue-200 transition-colors'
            title={`My Diving Center (${primaryCenter.name})`}
            aria-label='My Diving Center'
          >
            <Building className='h-6 w-6 text-yellow-300' />
          </Link>
        )}

        <Link
          to='/map'
          className='flex items-center text-white hover:text-blue-200 transition-colors'
          title='Map'
          aria-label='Map'
        >
          <Map className='h-6 w-6' />
        </Link>

        <Dropdown
          menu={{
            items: [
              {
                key: 'dive-log',
                label: 'Dive Log',
                icon: <Notebook className='h-4 w-4' />,
                onClick: () => navigate('/dives'),
              },
              {
                key: 'dive-sites',
                label: 'Dive Sites',
                icon: <MapPin className='h-4 w-4' />,
                onClick: () => navigate('/dive-sites'),
              },
              {
                key: 'dive-routes',
                label: 'Dive Routes',
                icon: <Route className='h-4 w-4' />,
                onClick: () => navigate('/dive-routes'),
              },
              {
                key: 'diving-centers',
                label: 'Diving Centers',
                icon: <Building className='h-4 w-4' />,
                onClick: () => navigate('/diving-centers'),
              },
              {
                key: 'dive-trips',
                label: 'Dive Trips',
                icon: <Calendar className='h-4 w-4' />,
                onClick: () => navigate('/dive-trips'),
              },
              {
                key: 'tools',
                label: 'Tools',
                icon: <Calculator className='h-4 w-4' />,
                onClick: () => navigate('/resources/tools/mod'),
              },
              {
                key: 'diving-organizations',
                label: 'Diving Organizations',
                icon: <Award className='h-4 w-4' />,
                onClick: () => navigate('/resources/diving-organizations'),
              },
              {
                key: 'tags',
                label: 'Tags',
                icon: <Tags className='h-4 w-4' />,
                onClick: () => navigate('/resources/tags'),
              },
            ],
          }}
          trigger={['click']}
          placement='bottomRight'
        >
          <button
            className='flex items-center text-white hover:text-blue-200 transition-colors'
            title='Dive / Explore'
            aria-label='Dive / Explore'
          >
            <Compass className='h-6 w-6' />
            <ChevronDown className='h-3.5 w-3.5 ml-0.5 opacity-80' />
          </button>
        </Dropdown>

        <Dropdown
          menu={{
            items: [
              {
                key: 'leaderboard',
                label: 'Leaderboard',
                icon: <Trophy className='h-4 w-4' />,
                onClick: () => navigate('/leaderboard'),
              },
              ...(user
                ? [
                    {
                      key: 'buddies',
                      label: 'Buddies',
                      icon: <Users className='h-4 w-4' />,
                      onClick: () => navigate('/buddies'),
                    },
                  ]
                : []),
            ],
          }}
          trigger={['click']}
          placement='bottomRight'
        >
          <button
            className='flex items-center text-white hover:text-blue-200 transition-colors'
            title='Community'
            aria-label='Community'
          >
            <Users className='h-6 w-6' />
            <ChevronDown className='h-3.5 w-3.5 ml-0.5 opacity-80' />
          </button>
        </Dropdown>

        {user ? (
          <div className='flex items-center space-x-4'>
            <ChatDropdown />
            <NotificationBell />

            {user.is_admin && (
              <button
                onClick={() => navigate('/admin')}
                className='flex items-center text-white hover:text-blue-200 transition-colors'
                title='Admin Panel'
                aria-label='Admin Panel'
              >
                <Settings className='h-6 w-6' />
              </button>
            )}

            <Link
              to='/profile'
              className='flex items-center space-x-1 text-white hover:text-blue-200 transition-colors'
            >
              <User className='h-6 w-6' />
              <span className='text-sm'>{user.username}</span>
            </Link>

            {infoDropdown}

            <button
              onClick={handleLogout}
              className='flex items-center text-white hover:text-blue-200 transition-colors'
              title='Logout'
            >
              <LogOut className='h-6 w-6' />
            </button>

            <ThemeToggle variant='desktop' />
          </div>
        ) : (
          <div className='flex items-center space-x-4'>
            {infoDropdown}

            <Button
              to='/login'
              variant='primary'
              size='md'
              className='bg-blue-700 hover:bg-blue-800 border !border-blue-400 hover:!border-blue-300'
            >
              Login
            </Button>
            <Button to='/register' variant='white' size='md'>
              Register
            </Button>

            <ThemeToggle variant='desktop' />
          </div>
        )}
      </div>
    </>
  );
};

export default NavbarDesktopControls;
