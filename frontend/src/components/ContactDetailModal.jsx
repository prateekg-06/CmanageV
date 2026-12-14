import { Building2, Calendar, Mail, Phone, Tag, User, X } from "lucide-react";
import CategoryBadge from "./CategoryBadge";

export default function ContactDetailModal({ contact, onClose }) {
  if (!contact) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
      <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
          <div>
            <p className="text-xs font-medium uppercase tracking-wider text-slate-400">
              Contact ID: {contact.id}
            </p>
            <h2 className="mt-0.5 text-lg font-semibold text-slate-900">{contact.name}</h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="space-y-4 px-6 py-5 text-sm">
          <div className="flex items-center gap-3 text-slate-700">
            <Tag className="h-4 w-4 shrink-0 text-slate-400" />
            <span className="w-20 text-slate-500">Category</span>
            <CategoryBadge category={contact.category} />
          </div>
          <div className="flex items-center gap-3 text-slate-700">
            <Building2 className="h-4 w-4 shrink-0 text-slate-400" />
            <span className="w-20 text-slate-500">Company</span>
            <span className="font-medium text-slate-900">{contact.company || "—"}</span>
          </div>
          <div className="flex items-center gap-3 text-slate-700">
            <Mail className="h-4 w-4 shrink-0 text-slate-400" />
            <span className="w-20 text-slate-500">Email</span>
            <a
              href={`mailto:${contact.email}`}
              className="font-medium text-indigo-600 hover:underline"
            >
              {contact.email}
            </a>
          </div>
          <div className="flex items-center gap-3 text-slate-700">
            <Phone className="h-4 w-4 shrink-0 text-slate-400" />
            <span className="w-20 text-slate-500">Phone</span>
            <span className="font-medium text-slate-900">{contact.phone || "—"}</span>
          </div>
          <div className="flex items-center gap-3 text-slate-700">
            <Calendar className="h-4 w-4 shrink-0 text-slate-400" />
            <span className="w-20 text-slate-500">Added</span>
            <span className="text-slate-700">{contact.created_at}</span>
          </div>
          <div className="flex items-center gap-3 text-slate-700">
            <User className="h-4 w-4 shrink-0 text-slate-400" />
            <span className="w-20 text-slate-500">Record ID</span>
            <code className="rounded bg-slate-100 px-1.5 py-0.5 text-xs text-slate-700">
              {contact.id}
            </code>
          </div>
        </div>

        <div className="flex justify-end border-t border-slate-100 px-6 py-3.5">
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
