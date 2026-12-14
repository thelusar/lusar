import tailwind from '@tailwindcss/postcss'
import {fileURLToPath} from 'node:url'
export default {base:'/manager/catalog/', resolve:{alias:{'@':fileURLToPath(new URL('.',import.meta.url))}},css:{postcss:{plugins:[tailwind()]}}}
