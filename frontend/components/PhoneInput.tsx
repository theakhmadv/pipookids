"use client";

interface PhoneInputProps {
  id?: string;
  value: string;
  onChange: (value: string) => void;
  required?: boolean;
  className?: string;
}

function extractDigits(value: string): string {
  if (value.startsWith("+998")) {
    return value.slice(4).replace(/\D/g, "").slice(0, 9);
  }
  const cleaned = value.replace(/\D/g, "");
  if (cleaned.startsWith("998") && cleaned.length >= 12) {
    return cleaned.slice(3, 12);
  }
  return cleaned.slice(-9);
}

export function PhoneInput({ id, value, onChange, required, className }: PhoneInputProps) {
  const digits = extractDigits(value);

  function handleChange(e: React.ChangeEvent<HTMLInputElement>) {
    const raw = e.target.value.replace(/\D/g, "").slice(0, 9);
    onChange(raw ? `+998${raw}` : "");
  }

  return (
    <div
      className={
        className ??
        "flex items-center rounded-lg border border-zinc-300 px-3 py-1.5 text-sm focus-within:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900"
      }
    >
      <span className="text-zinc-500 dark:text-zinc-400">+998</span>
      <input
        id={id}
        type="tel"
        inputMode="numeric"
        required={required}
        value={digits}
        onChange={handleChange}
        placeholder="901234567"
        className="ml-1 min-w-0 flex-1 bg-transparent text-zinc-950 outline-none dark:text-zinc-50"
      />
    </div>
  );
}
