import {createRoot} from 'react-dom/client'
import CatalogApp from './app/catalog-app'
import './app/globals.css'
try {
  if (localStorage.getItem("lusar.catalog.theme") === "dark") {
    document.documentElement.dataset.catalogTheme = "dark"
  }
} catch { /* Keep the default light theme when storage is unavailable. */ }
createRoot(document.getElementById('root')!).render(<CatalogApp/>)
