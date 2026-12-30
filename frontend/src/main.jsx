import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './App.jsx'
import './styles.css'
import './fonts.css'
import { getSettings, applySettings } from './settings.js'

// Apply any saved text-size/density preference before the first paint, so
// there's no flash of default-sized content that then jumps to the user's
// chosen size a moment later.
applySettings(getSettings())

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
)
