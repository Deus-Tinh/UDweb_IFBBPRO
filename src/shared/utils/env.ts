export interface AppConfig {
  apiBaseUrl: string;
  appName: string;
}

export function getAppConfig(): AppConfig {
  return {
    apiBaseUrl: import.meta.env.VITE_API_BASE_URL || 'http://localhost/ifbbpro-api',
    appName: import.meta.env.VITE_APP_NAME || 'IFBBPRO Language Center',
  };
}
