import { LiveUpdatesProvider } from './hooks/useLiveRefresh';
import React from 'react';
import ReactDOM from 'react-dom/client';
import './index.css';
import { App } from './App';
import { ComponentCanvas } from './components/ComponentCanvas';
import { ErrorBoundary } from './components/ErrorBoundary';
const showCanvas = import.meta.env.DEV && new URLSearchParams(window.location.search).has('canvas');

ReactDOM.createRoot(document.getElementById('root') as HTMLElement).render(
  <React.StrictMode>
    <ErrorBoundary fallbackTitle="Application Error">
      <LiveUpdatesProvider>{showCanvas ? <ComponentCanvas /> : <App />}</LiveUpdatesProvider>
    </ErrorBoundary>
  </React.StrictMode>
);
