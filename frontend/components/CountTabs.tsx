"use client";

export interface CountTab<T extends string> {
  key: T;
  label: string;
  count: number;
  badgeClassName: string;
}

export function CountTabs<T extends string>({
  tabs,
  active,
  onChange,
}: {
  tabs: CountTab<T>[];
  active: T;
  onChange: (key: T) => void;
}) {
  return (
    <div className="flex items-center gap-6 border-b border-[var(--color-panel-border)] dark:border-zinc-800">
      {tabs.map((tab) => (
        <button
          key={tab.key}
          onClick={() => onChange(tab.key)}
          className={`flex flex-col items-start gap-4 border-b-2 pb-4 transition-colors duration-200 ${
            active === tab.key
              ? "border-[var(--color-brand)] text-black dark:text-white"
              : "border-transparent text-black/80 hover:text-black dark:text-zinc-300 dark:hover:text-white"
          }`}
        >
          <span className="flex items-center gap-1 text-base">
            {tab.label}
            <span className={`rounded-lg px-1.5 py-0.5 text-xs text-white ${tab.badgeClassName}`}>{tab.count}</span>
          </span>
        </button>
      ))}
    </div>
  );
}
