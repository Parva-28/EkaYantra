/** Shown on the free hosted demo, where a server restart stops a live run and clears what it saved. */
export function HostedRunNote() {
  return (
    <p className="text-xs text-muted" role="note">
      This web demo runs on a small free server. A new run can stop part-way if the server restarts,
      and new results are cleared when it does. The saved runs are the complete, verified results.
    </p>
  );
}
