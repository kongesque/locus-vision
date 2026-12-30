export type SettingsTab = 'account' | 'models' | 'admin';

/** The settings are open while there is a tab. */
export const settings = $state<{ tab?: SettingsTab }>({});
