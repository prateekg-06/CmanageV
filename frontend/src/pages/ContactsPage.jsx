import { useCallback, useEffect, useState } from "react";
import { Download, Eye, Pencil, Plus, Search, Trash2 } from "lucide-react";
import { contactsApi } from "../api/client";
import { useAuth } from "../context/AuthContext";
import CategoryBadge from "../components/CategoryBadge";
import ContactDetailModal from "../components/ContactDetailModal";
import ContactFormModal from "../components/ContactFormModal";
import DeleteConfirmModal from "../components/DeleteConfirmModal";
import ToastBanner from "../components/ToastBanner";

const CATEGORY_TABS = ["All", "Client", "Vendor", "Partner"];
const SEARCH_FIELDS = [
  { value: "all", label: "All Fields" },
  { value: "name", label: "Name" },
  { value: "company", label: "Company" },
  { value: "category", label: "Category" },
];

export default function ContactsPage() {
  const { canManageContacts, canExportCsv } = useAuth();

  const [contacts, setContacts] = useState([]);
  const [activeCategory, setActiveCategory] = useState("All");
  const [search, setSearch] = useState("");
  const [searchField, setSearchField] = useState("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [exporting, setExporting] = useState(false);

  const [detailContact, setDetailContact] = useState(null);
  const [formOpen, setFormOpen] = useState(false);
  const [editingContact, setEditingContact] = useState(null);
  const [deletingContact, setDeletingContact] = useState(null);

  const fetchContacts = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await contactsApi.list({
        category: activeCategory === "All" ? undefined : activeCategory,
        search: search.trim() || undefined,
        field: search.trim() ? searchField : undefined,
      });
      setContacts(data);
    } catch (err) {
      setError(err.message || "Failed to load contacts.");
    } finally {
      setLoading(false);
    }
  }, [activeCategory, search, searchField]);

  useEffect(() => {
    const timer = setTimeout(() => {
      fetchContacts();
    }, 200);
    return () => clearTimeout(timer);
  }, [fetchContacts]);

  async function handleSaveContact(payload) {
    if (editingContact) {
      await contactsApi.update(editingContact.id, payload);
      setSuccess(`Updated contact "${payload.name}".`);
    } else {
      await contactsApi.create(payload);
      setSuccess(`Added contact "${payload.name}".`);
    }
    setEditingContact(null);
    await fetchContacts();
  }

  async function handleDeleteContact(contact) {
    setError("");
    try {
      await contactsApi.remove(contact.id);
      setSuccess(`Deleted contact "${contact.name}".`);
      await fetchContacts();
    } catch (err) {
      setError(err.message || "Failed to delete contact.");
    }
  }

  async function handleExportCsv() {
    setExporting(true);
    setError("");
    try {
      await contactsApi.exportCsv();
      setSuccess("Exported contacts to contacts_export.csv.");
    } catch (err) {
      setError(err.message || "Failed to export CSV.");
    } finally {
      setExporting(false);
    }
  }

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Contacts</h1>
          <p className="mt-1 text-sm text-slate-500">
            Browse, filter, and search your organization&apos;s Clients, Vendors, and Partners.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {canExportCsv && (
            <button
              type="button"
              onClick={handleExportCsv}
              disabled={exporting}
              className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              <Download className="h-4 w-4" />
              {exporting ? "Exporting..." : "Export CSV"}
            </button>
          )}

          {canManageContacts && (
            <button
              type="button"
              onClick={() => {
                setEditingContact(null);
                setFormOpen(true);
              }}
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
            >
              <Plus className="h-4 w-4" />
              Add Contact
            </button>
          )}
        </div>
      </div>

      {error && <ToastBanner type="error" message={error} onDismiss={() => setError("")} />}
      {success && <ToastBanner type="success" message={success} onDismiss={() => setSuccess("")} />}

      {/* Filter & Search Toolbar */}
      <div className="flex flex-col gap-4 rounded-xl border border-slate-200 bg-white p-4 shadow-sm lg:flex-row lg:items-center lg:justify-between">
        <div className="flex flex-wrap items-center gap-1.5">
          {CATEGORY_TABS.map((tab) => {
            const active = activeCategory === tab;
            return (
              <button
                key={tab}
                type="button"
                onClick={() => setActiveCategory(tab)}
                className={`rounded-lg px-3 py-1.5 text-sm font-medium transition-colors ${
                  active
                    ? "bg-indigo-600 text-white"
                    : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                }`}
              >
                {tab}
              </button>
            );
          })}
        </div>

        <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
          <select
            value={searchField}
            onChange={(e) => setSearchField(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
            aria-label="Search field"
          >
            {SEARCH_FIELDS.map((f) => (
              <option key={f.value} value={f.value}>
                {f.label}
              </option>
            ))}
          </select>

          <div className="relative w-full sm:w-64">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search keyword..."
              className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
            />
          </div>
        </div>
      </div>

      {/* Contacts Table */}
      <div className="rounded-xl border border-slate-200 bg-white shadow-sm">
        {loading ? (
          <div className="flex items-center justify-center py-16 text-sm text-slate-500">
            Loading contacts...
          </div>
        ) : contacts.length === 0 ? (
          <div className="py-16 text-center">
            <p className="text-sm font-medium text-slate-900">No contacts found</p>
            <p className="mt-1 text-sm text-slate-500">
              Try adjusting your search query or category filter.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-6 py-3.5">Name</th>
                  <th className="px-6 py-3.5">Company</th>
                  <th className="px-6 py-3.5">Email</th>
                  <th className="px-6 py-3.5">Phone</th>
                  <th className="px-6 py-3.5">Category</th>
                  <th className="px-6 py-3.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {contacts.map((c) => (
                  <tr key={c.id} className="hover:bg-slate-50">
                    <td className="whitespace-nowrap px-6 py-3.5">
                      <div className="font-medium text-slate-900">{c.name}</div>
                      <div className="text-xs text-slate-400">ID: {c.id}</div>
                    </td>
                    <td className="whitespace-nowrap px-6 py-3.5 text-slate-600">
                      {c.company || "—"}
                    </td>
                    <td className="whitespace-nowrap px-6 py-3.5 text-slate-600">{c.email}</td>
                    <td className="whitespace-nowrap px-6 py-3.5 text-slate-600">
                      {c.phone || "—"}
                    </td>
                    <td className="whitespace-nowrap px-6 py-3.5">
                      <CategoryBadge category={c.category} />
                    </td>
                    <td className="whitespace-nowrap px-6 py-3.5 text-right">
                      <div className="inline-flex items-center gap-1">
                        <button
                          type="button"
                          onClick={() => setDetailContact(c)}
                          title="View Details"
                          className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-700"
                        >
                          <Eye className="h-4 w-4" />
                        </button>

                        {canManageContacts && (
                          <>
                            <button
                              type="button"
                              onClick={() => {
                                setEditingContact(c);
                                setFormOpen(true);
                              }}
                              title="Edit Contact"
                              className="rounded-lg p-1.5 text-slate-500 hover:bg-indigo-50 hover:text-indigo-600"
                            >
                              <Pencil className="h-4 w-4" />
                            </button>
                            <button
                              type="button"
                              onClick={() => setDeletingContact(c)}
                              title="Delete Contact"
                              className="rounded-lg p-1.5 text-slate-500 hover:bg-red-50 hover:text-red-600"
                            >
                              <Trash2 className="h-4 w-4" />
                            </button>
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Modals */}
      <ContactDetailModal contact={detailContact} onClose={() => setDetailContact(null)} />

      {canManageContacts && (
        <>
          <ContactFormModal
            isOpen={formOpen}
            initialContact={editingContact}
            onClose={() => {
              setFormOpen(false);
              setEditingContact(null);
            }}
            onSubmit={handleSaveContact}
          />
          <DeleteConfirmModal
            contact={deletingContact}
            onClose={() => setDeletingContact(null)}
            onConfirm={handleDeleteContact}
          />
        </>
      )}
    </div>
  );
}
