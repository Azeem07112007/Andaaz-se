/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        cream: '#FAF8F3',
        sand: '#F3EFE6',
        espresso: '#49382E',
        warmgrey: '#81766D',
        terracotta: {
          DEFAULT: '#B65F35',
          dark: '#9B4D28',
          light: '#F8EDE7',
        },
        sage: {
          DEFAULT: '#71845D',
          dark: '#5B6C49',
          light: '#EEF2EA',
        },
        borderwarm: '#E8E1D5',
      },
      fontFamily: {
        display: ['"Playfair Display"', 'Georgia', 'serif'],
        sans: ['Inter', 'ui-sans-serif', 'system-ui', 'sans-serif'],
      },
      boxShadow: {
        card: '0 8px 30px -12px rgba(73, 56, 46, 0.10), 0 2px 8px -2px rgba(73, 56, 46, 0.05)',
        'card-hover': '0 16px 40px -14px rgba(73, 56, 46, 0.16), 0 4px 12px -2px rgba(73, 56, 46, 0.07)',
      },
    },
  },
  plugins: [],
};
