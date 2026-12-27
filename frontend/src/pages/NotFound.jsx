import { Map, Search, Home } from 'lucide-react';
import { useEffect } from 'react';
import { Link } from 'react-router-dom';

import SEO from '../components/SEO';

const NotFound = () => {
  // A stale service worker serves the cached SPA shell for navigations it
  // does not know about (for example a static page released after the
  // worker was installed), landing users here although the server has the
  // real page. Force a service worker update check and reload once if a
  // new worker activates - the reload then loads the real page. The
  // sessionStorage key prevents reload loops when the path genuinely does
  // not exist, and detail pages reusing this component are unaffected:
  // without a newly activated worker nothing happens.
  useEffect(() => {
    if (!('serviceWorker' in navigator)) return undefined;
    const reloadKey = `sw-self-heal:${window.location.pathname}`;
    if (window.sessionStorage.getItem(reloadKey)) return undefined;

    let reloaded = false;
    const onControllerChange = () => {
      if (reloaded) return;
      reloaded = true;
      window.sessionStorage.setItem(reloadKey, '1');
      window.location.reload();
    };
    navigator.serviceWorker.addEventListener('controllerchange', onControllerChange);
    navigator.serviceWorker
      .getRegistration()
      .then(registration => registration?.update())
      .catch(() => {});

    return () =>
      navigator.serviceWorker.removeEventListener('controllerchange', onControllerChange);
  }, []);

  return (
    <div className='min-h-[70vh] flex flex-col items-center justify-center px-4 py-12 text-center'>
      <SEO
        title='Page Not Found - Divemap'
        description='The page you are looking for does not exist. Explore dive sites, centers, and trips on Divemap.'
        type='website'
      />

      <div className='bg-blue-50 dark:bg-blue-900/40 rounded-full p-6 mb-6'>
        <Map className='h-16 w-16 text-blue-600 dark:text-sky-400 opacity-60' />
      </div>

      <h1 className='text-4xl font-extrabold text-gray-900 dark:text-slate-100 mb-4'>
        Page Not Found
      </h1>
      <p className='text-xl text-gray-600 dark:text-slate-400 mb-8 max-w-md'>
        The page you are looking for might have been removed, had its name changed, or is
        temporarily unavailable.
      </p>

      <div className='flex flex-col sm:flex-row gap-4 w-full max-w-md justify-center'>
        <Link
          to='/'
          className='flex items-center justify-center px-6 py-3 border border-transparent text-base font-medium rounded-md text-white bg-blue-600 hover:bg-blue-700 md:text-lg transition-colors shadow-sm'
        >
          <Home className='h-5 w-5 mr-2' />
          Go Home
        </Link>
        <Link
          to='/dive-sites'
          className='flex items-center justify-center px-6 py-3 border border-gray-300 dark:border-slate-600 text-base font-medium rounded-md text-blue-600 dark:text-sky-400 bg-white dark:bg-slate-800 hover:bg-gray-50 dark:hover:bg-slate-700 md:text-lg transition-colors shadow-sm'
        >
          <Search className='h-5 w-5 mr-2' />
          Explore Sites
        </Link>
      </div>

      <div className='mt-12 text-sm text-gray-500 dark:text-slate-400'>
        <p>Looking for something specific?</p>
        <div className='flex justify-center gap-4 mt-2'>
          <Link
            to='/diving-centers'
            className='hover:text-blue-600 dark:hover:text-sky-400 underline'
          >
            Diving Centers
          </Link>
          <Link to='/dive-trips' className='hover:text-blue-600 dark:hover:text-sky-400 underline'>
            Dive Trips
          </Link>
          <Link to='/dives' className='hover:text-blue-600 dark:hover:text-sky-400 underline'>
            Dive Log
          </Link>
        </div>
      </div>
    </div>
  );
};

export default NotFound;
