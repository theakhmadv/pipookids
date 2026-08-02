FROM python:3.12-slim

WORKDIR /app

# pip'ning o'zi ham xavfsizlik yamoqlarini oladi (base image'dagi versiya eskirgan
# bo'ladi), shuning uchun paketlarni o'rnatishdan oldin yangilanadi.
RUN pip install --no-cache-dir --upgrade pip

# gcc va libpq-dev bu yerda kerak emas: psycopg2-binary ham, asyncpg ham tayyor
# wheel bilan keladi, ya'ni hech narsa kompilyatsiya qilinmaydi. Ular image'ga
# ~250 MB qo'shar va har build'da apt indeksini yuklab olardi.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN chmod +x entrypoint.sh

ENTRYPOINT ["./entrypoint.sh"]
# Standart buyruq — production varianti. `--reload` faqat lokal ishga tushirishda
# (docker-compose.yml) qo'shiladi: u fayllarni kuzatib turadi va production'da
# ortiqcha yuk hamda kutilmagan qayta ishga tushishlarga sabab bo'ladi.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
