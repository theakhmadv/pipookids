/** Panel ichidagi bitta "nom — qiymat" qatori.
 *
 * Ilgari bu bir xil komponent oltita sahifada nusxalab yozilgan edi. Bir joyda
 * o'zgartirilsa qolganlari ortda qolar va panellar sekin-asta bir-biridan
 * ajralib ketardi — shu sababli u bitta joyga chiqarildi.
 */
export function DetailRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between gap-4 border-b border-[var(--color-panel-border)] pb-3 dark:border-zinc-900">
      <span className="text-sm text-[var(--color-muted)]">{label}</span>
      <span className="text-sm font-semibold text-black dark:text-white">{value}</span>
    </div>
  );
}
