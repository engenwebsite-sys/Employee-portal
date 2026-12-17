import { useEffect, useState } from "react";
import { api } from "../lib/api";

const button = "rounded-lg border px-2.5 py-1.5 text-xs font-semibold disabled:opacity-50";

export default function AssetAccessDialog({ onClose }) {
  const [employees, setEmployees] = useState([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [savingId, setSavingId] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    api("/assets/access", { signal: controller.signal, cache: "no-store" })
      .then(setEmployees)
      .catch((failure) => {
        if (!controller.signal.aborted) setError(failure.message || "Could not load employee access.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, []);

  const query = search.trim().toLowerCase();
  const visibleEmployees = employees.filter((employee) => [employee.name, employee.employee_code, employee.email]
    .some((value) => value.toLowerCase().includes(query)));

  async function setAccess(employee, mode) {
    setSavingId(employee.employee_id);
    setError("");
    try {
      const saved = await api("/assets/access/" + employee.employee_id, {
        method: "PUT",
        body: { can_view_assets: mode !== "none", can_edit_assets: mode === "edit" },
      });
      setEmployees((current) => current.map((entry) => entry.employee_id === saved.employee_id ? saved : entry));
    } catch (failure) {
      setError(failure.message || "Could not update Assets access.");
    } finally {
      setSavingId(null);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-slate-950/40 p-2 sm:items-center sm:p-4">
      <section role="dialog" aria-modal="true" aria-labelledby="assets-access-title"
        className="max-h-[92dvh] w-full max-w-xl overflow-y-auto rounded-xl bg-white p-5 shadow-xl">
        <header className="mb-3 flex items-center justify-between gap-2">
          <h2 id="assets-access-title" className="text-base font-bold text-slate-900">Manage Assets Access</h2>
          <button type="button" disabled={savingId !== null} onClick={onClose}
            className={button + " border-slate-200 text-slate-700 hover:bg-slate-50"}>Close</button>
        </header>
        <p className="mb-3 text-xs text-slate-600">Choose each employee's access. Edit allows employees to add and update assets.</p>
        <input type="search" aria-label="Search employees" placeholder="Search name, employee code, or email"
          value={search} onChange={(event) => setSearch(event.target.value)} autoFocus
          className="mb-3 w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus-visible:outline-2 focus-visible:outline-rose-400" />
        {error && <p role="alert" className="mb-2 rounded-lg bg-rose-50 p-2 text-sm text-rose-800">{error}</p>}
        {loading ? <p role="status" className="text-sm text-slate-500">Loading employees…</p> : (
          visibleEmployees.length === 0 ? (
            !error && <p className="text-sm text-slate-500">No matching employees.</p>
          ) : (
            <ul className="max-h-80 divide-y divide-slate-100 overflow-y-auto rounded-lg border border-slate-200">
              {visibleEmployees.map((employee) => (
                <li key={employee.employee_id} className="flex flex-wrap items-center justify-between gap-2 p-3">
                  <div className="min-w-0 break-words text-sm">
                    <div className="font-semibold text-slate-900">{employee.name}</div>
                    <div className="text-xs text-slate-600">
                      {employee.employee_code} · {employee.email}{employee.is_active ? "" : " · Inactive"}
                    </div>
                  </div>
                  <div className="flex min-w-32 flex-col gap-1">
                    <select aria-label={"Assets access for " + employee.name}
                      value={employee.can_edit_assets ? "edit" : employee.can_view_assets ? "view" : "none"}
                      onChange={(event) => setAccess(employee, event.target.value)}
                      disabled={savingId !== null || (!employee.is_active && !employee.can_view_assets)}
                      className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 disabled:opacity-50">
                      <option value="none">No Access</option>
                      <option value="view" disabled={!employee.is_active}>View Only</option>
                      <option value="edit" disabled={!employee.is_active}>Edit</option>
                    </select>
                    {savingId === employee.employee_id && <span role="status" className="text-xs text-slate-500">Saving…</span>}
                  </div>
                </li>
              ))}
            </ul>
          )
        )}
      </section>
    </div>
  );
}
