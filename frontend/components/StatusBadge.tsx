export function StatusBadge({ active }: { active: boolean }) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-semibold whitespace-nowrap ${
        active
          ? "bg-[rgba(0,201,80,0.15)] text-[var(--color-success)]"
          : "bg-[rgba(232,39,40,0.15)] text-[var(--color-danger)]"
      }`}
    >
      {active ? "Faol" : "Nofaol"}
    </span>
  );
}
