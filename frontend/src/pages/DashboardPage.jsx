import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  Briefcase,
  Building2,
  Download,
  Handshake,
  Search,
  Users,
} from "lucide-react";
import { contactsApi } from "../api/client";
import { useAuth } from "../context/AuthContext";
import CategoryBadge from "../components/CategoryBadge";
import ContactDetailModal from "../components/ContactDetailModal";
import ToastBanner from "../components/ToastBanner";

export default function DashboardPage() {
  const { user, role, canExportCsv } = useAuth();

  const [summary, setSummary] = useState({ total: 0, by_category: { Client: 0, Vendor: 0, Partner: 0 } });
  const [contacts, setContacts] = useState([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [selectedContact, setSelectedContact] = useState(null);
  const [exporting, setExporting] = useState(false);

  const loadDashboard = useCallback(async (searchQuery = "") => {
    setLoading(true);
    setError("");
    try {
      const [summaryData, contactList] = await Promise.all([
        contactsApi.summary(),
        contactsApi.list(searchQuery.trim() ? { search: searchQuery.trim() } : {}),
      ]);
      setSummary(summaryData);
      setContacts(contactList);
    } catch (err) {
      setError(err.message || "Failed to load dashboard data.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => {
      loadDashboard(search);
    }, 200);
    return () => clearTimeout(timer);
  }, [search, loadDashboard]);

  async function handleExport() {
    setExporting(true);
    setError("");
    try {
      await contactsApi.exportCsv();
      setSuccess("Contacts exported to contacts_export.csv.");
    } catch (err) {
      setError(err.message || "Failed to export CSV.");
    } finally {
      setExporting(false);
    }
  }

  const cards = [
    {
      label: "Total Contacts",
      value: summary.total,
      icon: Users,
      accent: "bg-indigo-50 text-indigo-600",
    },
    {
      label: "Clients",
      value: summary.by_category?.Client ?? 0,
      icon: Building2,
      accent: "bg-blue-50 text-blue-600",
    },
    {
      label: "Vendors",
      value: summary.by_category?.Vendor ?? 0,
      icon: Briefcase,
      accent: "bg-amber-50 text-amber-600",
    },
    {
      label: "Partners",
      value: summary.by_category?.Partner ?? 0,
      icon: Handshake,
      accent: "bg-emerald-50 text-emerald-600",
    },
  ];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Dashboard</h1>
          <p className="mt-1 text-sm text-slate-500">
            Welcome back, <span className="font-medium text-slate-700">{user?.name}</span>. Signed
            in as <span className="font-medium text-slate-700">{role}</span>.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {canExportCsv && (
            <button
              type="button"
              onClick={handleExport}
              disabled={exporting}
              className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              <Download className="h-4 w-4" />
              {exporting ? "Exporting..." : "Export CSV"}
            </button>
          )}
          <Link
            to="/contacts"
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
          >
            Manage Directory
            <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
      </div>

      {error && <ToastBanner type="error" message={error} onDismiss={() => setError("")} />}
      {success && <ToastBanner type="success" message={success} onDismiss={() => setSuccess("")} />}

      {/* Summary Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {cards.map((card) => {
          const Icon = card.icon;
          return (
            <div
              key={card.label}
              className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
            >
              <div className="flex items-center justify-between">
                <span className="text-sm font-medium text-slate-500">{card.label}</span>
                <div className={`flex h-9 w-9 items-center justify-center rounded-lg ${card.accent}`}>
                  <Icon className="h-4 w-4" />
                </div>
              </div>
              <p className="mt-3 text-3xl font-bold tracking-tight text-slate-900">
                {loading && summary.total === 0 ? "—" : card.value}
              </p>
            </div>
          );
        })}
      </div>

      {/* Directory Preview + Search */}
      <div className="rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="flex flex-col gap-3 border-b border-slate-200 px-6 py-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="text-base font-semibold text-slate-900">Contact Directory</h2>
            <p className="text-xs text-slate-500">
              Search across names, companies, emails, and categories.
            </p>
          </div>
          <div className="relative w-full sm:w-72">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search contacts..."
              className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
            />
          </div>
        </div>

        {loading ? (
          <div className="flex items-center justify-center py-12 text-sm text-slate-500">
            Loading contacts...
          </div>
        ) : contacts.length === 0 ? (
          <div className="py-12 text-center text-sm text-slate-500">
            No contacts match your search.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-6 py-3">Name</th>
                  <th className="px-6 py-3">Company</th>
                  <th className="px-6 py-3">Email</th>
                  <th className="px-6 py-3">Category</th>
                  <th className="px-6 py-3 text-right">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {contacts.map((c) => (
                  <tr key={c.id} className="hover:bg-slate-50">
                    <td className="whitespace-nowrap px-6 py-3.5 font-medium text-slate-900">
                      {c.name}
                    </td>
                    <td className="whitespace-nowrap px-6 py-3.5 text-slate-600">
                      {c.company || "—"}
                    </td>
                    <td className="whitespace-nowrap px-6 py-3.5 text-slate-600">{c.email}</td>
                    <td className="whitespace-nowrap px-6 py-3.5">
                      <CategoryBadge category={c.category} />
                    </td>
                    <td className="whitespace-nowrap px-6 py-3.5 text-right">
                      <button
                        type="button"
                        onClick={() => setSelectedContact(c)}
                        className="text-sm font-medium text-indigo-600 hover:text-indigo-700"
                      >
                        View
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <ContactDetailModal contact={selectedContact} onClose={() => setSelectedContact(null)} />
    </div>
  );
}
