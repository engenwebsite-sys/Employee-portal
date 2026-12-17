import { useEffect, useState } from "react";
import AppShell from "../components/AppShell";
import { useAuth } from "../context/AuthContext";
import AssetAccessDialog from "./AssetAccessDialog";
import { api } from "../lib/api";

const defaultCategories = ["Laptop", "Desktop", "NVIDIA / GPU", "Monitor", "Accessories", "Other"];
const acquisitionTypes = ["Purchased", "Rented"];
const inputClass = "w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-800 focus-visible:outline-2 focus-visible:outline-rose-400";
const primary = "btn-brand-gradient rounded-lg px-4 py-2 text-xs font-bold text-white disabled:opacity-50";
const secondary = "rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50";
const cell = "px-3.5 py-3 align-top";

function AssetField({ label, children }) {
  return (
    <label className="grid min-w-0 gap-1.5 text-xs font-semibold text-slate-700">
      {label}
      {children}
    </label>
  );
}

function AssetDate({ name, label, value }) {
  return (
    <AssetField label={label}>
      <input type="date" name={name} defaultValue={value ?? ""} className={inputClass} />
    </AssetField>
  );
}

function AssetForm({ asset, categories, onSave, onClose, saving, error }) {
  const [acquisition, setAcquisition] = useState(asset?.acquisition ?? "Purchased");
  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-slate-950/40 p-2 sm:items-center sm:p-4">
      <section role="dialog" aria-modal="true" aria-labelledby="asset-dialog-title"
        className="max-h-[92dvh] w-full max-w-lg overflow-y-auto rounded-xl bg-white p-5 shadow-xl">
        <h2 id="asset-dialog-title" className="mb-4 border-b border-slate-100 pb-3 text-base font-bold text-slate-900">
          {asset ? "Edit Asset" : "Add Asset"}
        </h2>
        <form onSubmit={onSave} className="grid gap-3 sm:grid-cols-2">
          <AssetField label="Asset Name">
            <input name="name" maxLength={150} defaultValue={asset?.name} className={inputClass} required autoFocus />
          </AssetField>
          <AssetField label="Category">
            <input name="category" list="asset-category-suggestions" defaultValue={asset?.category ?? ""}
              maxLength={30} placeholder="Choose or type a category" className={inputClass} required />
            <datalist id="asset-category-suggestions">
              {categories.map((category) => <option key={category} value={category} />)}
            </datalist>
          </AssetField>
          <AssetField label="Brand / Model">
            <input name="brand_model" maxLength={150} defaultValue={asset?.brand_model} className={inputClass} />
          </AssetField>
          <AssetField label="Serial Number or Asset Tag">
            <input name="serial_or_tag" maxLength={100} defaultValue={asset?.serial_or_tag} className={inputClass} />
          </AssetField>
          <AssetField label="Purchased / Rented">
            <select name="acquisition" value={acquisition} onChange={(event) => setAcquisition(event.target.value)} className={inputClass}>
              {acquisitionTypes.map((type) => <option key={type}>{type}</option>)}
            </select>
          </AssetField>
          <AssetField label={acquisition === "Purchased" ? "Purchase Vendor" : "Rental Vendor"}>
            <input name="vendor" maxLength={150} defaultValue={asset?.vendor} className={inputClass} />
          </AssetField>
          {acquisition === "Purchased" ? (
            <AssetDate key="purchase" name="purchase_date" label="Purchase Date" value={asset?.purchase_date} />
          ) : (
            <>
              <AssetDate key="rental-start" name="rental_start_date" label="Rental Start Date" value={asset?.rental_start_date} />
              <AssetDate key="rental-return" name="rental_return_date" label="Rental Return Date" value={asset?.rental_return_date} />
            </>
          )}
          <AssetField label="Assigned To (optional)">
            <input name="assigned_to" maxLength={150} defaultValue={asset?.assigned_to ?? ""} className={inputClass} />
          </AssetField>
          {error && <p role="alert" className="sm:col-span-2 rounded-lg bg-rose-50 p-2.5 text-sm text-rose-800">{error}</p>}
          <div className="flex justify-end gap-2 pt-2 sm:col-span-2">
            <button type="button" className={secondary} disabled={saving} onClick={onClose}>Cancel</button>
            <button type="submit" className={primary} disabled={saving}>{saving ? "Saving…" : "Save Asset"}</button>
          </div>
        </form>
      </section>
    </div>
  );
}

function AssetDates({ asset }) {
  if (asset.acquisition === "Purchased") return asset.purchase_date || "—";
  if (!asset.rental_start_date && !asset.rental_return_date) return "—";
  return (
    <>
      {asset.rental_start_date && <div>Start {asset.rental_start_date}</div>}
      {asset.rental_return_date && <div>Return {asset.rental_return_date}</div>}
    </>
  );
}

export default function Assets() {
  const { user, refreshUser } = useAuth();
  const isSuperAdmin = Boolean(user?.is_super_admin);
  const canEditAssets = isSuperAdmin || Boolean(user?.can_edit_assets);
  const [assets, setAssets] = useState([]);
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [acquisition, setAcquisition] = useState("");
  const [dialog, setDialog] = useState(null);
  const [showAccess, setShowAccess] = useState(false);
  const [saving, setSaving] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [formError, setFormError] = useState("");
  const [deletingAssetId, setDeletingAssetId] = useState(null);
  const [deleteError, setDeleteError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    api("/assets", { signal: controller.signal, cache: "no-store" })
      .then(setAssets)
      .catch((failure) => {
        if (controller.signal.aborted) return;
        setError(failure.message || "Could not load assets.");
        if (failure.status === 403) void refreshUser().catch(() => {});
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [refreshUser]);

  const categories = [...new Map(
    [...assets.map((asset) => asset.category), ...defaultCategories].map((name) => [name.toLowerCase(), name]),
  ).values()].sort((a, b) => a.localeCompare(b));
  const selectedCategory = categories.includes(category) ? category : "";
  const laptops = assets.filter((asset) => asset.category.toLowerCase() === "laptop");
  const counts = [
    ["Total Assets", assets.length],
    ["Laptops", laptops.length],
    ["Purchased Laptops", laptops.filter((asset) => asset.acquisition === "Purchased").length],
    ["Rented Laptops", laptops.filter((asset) => asset.acquisition === "Rented").length],
  ];
  const query = search.trim().toLowerCase();
  const visibleAssets = assets.filter((asset) =>
    (!selectedCategory || asset.category.toLowerCase() === selectedCategory.toLowerCase()) &&
    (!acquisition || asset.acquisition === acquisition) &&
    [asset.name, asset.brand_model, asset.serial_or_tag, asset.vendor, asset.assigned_to]
      .some((value) => value?.toLowerCase().includes(query)),
  );

  function openForm(asset = null) {
    setFormError("");
    setDialog({ asset });
  }

  async function saveAsset(event) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const read = (key) => String(form.get(key) ?? "").trim();
    const optional = (key) => read(key) || null;
    const { asset } = dialog;
    const categoryName = read("category");
    const body = {
      name: read("name"), category: categories.find((name) => name.toLowerCase() === categoryName.toLowerCase()) ?? categoryName,
      acquisition: read("acquisition"),
      brand_model: optional("brand_model"), serial_or_tag: optional("serial_or_tag"), vendor: optional("vendor"),
      assigned_to: optional("assigned_to"),
      purchase_date: optional("purchase_date"), rental_start_date: optional("rental_start_date"),
      rental_return_date: optional("rental_return_date"),
    };
    if (!body.name) {
      setFormError("Enter an asset name.");
      return;
    }
    if (!body.category) {
      setFormError("Enter an asset category.");
      return;
    }
    setSaving(true);
    setFormError("");
    try {
      const saved = await api(asset ? "/assets/" + asset.id : "/assets", { method: asset ? "PUT" : "POST", body });
      setAssets((current) => asset ? current.map((item) => item.id === saved.id ? saved : item) : [saved, ...current]);
      setDialog(null);
    } catch (failure) {
      setFormError(failure.message || "Could not save the asset.");
      if (failure.status === 403) void refreshUser().catch(() => {});
    } finally {
      setSaving(false);
    }
  }

  async function deleteAsset(asset) {
    if (!window.confirm('Permanently delete "' + asset.name + '" from the hardware inventory?')) return;

    setDeletingAssetId(asset.id);
    setDeleteError("");
    try {
      await api("/assets/" + asset.id, { method: "DELETE" });
      setAssets((current) => current.filter((item) => item.id !== asset.id));
    } catch (failure) {
      setDeleteError(failure.message || "Could not delete the asset.");
    } finally {
      setDeletingAssetId(null);
    }
  }

  const columns = ["Asset", "Category", "Type", "Vendor", "Assigned To", "Dates"];
  if (canEditAssets) columns.push("Action");

  return (
    <AppShell title="Assets" actions={canEditAssets && (
      <>
        {isSuperAdmin && (
          <button type="button" className={secondary} onClick={() => setShowAccess(true)}>Manage Access</button>
        )}
        <button type="button" className={primary} onClick={() => openForm()} disabled={loading || Boolean(error)}>
          + Add Asset
        </button>
      </>
    )}>
      {loading ? <p role="status" className="p-4 text-sm text-slate-500">Loading hardware assets…</p> :
        error ? <p role="alert" className="rounded-lg bg-rose-50 p-3 text-sm text-rose-800">{error}</p> : (
          <div className="space-y-4">
            <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4">
              {counts.map(([label, count]) => (
                <div className="card-pastel p-3.5" key={label}>
                  <dt className="text-xs font-semibold text-slate-600">{label}</dt>
                  <dd className="mt-1 text-xl font-bold text-slate-900">{count}</dd>
                </div>
              ))}
            </dl>
            <div className="grid gap-2 sm:grid-cols-[minmax(180px,1fr)_auto_auto]">
              <input type="search" aria-label="Search assets" placeholder="Search name, model, tag, vendor, or assignee"
                value={search} onChange={(event) => setSearch(event.target.value)} className={inputClass} />
              <select aria-label="Filter by category" value={selectedCategory} onChange={(event) => setCategory(event.target.value)} className={inputClass}>
                <option value="">All categories</option>
                {categories.map((item) => <option key={item}>{item}</option>)}
              </select>
              <select aria-label="Filter by acquisition type" value={acquisition} onChange={(event) => setAcquisition(event.target.value)} className={inputClass}>
                <option value="">Purchased and rented</option>
                {acquisitionTypes.map((type) => <option key={type}>{type}</option>)}
              </select>
            </div>
            {deleteError && <p role="alert" className="rounded-lg bg-rose-50 p-3 text-sm text-rose-800">{deleteError}</p>}
            <div role="region" aria-label="Hardware inventory" tabIndex={0} className="card-pastel overflow-x-auto">
              <table className="w-full min-w-[760px] text-left text-xs text-slate-700">
                <thead className="border-b border-slate-100 bg-slate-50 text-slate-600">
                  <tr>
                    {columns.map((heading) =>
                      <th key={heading} scope="col" className="px-3.5 py-3">{heading}</th>
                    )}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {visibleAssets.length === 0 && (
                    <tr><td colSpan={columns.length} className="p-4 text-slate-500">{assets.length ? "No matching assets." : "No hardware assets yet."}</td></tr>
                  )}
                  {visibleAssets.map((asset) => (
                    <tr key={asset.id}>
                      <td className={cell}>
                        <div className="font-semibold text-slate-900">{asset.name}</div>
                        <div className="text-slate-500">{[asset.brand_model, asset.serial_or_tag].filter(Boolean).join(" · ")}</div>
                      </td>
                      <td className={cell}>{asset.category}</td>
                      <td className={cell}>{asset.acquisition}</td>
                      <td className={cell}>{asset.vendor || "—"}</td>
                      <td className={cell}>
                        {asset.assigned_to ? (
                          <span className="break-words">{asset.assigned_to}</span>
                        ) : (
                          <span className="text-slate-500">Unassigned</span>
                        )}
                      </td>
                      <td className={cell + " whitespace-nowrap"}><AssetDates asset={asset} /></td>
                      {canEditAssets && (
                        <td className={cell}>
                          <div className="flex items-center gap-2">
                            <button type="button" className={secondary} disabled={deletingAssetId === asset.id}
                              onClick={() => openForm(asset)} aria-label={"Edit " + asset.name}>Edit</button>
                            {isSuperAdmin && (
                              <button type="button" className="rounded-lg border border-rose-200 bg-white px-3 py-2 text-xs font-semibold text-rose-700 hover:bg-rose-50 disabled:opacity-50"
                                disabled={deletingAssetId !== null} onClick={() => deleteAsset(asset)} aria-label={"Delete " + asset.name}>
                                {deletingAssetId === asset.id ? "Deleting…" : "Delete"}
                              </button>
                            )}
                          </div>
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      {isSuperAdmin && showAccess && <AssetAccessDialog onClose={() => setShowAccess(false)} />}
      {canEditAssets && dialog && (
        <AssetForm asset={dialog.asset} categories={categories} onSave={saveAsset} onClose={() => setDialog(null)} saving={saving} error={formError} />
      )}
    </AppShell>
  );
}
