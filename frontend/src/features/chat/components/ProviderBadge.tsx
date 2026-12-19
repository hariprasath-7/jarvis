import type { ProviderStatus } from "../types";

interface ProviderBadgeProps {
  provider: ProviderStatus | null;
  loading: boolean;
  onRefresh: () => void;
}

function providerLabel(provider: ProviderStatus | null, loading: boolean): string {
  if (loading) {
    return "Checking Ollama…";
  }
  if (!provider) {
    return "Backend unavailable";
  }
  return provider.name === "ollama" ? "Ollama" : provider.name;
}

export function ProviderBadge({ provider, loading, onRefresh }: ProviderBadgeProps) {
  const available = Boolean(provider?.available);
  const modelLabel = provider?.model?.trim() || "Model not configured";
  const statusText = loading
    ? "Checking"
    : available
      ? "Ready"
      : provider?.status === "misconfigured"
        ? "Not configured"
        : provider?.status === "missing_model"
          ? "Model missing"
          : "Offline";

  return (
    <button
      type="button"
      className={`provider-badge${available ? " is-available" : " is-unavailable"}`}
      onClick={onRefresh}
      title={provider?.message ?? "Refresh provider status"}
      aria-label={`Provider ${providerLabel(provider, loading)}, model ${modelLabel}, status ${statusText}. Refresh status.`}
    >
      <span className="status-dot" aria-hidden="true" />
      <span className="provider-name">{providerLabel(provider, loading)}</span>
      <span className="provider-divider" aria-hidden="true">/</span>
      <span className="provider-model">{modelLabel}</span>
      <span className="provider-status">{statusText}</span>
    </button>
  );
}
