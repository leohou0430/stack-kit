import prettier from 'eslint-config-prettier/flat'
import vue from 'eslint-plugin-vue'
import {
  defineConfigWithVueTs,
  vueTsConfigs,
} from '@vue/eslint-config-typescript'

export default defineConfigWithVueTs(
  { ignores: ['dist/**', 'coverage/**'] },
  vue.configs['flat/recommended'],
  vueTsConfigs.recommended,
  prettier,
)
