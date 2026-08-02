"use client";

import { useEffect, useState } from "react";

export function Modal({
  open,
  onClose,
  children,
}: {
  open: boolean;
  onClose: () => void;
  children: React.ReactNode;
}) {
  const [rendered, setRendered] = useState(open);
  const [visible, setVisible] = useState(false);

  // Bu ikki qator ilgari effekt ichida edi. Effektdan chaqirilgan setState
  // ortiqcha render zanjirini keltirib chiqaradi: React bir marta render
  // qiladi, effekt ishlaydi, holat o'zgaradi va yana render qilinadi. React
  // o'z komponentining holatini render paytida to'g'irlashni aynan shu holat
  // uchun qo'llab-quvvatlaydi — zanjir bitta renderga qisqaradi.
  if (open && !rendered) setRendered(true);
  if (!open && visible) setVisible(false);

  useEffect(() => {
    if (open) {
      // Bir kadr kutiladi: element avval "yopiq" holatda DOMga tushishi kerak,
      // aks holda ochilish animatsiyasi umuman ko'rinmaydi.
      const id = requestAnimationFrame(() => setVisible(true));
      return () => cancelAnimationFrame(id);
    }
    const timeout = setTimeout(() => setRendered(false), 200);
    return () => clearTimeout(timeout);
  }, [open]);

  if (!rendered) return null;

  return (
    <div
      onClick={onClose}
      className={`fixed inset-0 z-50 flex items-center justify-center bg-black/40 px-4 transition-opacity duration-200 ${
        visible ? "opacity-100" : "opacity-0"
      }`}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className={`w-full max-w-sm rounded-2xl bg-white p-6 shadow-xl transition-all duration-200 dark:bg-zinc-950 ${
          visible ? "scale-100 opacity-100" : "scale-95 opacity-0"
        }`}
      >
        {children}
      </div>
    </div>
  );
}
