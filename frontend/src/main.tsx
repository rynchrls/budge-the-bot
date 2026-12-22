import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { App } from './App';
import './fonts/fonts.css';
import './tokens/tokens.css';
import './page.css';

createRoot(document.getElementById('root')!).render(<StrictMode><App /></StrictMode>);
