import { portalDate } from "../lib/portalDate";

export const TYPE_LABELS = {
  casual: "Casual Leave",
  sick: "Sick Leave",
  unpaid: "Unpaid Leave",
  earned: "Earned Leave",
};

export function isActiveLeave(request) {
  return request.status === "pending" || request.status === "approved";
}

export function LeaveManagementActions({ request, onManage }) {
  return (
    <div className="flex flex-wrap justify-end gap-1.5">
      <button type="button" onClick={() => onManage(request, "edit")}
        className="rounded-md border border-slate-200 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50">
        Edit
      </button>
      <button type="button" onClick={() => onManage(request, "cancel")}
        className="rounded-md border border-rose-200 px-2.5 py-1 text-xs font-semibold text-rose-700 hover:bg-rose-50">
        Cancel Leave
      </button>
    </div>
  );
}

export function LeaveChangeHistory({ changes = [] }) {
  if (!changes.length) return null;
  return (
    <details className="mt-1 text-[11px] text-slate-600">
      <summary className="cursor-pointer font-semibold text-slate-700">HR change history ({changes.length})</summary>
      <ol className="mt-1 space-y-1.5">
        {changes.map(({ id, action, reason, changed_by_email, created_at, previous, current }) => (
          <li key={id} className="rounded-md bg-slate-50 px-2 py-1.5">
            <p className="font-semibold">
              {action === "edited" ? "Edited" : "Cancelled"} by {changed_by_email || "HR"} · {portalDate(new Date(created_at))}
            </p>
            <p className="break-words whitespace-pre-wrap">{reason}</p>
            {action === "edited" && (
              <p className="mt-0.5 text-slate-500">
                {TYPE_LABELS[previous.leave_type]} ({previous.start_date} to {previous.end_date}, {previous.days}d)
                {" → "}
                {TYPE_LABELS[current.leave_type]} ({current.start_date} to {current.end_date}, {current.days}d)
              </p>
            )}
          </li>
        ))}
      </ol>
    </details>
  );
}

export function LeaveManagementDialog({ request, action, pending, error, onSubmit, onClose }) {
  const editing = action === "edit";
  const title = editing ? "Edit leave request" : "Cancel leave request";
  const fieldClass = "w-full rounded-lg border border-slate-200 bg-white px-2.5 py-2 text-sm text-slate-800";
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/40 p-4">
      <section role="dialog" aria-modal="true" aria-labelledby="leave-management-title"
        className="max-h-[90dvh] w-full max-w-lg overflow-y-auto rounded-2xl bg-white p-5 shadow-xl">
        <h2 id="leave-management-title" className="text-base font-bold text-slate-900">{title}</h2>
        <p className="mt-1 text-xs text-slate-600">
          {request.employee_name} · {TYPE_LABELS[request.leave_type]} · {request.start_date} to {request.end_date}
        </p>
        <form onSubmit={onSubmit} className="mt-4 space-y-4">
          {editing && (
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="grid gap-1 text-xs font-semibold text-slate-700 sm:col-span-2">
                Leave type
                <select name="leave_type" className={fieldClass} defaultValue={request.leave_type} required>
                  <option value="casual">Casual Leave</option>
                  <option value="sick">Sick Leave</option>
                  <option value="unpaid">Unpaid Leave</option>
                  {request.leave_type === "earned" && <option value="earned">Earned Leave</option>}
                </select>
              </label>
              <label className="grid gap-1 text-xs font-semibold text-slate-700">
                Start date
                <input type="date" name="start_date" defaultValue={request.start_date} className={fieldClass} required />
              </label>
              <label className="grid gap-1 text-xs font-semibold text-slate-700">
                End date
                <input type="date" name="end_date" defaultValue={request.end_date} className={fieldClass} required />
              </label>
            </div>
          )}
          <label className="grid gap-1 text-xs font-semibold text-slate-700">
            {editing ? "Reason for edit" : "Reason for cancellation"}
            <textarea name="reason" rows={3} className={fieldClass} minLength={3} maxLength={500} required />
          </label>
          {error && <p role="alert" className="text-xs text-rose-700">{error}</p>}
          <div className="flex justify-end gap-2">
            <button type="button" onClick={onClose} disabled={pending}
              className="rounded-lg border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700 disabled:opacity-50">
              Back
            </button>
            <button type="submit" disabled={pending}
              className={"rounded-lg px-3 py-2 text-xs font-bold text-white disabled:opacity-50 " + (editing ? "btn-brand-gradient" : "bg-rose-600 hover:bg-rose-700")}>
              {pending ? "Saving…" : editing ? "Save Changes" : "Cancel Leave"}
            </button>
          </div>
        </form>
      </section>
    </div>
  );
}
