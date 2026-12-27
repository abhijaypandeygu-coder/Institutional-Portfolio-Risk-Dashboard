import React, { Component, ErrorInfo, ReactNode } from 'react';

interface Props {
  children: ReactNode;
  fallbackTitle?: string;
}

interface State {
  hasError: boolean;
  error: Error | null;
  errorInfo: ErrorInfo | null;
}

export class ErrorBoundary extends Component<Props, State> {
  public state: State = {
    hasError: false,
    error: null,
    errorInfo: null,
  };

  public static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error, errorInfo: null };
  }

  public componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    console.error('ErrorBoundary caught error:', error, errorInfo);
    this.setState({ errorInfo });
  }

  public render() {
    if (this.state.hasError) {
      return (
        <div
          role="alert"
          className="m-4 rounded-xl border border-negative/30 bg-negative-soft p-6 text-ink shadow-sm"
        >
          <h2 className="mb-2 text-lg font-bold text-negative">
            {this.props.fallbackTitle || 'Component Error'}
          </h2>
          <p className="mb-3 text-sm text-secondary">
            <strong>Error:</strong> {this.state.error?.message || 'An unexpected rendering error occurred.'}
          </p>
          {import.meta.env.DEV && (this.state.error?.stack || this.state.errorInfo?.componentStack) && (
            <pre className="overflow-x-auto whitespace-pre-wrap rounded-lg border border-line bg-surface p-3 text-xs text-secondary">
              {this.state.error?.stack}
              {this.state.errorInfo?.componentStack ? `\n\nComponent Stack:\n${this.state.errorInfo.componentStack}` : ''}
            </pre>
          )}
          <button
            type="button"
            onClick={() => this.setState({ hasError: false, error: null, errorInfo: null })}
            className="mt-4 rounded-lg bg-negative px-3.5 py-1.5 text-xs font-semibold text-white hover:opacity-90 transition-opacity"
          >
            Retry Component
          </button>
        </div>
      );
    }

    return this.props.children;
  }
}
