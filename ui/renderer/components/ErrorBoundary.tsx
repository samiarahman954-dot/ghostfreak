import React from 'react';
import { reportClientError } from '../api';

type State = { hasError: boolean; message?: string };

/**
 * v0.12.56 — React error boundary.
 *
 * Previously any single component (Dashboard, Campaigns, etc.) crashing
 * during render took down the entire renderer and left chef staring at a
 * blank window. This boundary catches render-time exceptions per
 * component tree, reports them to the backend debug feed, and shows an
 * inline recovery card instead of a blank screen.
 */
export class ErrorBoundary extends React.Component<
  { children: React.ReactNode; where?: string },
  State
> {
  state: State = { hasError: false };

  static getDerivedStateFromError(err: unknown): State {
    return {
      hasError: true,
      message: err instanceof Error ? err.message : String(err),
    };
  }

  componentDidCatch(err: unknown, info: { componentStack?: string }) {
    reportClientError(
      'react_render_crash',
      err instanceof Error ? err.message : String(err),
      err instanceof Error ? err.stack : undefined,
      { where: this.props.where, componentStack: info.componentStack },
    );
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="panel border border-danger/40">
          <div className="text-danger font-semibold">
            UI error in {this.props.where || 'this panel'}
          </div>
          <div className="text-slate-400 text-sm mt-1">
            {this.state.message || 'Unknown render error'}
          </div>
          <div className="text-slate-500 text-xs mt-2">
            Check the Debug tab for the full stack. The rest of the app is
            still running.
          </div>
          <button
            className="btn-primary mt-3"
            onClick={() => this.setState({ hasError: false })}
          >
            Try again
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}
