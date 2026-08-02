FROM node:22-slim AS build
WORKDIR /app

# `npm ci` package-lock.json ga aynan amal qiladi — `npm install` esa lock faylni
# jimgina yangilab, serverda Mac'dagidan boshqa versiyalarni qurishi mumkin edi.
COPY package.json package-lock.json ./
RUN npm ci

COPY . .
ARG NEXT_PUBLIC_API_URL
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL
# Brend nomi build paytida joylashadi — har bog'cha o'z nomi bilan quriladi
ARG NEXT_PUBLIC_BRAND_NAME
ENV NEXT_PUBLIC_BRAND_NAME=$NEXT_PUBLIC_BRAND_NAME
RUN npm run build

FROM node:22-slim
WORKDIR /app
ENV NODE_ENV=production
ENV PORT=3000
ENV HOSTNAME=0.0.0.0

# Ilgari bu yerda `COPY --from=build /app ./` turardi — ya'ni butun node_modules
# (dev paketlari bilan), manba kodi va build keshi production image'ga tushardi
# va u 997 MB bo'lardi. `output: "standalone"` faqat serverga kerak bo'lgan
# fayllarni yig'adi; static/ va public/ ni alohida ko'chirish kerak.
COPY --from=build /app/.next/standalone ./
COPY --from=build /app/.next/static ./.next/static
COPY --from=build /app/public ./public

# Root sifatida ishlash shart emas — konteyner ichida zaiflik topilsa, u
# hech bo'lmaganda cheklangan huquqlar bilan boshlanadi.
USER node

EXPOSE 3000
CMD ["node", "server.js"]
