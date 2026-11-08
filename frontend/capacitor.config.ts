import { CapacitorConfig } from '@capacitor/cli';

const isIOS = process.argv.includes('ios') || process.env.CAP_PLATFORM === 'ios';
const defaultAppId = isIOS ? 'gr.divemap.blue' : 'gr.divemap.twa';

const config: CapacitorConfig = {
  appId: process.env.CAP_APP_ID || defaultAppId,
  appName: 'Divemap',
  webDir: 'dist',
  server: {
    url: 'https://divemap.blue',
    hostname: 'divemap.blue',
    androidScheme: 'https',
    allowNavigation: [
      'divemap.blue',
      'accounts.google.com',
      'appleid.apple.com',
      'challenges.cloudflare.com'
    ],
    cleartext: true
  },
  ios: {
    contentInset: 'always',
    allowsLinkPreview: false,
    scrollEnabled: true
  },
  plugins: {
    StatusBar: {
      overlaysWebView: true
    },
    SplashScreen: {
      launchShowDuration: 3000,
      launchAutoHide: false,
      backgroundColor: '#0072B2',
      showSpinner: false,
      splashFullScreen: true,
      splashImmersive: true
    },
    Keyboard: {
      resize: 'body',
      resizeOnFullScreen: true
    },
    Geolocation: {
      permissions: ['location']
    },
    GoogleAuth: {
      scopes: ['profile', 'email'],
      serverClientId: '13107819361-hoa5601v8kj69uh2l29rd7b49eqsq9qs.apps.googleusercontent.com',
      forceCodeForRefreshToken: true
    }
  }
};

export default config;
