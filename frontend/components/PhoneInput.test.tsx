/**
 * Telefon raqami tizimning kaliti: ota-ona va tarbiyachi aynan shu raqam
 * orqali botga ulanadi va tizimga kiradi. Bir belgi noto'g'ri saqlansa,
 * odam hech qachon kira olmaydi va sabab ko'rinmaydi.
 */

import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { PhoneInput } from "@/components/PhoneInput";

function renderInput(value = "") {
  const onChange = vi.fn();
  render(<PhoneInput value={value} onChange={onChange} />);
  return { onChange, input: screen.getByRole("textbox") as HTMLInputElement };
}

describe("PhoneInput — ko'rsatish", () => {
  it("saqlangan raqamdan +998 ni ajratib ko'rsatadi", () => {
    // Prefiks alohida yozuv sifatida turadi, maydonda faqat 9 raqam.
    const { input } = renderInput("+998901234567");
    expect(input.value).toBe("901234567");
  });

  it("prefikssiz saqlangan raqamni ham tushunadi", () => {
    // Backend telefonni "998901234567" ko'rinishida qaytaradi.
    const { input } = renderInput("998901234567");
    expect(input.value).toBe("901234567");
  });

  it("bo'sh qiymatda bo'sh turadi", () => {
    const { input } = renderInput("");
    expect(input.value).toBe("");
  });
});

describe("PhoneInput — kiritish", () => {
  it("kiritilgan raqamga +998 ni o'zi qo'shadi", async () => {
    const user = userEvent.setup();
    const { onChange, input } = renderInput();

    await user.type(input, "9");

    expect(onChange).toHaveBeenLastCalledWith("+9989");
  });

  it("harf va belgilarni qabul qilmaydi", async () => {
    // Ota-ona "90-123-45-67" deb yozishi tabiiy.
    const user = userEvent.setup();
    const { onChange, input } = renderInput("+99890");

    await user.type(input, "-");

    // Chiziqcha tushib qoladi, raqam o'zgarmaydi
    expect(onChange).toHaveBeenLastCalledWith("+99890");
  });

  it("to'qqiz raqamdan ortig'ini kesib tashlaydi", async () => {
    const user = userEvent.setup();
    const { onChange, input } = renderInput("+998901234567");

    await user.type(input, "8");

    expect(onChange).toHaveBeenLastCalledWith("+998901234567");
  });

  it("hamma raqam o'chirilsa bo'sh satr qaytaradi", async () => {
    // "+998" qolib ketsa, backend uni yaroqsiz raqam deb rad etardi.
    const user = userEvent.setup();
    const { onChange, input } = renderInput("+998901234567");

    await user.clear(input);

    expect(onChange).toHaveBeenLastCalledWith("");
  });
});
