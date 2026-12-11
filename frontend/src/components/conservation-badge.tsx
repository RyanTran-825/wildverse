import { IUCN_STYLES } from "@/lib/labels";

export function ConservationBadge({ code, label }: { code: string | null; label?: string }) {
  if (!code) return null;
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ${
        IUCN_STYLES[code] ?? "bg-stone-200 text-stone-800"
      }`}
      title={`IUCN Red List: ${code}`}
    >
      <span className="font-mono font-bold">{code}</span>
      {label && <span>{label}</span>}
    </span>
  );
}
