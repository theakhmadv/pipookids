/**
 * Guvohnoma raqami ekranda bo'shliq bilan, bazada bo'shliqsiz turadi. Ikki
 * yo'nalish bir-biriga mos bo'lmasa, admin bolani tahrirlaganda so'rov 422
 * bilan qaytadi — sabab esa ko'rinmaydi.
 */

import { describe, expect, it } from "vitest";
import { formatCertificate, normalizeCertificate } from "@/lib/format";

describe("formatCertificate — ekranga chiqarish", () => {
  it("seriya bilan raqam orasiga bo'shliq qo'yadi", () => {
    expect(formatCertificate("I-SR1234567")).toBe("I-SR 1234567");
    expect(formatCertificate("AB1234567")).toBe("AB 1234567");
  });

  it("allaqachon bo'shliqli qiymatni ikkilantirmaydi", () => {
    expect(formatCertificate("I-SR 1234567")).toBe("I-SR 1234567");
  });

  it("bo'sh qiymatda null qaytaradi", () => {
    // Guvohnoma majburiy emas — jadvalda "—" ko'rsatiladi.
    expect(formatCertificate(null)).toBeNull();
    expect(formatCertificate(undefined)).toBeNull();
    expect(formatCertificate("")).toBeNull();
  });

  it("kutilmagan ko'rinishni o'zgartirmasdan qaytaradi", () => {
    // Eski ma'lumot yoki qo'lda kiritilgan g'alati qiymat yo'qolib
    // ketmasligi kerak.
    expect(formatCertificate("12345")).toBe("12345");
    expect(formatCertificate("ABC")).toBe("ABC");
  });
});

describe("normalizeCertificate — backendga yuborish", () => {
  it("bo'shliqlarni olib tashlaydi", () => {
    expect(normalizeCertificate("I-SR 1234567")).toBe("I-SR1234567");
  });

  it("kichik harflarni kattaga o'giradi", () => {
    expect(normalizeCertificate("ab 1234567")).toBe("AB1234567");
  });

  it("ekranda ko'ringanini qaytadan yuborsa ham bir xil natija beradi", () => {
    // Aylanma: baza → ekran → tahrirlash → baza. Boshi va oxiri teng bo'lishi shart.
    const stored = "I-SR1234567";
    expect(normalizeCertificate(formatCertificate(stored)!)).toBe(stored);
  });
});
