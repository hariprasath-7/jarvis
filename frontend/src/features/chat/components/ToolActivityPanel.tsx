import type { ToolActivity } from "../types";

interface ToolActivityPanelProps {
  activities: ToolActivity[];
}

const TOOL_LABELS: Record<string, string> = {
  calculator: "Calculating",
  current_datetime: "Checking date & time",
  text_analyzer: "Analyzing text",
};

function toolLabel(toolName: string): string {
  if (TOOL_LABELS[toolName]) {
    return TOOL_LABELS[toolName];
  }
  return toolName
    .split(/[_-]+/)
    .filter(Boolean)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

function summarizeArguments(arguments_: Record<string, unknown>): string | null {
  if (typeof arguments_.expression === "string") {
    return arguments_.expression;
  }
  if (typeof arguments_.timezone_name === "string") {
    return arguments_.timezone_name;
  }
  if (typeof arguments_.text === "string") {
    const compact = arguments_.text.replace(/\s+/g, " ");
    return compact.length > 70 ? `${compact.slice(0, 67)}…` : compact;
  }
  const entries = Object.entries(arguments_);
  if (entries.length === 0) {
    return null;
  }
  const summary = entries
    .slice(0, 2)
    .map(([key, value]) => `${key}: ${typeof value === "string" ? value : JSON.stringify(value)}`)
    .join(", ");
  return summary.length > 70 ? `${summary.slice(0, 67)}…` : summary;
}

function statusLabel(status: string): string {
  switch (status) {
    case "running":
      return "Running";
    case "success":
      return "Done";
    case "cancelled":
      return "Cancelled";
    default:
      return "Failed";
  }
}

function statusTone(status: string): "running" | "success" | "error" {
  if (status === "running") {
    return "running";
  }
  if (status === "success") {
    return "success";
  }
  return "error";
}

export function ToolActivityPanel({ activities }: ToolActivityPanelProps) {
  if (activities.length === 0) {
    return null;
  }
  const visible = activities.slice(-6);
  return (
    <section className="tool-activity" aria-label="Tool activity" aria-live="polite">
      <p className="tool-activity-heading">
        <span className="tool-activity-spark" aria-hidden="true" />
        Tool activity
      </p>
      <ul className="tool-activity-list">
        {visible.map((activity) => {
          const tone = statusTone(activity.status);
          const inputSummary = summarizeArguments(activity.arguments);
          const outputSummary =
            tone === "running"
              ? `${toolLabel(activity.toolName)}…`
              : tone === "success"
                ? (activity.result?.content ?? "Completed")
                : (activity.error ?? "Tool execution failed.");
          return (
            <li key={activity.id} className={`tool-chip is-${tone}`}>
              <span className={`tool-chip-dot is-${tone}`} aria-hidden="true" />
              <div className="tool-chip-body">
                <div className="tool-chip-title">
                  <span className="tool-chip-label">{toolLabel(activity.toolName)}</span>
                  <span className="tool-chip-name">{activity.toolName}</span>
                  <span className="tool-chip-status">{statusLabel(activity.status)}</span>
                </div>
                {inputSummary ? <p className="tool-chip-detail">{inputSummary}</p> : null}
                <p className="tool-chip-output">
                  {tone === "error" ? "Could not complete: " : ""}
                  {outputSummary}
                </p>
              </div>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
