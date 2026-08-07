export const colors = {
  ink: '#17231F',
  muted: '#68736E',
  canvas: '#F4F6F2',
  card: '#FFFFFF',
  border: '#DDE3DE',
  primary: '#174C3C',
  primarySoft: '#DCEAE3',
  accent: '#E77538',
  accentSoft: '#FCE7DB',
  low: '#2D8A57',
  lowSoft: '#DCF2E5',
  moderate: '#B77905',
  moderateSoft: '#FFF1C7',
  high: '#D86624',
  highSoft: '#FDE5D5',
  critical: '#C83E3E',
  criticalSoft: '#F9DCDC',
  white: '#FFFFFF',
  black: '#0E1713',
};

export const levelColors = {
  Low: { strong: colors.low, soft: colors.lowSoft },
  Moderate: { strong: colors.moderate, soft: colors.moderateSoft },
  High: { strong: colors.high, soft: colors.highSoft },
  Critical: { strong: colors.critical, soft: colors.criticalSoft },
} as const;

export const spacing = { xs: 6, sm: 10, md: 16, lg: 24, xl: 32 };
export const radius = { sm: 8, md: 14, lg: 22 };

