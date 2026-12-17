// ESLint flat configuration: browser ES modules in web/js, Node.js for tooling and unit tests.
import js from '@eslint/js';
import globals from 'globals';

export default [
  { ignores: ['web/js/vendor/**', 'node_modules/**', 'reports/**', '.cache/**'] },
  js.configs.recommended,
  {
    files: ['web/js/**/*.js'],
    languageOptions: { ecmaVersion: 2022, sourceType: 'module', globals: { ...globals.browser } },
    rules: {
      'no-unused-vars': ['error', { argsIgnorePattern: '^_' }],
      eqeqeq: ['error', 'always'],
      'no-var': 'error',
      'prefer-const': 'error',
      complexity: ['warn', 15],
      'max-lines': ['warn', { max: 500, skipBlankLines: true, skipComments: true }]
    }
  },
  {
    files: ['tests/unit/**/*.mjs', 'tools/**/*.mjs', 'supabase/**/*.mjs', 'eslint.config.js'],
    languageOptions: { ecmaVersion: 2022, sourceType: 'module', globals: { ...globals.node } }
  }
];
