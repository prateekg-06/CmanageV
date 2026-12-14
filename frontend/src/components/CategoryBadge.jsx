const STYLES = {
  Client: "bg-blue-50 text-blue-700 ring-1 ring-inset ring-blue-600/20",
  Vendor: "bg-amber-50 text-amber-700 ring-1 ring-inset ring-amber-600/20",
  Partner: "bg-emerald-50 text-emerald-700 ring-1 ring-inset ring-emerald-600/20",
};

export default function CategoryBadge({ category }) {
  const style = STYLES[category] || "bg-slate-100 text-slate-700 ring-1 ring-inset ring-slate-500/20";
  return (
    <span className={`inline-flex items-center rounded-md px-2 py-0.5 text-xs font-medium ${style}`}>
      {category}
    </span>
  );
}
