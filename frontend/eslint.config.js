import js from '@eslint/js'
import hooks from 'eslint-plugin-react-hooks'
import globals from 'globals'

export default [
  js.configs.recommended,
  hooks.configs.flat['recommended-latest'],
  {
    files: ['src/**/*.{js,jsx}'],
    languageOptions: {
      globals: { ...globals.browser, ...globals.vitest },
      parserOptions: { ecmaFeatures: { jsx: true } },
    },
  },
  { files: ['e2e/*.js', 'playwright.config.js'], languageOptions: { globals: globals.node } },
]
