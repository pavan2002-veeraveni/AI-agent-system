/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        canvas: '#0B0D12',
        surface: '#11141C',
        panel: '#161B26',
        borderline: '#232A3B',
        accent: {
          DEFAULT: '#6366F1',
          hover: '#4F46E5',
          soft: 'rgba(99, 102, 241, 0.14)',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
        mono: ['JetBrains Mono', 'Fira Code', 'ui-monospace', 'monospace'],
      },
    },
  },
  plugins: [],
};
