import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import '@fontsource-variable/manrope/wght.css'
import '@fontsource-variable/sora/wght.css'
import '@fontsource/ibm-plex-mono/400.css'
import '@fontsource/ibm-plex-mono/500.css'
import './style.css'
import './experience.css'
import './workbench-depth.css'
import { App } from './App'
import { ReviewLogin } from './ReviewLogin'

const root = document.getElementById('root')!
const review = root.dataset.review
const autofillPassword = root.dataset.reviewAutofill
const entering = new URLSearchParams(window.location.search).get('opening') === '1'
createRoot(root).render(<StrictMode>{review ? <ReviewLogin invalid={review === 'invalid'} autofillPassword={autofillPassword} /> : <App entering={entering} />}</StrictMode>)
