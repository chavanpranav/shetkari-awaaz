import React from "react";

export default class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="auth-shell">
          <div className="auth-card">
            <h1 className="auth-brand">Shetkari Awaaz</h1>
            <p className="auth-subtitle">
              Something went wrong while displaying this page.
            </p>
            <button
              type="button"
              className="btn btn-primary auth-submit"
              onClick={() => window.location.reload()}
            >
              Reload page
            </button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
